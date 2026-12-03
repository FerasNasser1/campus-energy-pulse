"""Bronze receipts, Silver validation and incremental Gold updates."""
import hashlib
import json
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .products import daily_row, features
from .source import LOCAL, STEP, read_csv, stamp, utc

REQUIRED = {"event_id", "meter_id", "interval_start", "received_at", "kwh", "revision"}


class Rejected(ValueError):
    pass


class Pipeline:
    """One writer per trial. Reopen the store in a new instance to resume."""

    def __init__(self, root, store):
        self.root = Path(root)
        self.store = store
        self.state = store.snapshot()
        self.manifest = json.loads((self.root / "manifest.json").read_text())
        self.start = date.fromisoformat(self.manifest["local_start"])
        self.end = self.start + timedelta(days=self.manifest["days"])
        self.registry = {r["meter_id"]: r for r in read_csv(self.root / "meter_registry.csv")}
        self.schedules = {(r["building_id"], int(r["weekday"])): (r["open_local"], r["close_local"])
                          for r in read_csv(self.root / "building_schedule.csv")}
        self.references_sha = hashlib.sha256(b"\0".join(
            (self.root / name).read_bytes() for name in ("meter_registry.csv", "building_schedule.csv")
        ) + f"|{self.start}|{self.end}".encode()).hexdigest()
        if self.state.get(("trial", "references"), self.references_sha) != self.references_sha:
            raise ValueError("Reference files or trial dates changed. Use a new workspace.")

    def rows(self, kind):
        return [v for (k, _), v in sorted(self.state.items()) if k == kind]

    def validate(self, row, published):
        if not isinstance(row, dict) or any(row.get(name) in (None, "") for name in REQUIRED):
            raise Rejected("missing_required_field")
        if not isinstance(row["event_id"], str):
            raise Rejected("invalid_event_id")
        if not isinstance(row["meter_id"], str) or row["meter_id"] not in self.registry:
            raise Rejected("unknown_meter")
        try:
            interval, received = utc(row["interval_start"]), utc(row["received_at"])
        except (TypeError, ValueError):
            raise Rejected("invalid_timestamp") from None
        if interval.minute % 15 or interval.second or interval.microsecond:
            raise Rejected("interval_not_aligned")
        day = interval.astimezone(LOCAL).date()
        if not self.start <= day < self.end:
            raise Rejected("interval_outside_trial")
        if received < interval + STEP or received > published:
            raise Rejected("invalid_receive_order")
        if type(row["revision"]) is not int or row["revision"] < 1:
            raise Rejected("invalid_revision")
        try:
            kwh = Decimal(str(row["kwh"]))
        except InvalidOperation:
            raise Rejected("invalid_kwh") from None
        if not kwh.is_finite() or abs(kwh) > 1_000_000_000:
            raise Rejected("invalid_kwh")
        if kwh < 0:
            raise Rejected("negative_kwh")
        if kwh != kwh.quantize(Decimal("0.001")):
            raise Rejected("unsupported_kwh_precision")
        reference = self.registry[row["meter_id"]]
        return dict(event_id=row["event_id"], meter_id=row["meter_id"], interval_start=stamp(interval),
                    received_at=stamp(received), kwh=float(kwh), revision=row["revision"],
                    building_id=reference["building_id"], local_date=str(day),
                    available_at=stamp(published))

    def process(self, entry):
        batch = entry["batch_id"]
        path = self.root / entry["source"]
        data = path.read_bytes()
        published = utc(entry["published_at"])
        digest = hashlib.sha256(entry["source"].encode() + b"\0" + stamp(published).encode() + b"\0" + data).hexdigest()
        completed = self.state.get(("batch", batch))
        if completed:
            if completed["source_digest"] != digest:
                raise ValueError(f"Batch {batch} was already committed with different input")
            return dict(completed, skipped_completed_batch=True)
        if any(utc(r["published_at"]) > published for r in self.rows("batch")):
            raise ValueError("Process batch publication times in order")

        report = dict(batch_id=batch, published_at=stamp(published), source_digest=digest,
                      received=0, duplicates=0, rejected=0, conflicts=0, new=0,
                      corrected=0, stale=0, same_revision=0, late_readings=0, affected_days=[])
        writes = {("trial", "references"): self.references_sha}
        affected = set()

        def previous(kind, key):
            return writes.get((kind, key), self.state.get((kind, key)))

        for line_number, raw in enumerate(data.decode("utf-8").splitlines(keepends=True), 1):
            receipt = json.dumps([batch, line_number], separators=(",", ":"))
            report["received"] += 1
            source = dict(batch_id=batch, line_number=line_number, receipt_id=receipt,
                          event_source=entry["source"], raw=raw, available_at=stamp(published),
                          received_at=None)
            writes["bronze", receipt] = source
            try:
                try:
                    value = json.loads(raw)
                except json.JSONDecodeError:
                    raise Rejected("invalid_json") from None
                if isinstance(value, dict):
                    source["received_at"] = value.get("received_at")
                reading = self.validate(value, published)
                reading.update(batch_id=batch, receipt_id=receipt)
                key = json.dumps([reading["meter_id"], reading["interval_start"]], separators=(",", ":"))
                version = f"{key}/{reading['revision']}"
                identity = [key, reading["revision"], reading["kwh"]]
                seen = previous("event", reading["event_id"])
                prior = previous("revision", version)
                current = previous("current", key)

                if seen == identity:
                    report["duplicates"] += 1
                    continue
                if seen is not None:
                    raise Rejected("event_id_conflict")
                if prior and prior["kwh"] != reading["kwh"]:
                    raise Rejected("revision_conflict")
                writes["event", reading["event_id"]] = identity
                if prior:
                    report["same_revision"] += 1
                    continue

                writes["revision", version] = reading
                if utc(reading["received_at"]) > utc(reading["interval_start"]) + 2 * STEP:
                    report["late_readings"] += 1
                if current and current["revision"] > reading["revision"]:
                    report["stale"] += 1
                    continue
                writes["current", key] = reading
                report["corrected" if current else "new"] += 1
                affected.add((reading["building_id"], reading["local_date"]))
            except Rejected as exc:
                reason = str(exc)
                report["rejected"] += 1
                report["conflicts"] += reason.endswith("_conflict")
                writes["quarantine", receipt] = dict(source, rejection_reason=reason)

        # Publish every building-day, including days without readings, on the first batch.
        if not self.rows("gold"):
            affected.update((ref["building_id"], str(self.start + timedelta(days=i)))
                            for ref in self.registry.values() for i in range((self.end - self.start).days))
        thresholds = {r["building_id"]: float(r["high_kwh_threshold"]) for r in self.registry.values()}
        new_state = self.state | writes
        groups = {}
        for (kind, _), row in new_state.items():
            if kind == "current":
                groups.setdefault((row["building_id"], row["local_date"]), []).append(row)
        for building, local_day in sorted(affected):
            gold_key = f"{building}/{local_day}"
            writes["gold", gold_key] = daily_row(building, date.fromisoformat(local_day),
                                               groups.get((building, local_day), []), thresholds[building])
            report["affected_days"].append(gold_key)
        writes["batch", batch] = report
        self.store.commit(writes)
        self.state.update(writes)
        return report

    def feature_rows(self, prediction_at):
        return features(self.rows("revision"), self.registry, self.schedules, prediction_at)

    def trace(self, meter_id, interval):
        key = json.dumps([meter_id, stamp(utc(interval))], separators=(",", ":"))
        reading = self.state["current", key]
        gold = self.state["gold", f"{reading['building_id']}/{reading['local_date']}"]
        return dict(indicator=gold, silver_reading=reading, bronze_receipt=self.state["bronze", reading["receipt_id"]])
