"""Daily coverage and historical feature contracts."""
from datetime import time, timedelta
from .source import LOCAL, STEP, midnight, stamp, utc


def daily_row(building, day, rows, threshold):
    start = midnight(day)
    end = midnight(day + timedelta(days=1))
    expected = int((end - start) / STEP)
    accepted = len(rows)
    return dict(building_id=building, local_date=str(day),
                total_kwh=round(sum(r["kwh"] for r in rows), 3) if rows else None,
                spike_intervals=sum(r["kwh"] > threshold for r in rows),
                expected_intervals=expected, accepted_intervals=accepted,
                coverage_pct=round(100 * accepted / expected, 4),
                coverage_status="NO_READINGS" if not rows else
                ("COMPLETE" if accepted == expected else "PARTIAL"))


def features(history, registry, schedules, prediction_at):
    prediction = utc(prediction_at)
    local = prediction.astimezone(LOCAL)
    # If the prediction is off-grid, use the latest completed grid boundary.
    boundary = prediction.replace(minute=(prediction.minute // 15) * 15, second=0, microsecond=0)
    known = {}
    for row in history:
        interval = utc(row["interval_start"])
        if interval + STEP <= prediction and utc(row["available_at"]) <= prediction:
            key = row["meter_id"], interval
            if key not in known or row["revision"] > known[key]["revision"]:
                known[key] = row
    result = []
    for meter, reference in sorted(registry.items()):
        building = reference["building_id"]
        opening, closing = schedules[building, local.weekday()]
        operating = bool(opening and time.fromisoformat(opening) <= local.time() < time.fromisoformat(closing))
        readings = {interval: row for (key, interval), row in known.items() if key == meter}
        window = [r["kwh"] for interval, r in readings.items() if boundary - 4 * STEP <= interval < boundary]
        last = max(readings, default=None)
        result.append(dict(meter_id=meter, prediction_at=stamp(prediction),
                           last_known_kwh=None if last is None else readings[last]["kwh"],
                           last_known_interval=None if last is None else stamp(last),
                           avg_four_intervals_kwh=round(sum(window) / len(window), 3) if window else None,
                           window_readings=len(window), window_incomplete=len(window) < 4,
                           operating_hours=operating))
    return result
