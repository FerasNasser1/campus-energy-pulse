"""Verify the published acceptance cases against persisted results."""
import argparse
import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from energy.pipeline import Pipeline
from energy.run import open_store
from energy.source import START, STEP, json_file, midnight, stamp


FIXTURE = Path(__file__).resolve().parent / "fixtures" / "acceptance"


def verify(source, work, backend):
    results = {}
    store = open_store(work, backend, "resumed")
    try:
        p = Pipeline(source, store)
        base, repeated, invalid, correction, stale, late = p.manifest["batches"]
        p.process(base)
        gold_before = p.rows("gold")
        original = next(r for r in gold_before if r["building_id"] == "Test Hall" and r["local_date"] == str(START))
        assert original["total_kwh"] == 22 and original["accepted_intervals"] == 2
        clock = midnight(START) + timedelta(hours=9)
        historical_before = p.feature_rows(stamp(clock))
        assert historical_before[0]["avg_four_intervals_kwh"] == 11
        assert historical_before[0]["window_readings"] == 2
        assert historical_before[0]["operating_hours"]
        assert next(r for r in gold_before if r["building_id"] == "Control Hall")["spike_intervals"] == 0

        checkpoint_result = p.process(base)
        assert checkpoint_result["skipped_completed_batch"]
        assert len(p.rows("bronze")) == 3
        duplicate_report = p.process(repeated)
        assert duplicate_report["duplicates"] == 1
        assert p.rows("gold") == gold_before and len(p.rows("current")) == 3
        results["replay"] = dict(checkpoint_skip=True, redelivery_retained_in_bronze=True,
                                 unique_readings=3, dependent_indicators_unchanged=True)

        p.process(invalid)
        assert p.rows("gold") == gold_before
        assert [r["rejection_reason"] for r in p.rows("quarantine")] == ["negative_kwh"]
        results["invalid"] = dict(reason="negative_kwh", coverage_and_consumption_unchanged=True)
        # Stop after checkpointed batches, then reopen the persisted state.
    finally:
        store.close()

    store = open_store(work, backend, "resumed")
    try:
        p = Pipeline(source, store)
        assert len(p.rows("batch")) == 3
        correction_report = p.process(correction)
        trace = p.trace("TEST-A", stamp(midnight(START) + timedelta(hours=8) + STEP))
        updated = trace["indicator"]
        assert correction_report["corrected"] == 1 and trace["silver_reading"]["revision"] == 3
        assert updated["total_kwh"] == 26 and updated["accepted_intervals"] == 2
        assert [r for r in p.rows("gold") if r["building_id"] == "Control Hall"] == [
            r for r in gold_before if r["building_id"] == "Control Hall"
        ]
        gold_after_correction = p.rows("gold")
        stale_report = p.process(stale)
        assert stale_report["stale"] == 1
        assert p.rows("gold") == gold_after_correction
        assert p.trace("TEST-A", trace["silver_reading"]["interval_start"])["silver_reading"]["kwh"] == 16
        assert "revision_conflict" in [r["rejection_reason"] for r in p.rows("quarantine")]
        results["correction"] = dict(before_kwh=original["total_kwh"], after_kwh=updated["total_kwh"],
                                     current_revision=trace["silver_reading"]["revision"],
                                     unaffected_building_unchanged=True, old_value_did_not_return=True,
                                     conflict_rejected=True)

        report = p.process(late)
        assert report["late_readings"] == 1 and report["new"] == 1
        days = {r["local_date"]: r for r in p.rows("gold") if r["building_id"] == "Test Hall"}
        first, second = days[str(START)], days[str(START + timedelta(days=1))]
        assert (first["total_kwh"], first["accepted_intervals"], first["spike_intervals"]) == (50, 3, 1)
        assert (second["total_kwh"], second["accepted_intervals"]) == (None, 0)
        results["late_arrival"] = dict(original_local_date=first["local_date"], total_kwh=first["total_kwh"],
                                       coverage_pct=first["coverage_pct"], accepted_intervals=3,
                                       expected_intervals=first["expected_intervals"],
                                       spike_intervals=first["spike_intervals"],
                                       arrival_day_status=second["coverage_status"])
        historical_after = p.feature_rows(stamp(clock))
        assert historical_after == historical_before
        assert p.feature_rows(late["published_at"])[0]["last_known_kwh"] == 24
        results["no_future_leakage"] = dict(prediction_at=stamp(clock), historical_before=historical_before[0],
                                            historical_after=historical_after[0])
        rows = {k: p.rows(k) for k in ("gold", "current", "revision", "bronze", "quarantine", "batch")}
    finally:
        store.close()

    store = open_store(work, backend, "full")
    try:
        full = Pipeline(source, store)
        for entry in full.manifest["batches"]:
            full.process(entry)
        assert {k: full.rows(k) for k in rows} == rows
        assert full.feature_rows(stamp(clock)) == historical_after
    finally:
        store.close()
    results["resume"] = dict(reopened_after_completed_batches=3, final_tables_match_full_run=True,
                             compared_tables=list(rows))
    # The four-interval reference denominator is intentionally separate from the daily one.
    sample = [r for r in rows["current"] if r["meter_id"] == "TEST-A"]
    window = dict(total_kwh=sum(r["kwh"] for r in sample), accepted=len(sample), expected=4,
                  coverage_pct=100 * len(sample) / 4, spikes=sum(r["kwh"] > 20 for r in sample),
                  invalid_kwh_quarantined=sum(r["rejection_reason"] == "negative_kwh" for r in rows["quarantine"]))
    assert window == dict(total_kwh=50, accepted=3, expected=4, coverage_pct=75, spikes=1, invalid_kwh_quarantined=1)
    return dict(status="PASS", backend=backend, checks=results, four_interval_reference=window)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="delta", choices=["delta", "sqlite"])
    parser.add_argument("--output", type=Path, default=Path("outputs/acceptance_results.json"))
    args = parser.parse_args()
    with TemporaryDirectory(prefix="pulse-acceptance-") as temp:
        report = verify(FIXTURE, Path(temp), args.backend)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    json_file(args.output, report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
