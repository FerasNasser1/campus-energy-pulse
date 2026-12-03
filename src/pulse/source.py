"""Generate and load the synthetic source files."""
import csv
import json
import random
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

LOCAL = ZoneInfo("Asia/Riyadh")
STEP = timedelta(minutes=15)
START = date(2026, 6, 1)
SEED = 214


def utc(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Timestamp requires an explicit UTC offset")
    return stamp.astimezone(timezone.utc)


def stamp(value):
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def midnight(day):
    return datetime.combine(day, time.min, LOCAL).astimezone(timezone.utc)


def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def json_file(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def event(event_id, meter, interval, kwh, revision=1, received=None):
    return dict(event_id=event_id, meter_id=meter, interval_start=stamp(interval),
                received_at=stamp(received or (interval + STEP + timedelta(minutes=2))),
                kwh=kwh, revision=revision)


def references(root, meters):
    root.mkdir(parents=True, exist_ok=True)
    write_csv(root / "meter_registry.csv", [
        dict(meter_id=meter, building_id=building, building_type=kind,
             high_kwh_threshold=threshold)
        for meter, building, kind, threshold in meters
    ])
    write_csv(root / "building_schedule.csv", [
        dict(building_id=building, weekday=weekday,
             open_local="07:00" if weekday < 5 else "",
             close_local="18:00" if weekday < 5 else "")
        for _, building, _, _ in meters for weekday in range(7)
    ])


def batch(root, name, published, events):
    file = root / "batches" / f"{name}.jsonl"
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("w", encoding="utf-8", newline="\n") as stream:
        for row in events:
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")
    return dict(batch_id=name, published_at=stamp(published), source=f"batches/{file.name}")


def generate(root, seed=SEED):
    rng = random.Random(seed)
    meters = [("M-LIB", "Library", "library", 20),
              ("M-LAB", "Science", "lab", 28),
              ("M-ADM", "Administration", "office", 16)]
    references(root, meters)
    begins = midnight(START)
    batches = []
    correction_at = begins + 40 * STEP
    late_at = correction_at + 2 * STEP
    repeated = None
    for day_index in range(7):
        day = begins + timedelta(days=day_index)
        for half in range(2):
            rows = []
            for index in range(half * 48, (half + 1) * 48):
                interval = day + index * STEP
                for j, (meter, _, _, _) in enumerate(meters):
                    if ((day_index == 2 and j == 2) or (j == 0 and interval == late_at)
                            or (day_index == 3 and j == 0 and 36 <= index < 48)):
                        continue
                    value = round(4 + j * 2 + (8 if 28 <= index < 72 else 0) + rng.uniform(0, 4), 2)
                    if day_index == 2 and j == 1:
                        value = 0
                    if j == 0 and interval == correction_at:
                        value = 12
                    row = event(f"{meter}-{day_index:02d}-{index:02d}", meter, interval, value)
                    rows.append(row)
                    if repeated is None:
                        repeated = row
            publish = day + (half + 1) * 48 * STEP + timedelta(minutes=5)
            batches.append(batch(root, f"{day_index:02d}-{half}", publish, rows))
            if day_index == 1 and half == 0:
                receive = publish + timedelta(minutes=1)
                batches.append(batch(root, "01-adjustments", receive + timedelta(minutes=1), [
                    repeated,
                    event("correct-lib", "M-LIB", correction_at, 25, 2, receive),
                    event("conflict-lib", "M-LIB", correction_at, 29, 2, receive),
                    event("late-lib", "M-LIB", late_at, 24, received=receive),
                    event("bad-kwh", "M-ADM", day + 45 * STEP, -4, 2, receive),
                    event("bad-meter", "M-UNKNOWN", day + 45 * STEP, 10, received=receive),
                ]))
    json_file(root / "manifest.json", dict(local_start=str(START), days=7, seed=seed, batches=batches))
    # Also provide the consolidated event source, in original batch order.
    with (root / "meter_events.jsonl").open("wb") as stream:
        for entry in batches:
            stream.write((root / entry["source"]).read_bytes())
    return root
