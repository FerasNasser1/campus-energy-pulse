# Data dictionary

| Dataset | Grain and keys | Fields and units |
|---|---|---|
| `meter_events.jsonl` | A received message. `event_id` identifies an event. | `meter_id`, `interval_start` and `received_at` (UTC ISO 8601); `kwh` (interval kWh, up to three decimal places); `revision` (positive integer). |
| `meter_registry.csv` | One meter and one building. `meter_id` key. | `building_id`, `building_type`, `high_kwh_threshold` (interval kWh). |
| `building_schedule.csv` | One building weekday. Key `building_id, weekday`. | `weekday` (Monday 0), `open_local`, `close_local` (24-hour Riyadh local clocks, blank when closed). |
| Bronze `bronze` | One source line. `receipt_id` encodes batch and 1-based line. | `raw` (including line ending), `event_source`, `batch_id`, `line_number`, source `received_at` when supplied, batch `available_at`. |
| Silver `current` and `revision` | Meter and interval, with positive revision added to history key. | Normalized event fields, first accepted batch availability in UTC, local date, `building_id`, Bronze `receipt_id`. |
| Quarantine | One rejected Bronze receipt. | Source provenance with a machine-readable `rejection_reason`. |
| `building_energy_daily` | `building_id, local_date` | Nullable `total_kwh`, count of `spike_intervals` strictly over the threshold, `expected_intervals`, `accepted_intervals`, `coverage_pct` (0–100), `coverage_status`. |
| `energy_features` | `meter_id, prediction_at` (UTC) | Nullable `last_known_kwh`, nullable UTC `last_known_interval`, nullable `avg_four_intervals_kwh`, `window_readings` (0–4), `window_incomplete`, `operating_hours`. |
| Batch report and resume point | One completed `batch_id` | `published_at`, source digest, received, duplicates, rejected, conflicts, new, corrected, stale, same revision, late readings, and affected building-days. |

CSV uses an empty field for null. Delta stores the kind, logical key and record payload together to preserve the update boundary across all layers.
