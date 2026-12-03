# Campus Energy Pulse project write-up

The facilities team needs to see whether an apparent rise is a real spike, a replay, a revised reading, or a day with coverage gaps. The pipeline takes batches of simulated meter readings plus fixed building and schedule files. It publishes daily electricity indicators and point-in-time features for possible next-hour forecasting.

## Architecture

```mermaid
flowchart TD
    A["Meter JSONL and reference CSVs"] --> B["Bronze receipts"]
    B --> C["Validation and revision rules"]
    C --> D["Quarantine with reasons"]
    C --> E["Silver current and revision history"]
    E --> F["Gold building-day indicators"]
    E --> G["Point-in-time features"]
    C --> H["Batch report and checkpoint"]
```

A single transaction writes the Bronze receipts, Silver rows, quarantine rows, affected Gold rows, and checkpoint. They are logical tables in one Delta ledger, distinguished by row kind and key. A single consumer writes in publication order. [Decisions](DECISIONS.md) · [Field dictionary](../docs/DATA_DICTIONARY.md)

## Five stages

| Stage | Evidence |
|---|---|
| 1 · Simulated sources and Bronze | [Lab notes](day01/LAB_NOTES.md) · [First batch records](results/batch_reports.csv) |
| 2 · Silver validation and merge | [Lab notes](day02/LAB_NOTES.md) · [Batch report](results/batch_reports.csv) |
| 3 · Revision history and corrections | [Lab notes](day03/LAB_NOTES.md) · [Before and after](results/acceptance_results.json) |
| 4 · Quality, monitoring and resume | [Lab notes](day04/LAB_NOTES.md) · [Quarantine](results/quarantine.json) |
| 5 · Daily and AI products | [Lab notes](day05/LAB_NOTES.md) · [Daily energy](results/building_energy_daily.csv) · [Historical features](results/energy_features.csv) |

## Trace one indicator

Library on 2026-06-01 had two spikes. One was meter `M-LIB` at 07:00 UTC, equivalent to 10:00 Riyadh time. Revision 2 supplied 25 kWh, which exceeds Library's 20 kWh threshold. The Silver row links to the first availability of that revision in `01-adjustments`, line 2, and to the original JSONL in Bronze. The conflicting reading on line 3 has its own quarantine reason. [Full trace](results/trace.json) · [Quarantine sample](results/quarantine.json)

## Operational interpretation

![Daily energy and coverage](results/daily_energy.png)

The visible gap on June 3 corresponds to Administration's absent readings. Science recorded a zero on the same day at full coverage. Library's partial consumption on June 4 comes from 84 accepted intervals, so comparing it with complete days requires checking the accompanying coverage.

## Reproduction and scope

Use the [root run instructions](../README.md) or the [complete notebook](../Campus_Energy_Pulse.ipynb). The batch reports count input messages at receipt grain and the Gold table counts readings at interval grain. The committed [acceptance results](results/acceptance_results.json) identify the backend that ran. The project uses a fixed fictitious campus, a single writer, JSONL batches, and local storage. Forecast model training and infrastructure deployment are outside the challenge scope.
