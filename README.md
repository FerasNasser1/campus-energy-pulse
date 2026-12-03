# Campus Energy Pulse | نبض الحرم

A PySpark and Delta Lake pipeline for tracking electricity use and coverage across a fictional campus. It processes meter readings, applies revisions, and prepares time-aware features for next-hour forecasting.

**Main contributor** · [Feras Nasser Alnasser (@FerasNasser1)](https://github.com/FerasNasser1)

SDAIA Academy · Modern Data Engineering for AI Systems

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/FerasNasser1/campus-energy-pulse/blob/main/Campus_Energy_Pulse.ipynb)

[Executed notebook](Campus_Energy_Pulse.ipynb) · [Run instructions](#run-the-project) · [Delta acceptance results](evidence/acceptance.json) · [الشرح بالعربي](LEARNING_AR.md)

![Daily energy and meter coverage across the three simulated campus buildings](evidence/daily_coverage.png)

Administration has a gap on June 3 because it received zero readings. Science recorded zero kWh that day with all 96 intervals present. On June 4, Library's total covers 84 of 96 intervals. [Daily report](evidence/building_energy_daily.csv)

## Project overview

Facilities teams need to distinguish genuine consumption spikes from duplicate readings, corrected values, and missing intervals. The demonstration uses three synthetic buildings, one meter per building, seven days, and 15-minute readings. It received 1,913 messages across 15 batches and retained 1,908 unique readings. [Batch reports](evidence/batch_reports.csv) · [Run summary](evidence/demo_summary.json)

## Key results

### Corrections and late readings

Library's reading at 10:00 Riyadh time on June 1 was corrected from 12 to 25 kWh. The new value exceeds Library's 20 kWh threshold. A late 24 kWh reading contributed to its original local day. [Gold-to-Bronze trace](evidence/trace.json) · [Quarantine](evidence/quarantine.json)

### Features for forecasting

The sample export has one row per meter at the prediction cutoff. Each row records the last known interval, the average and count across the previous four intervals, plus an operating-hours flag. Features use readings that had finished and become available by the cutoff. [Feature sample](evidence/energy_features.csv)

### Acceptance tests

| Case | Observed result |
|---|---|
| Replay | Reprocessing the batch added no unique readings and preserved the existing totals. |
| Resume | Reopening after three batches produced the same six tables and historical features as a full run. |
| Revision handling | The reference building rose from 22 to 26 kWh after a valid correction. Stale and conflicting values preserved the accepted 16 kWh reading. |
| Late reading | The original day gained a third reading. The arrival day still had no readings. |
| Invalid reading | The negative value was quarantined and excluded from energy and coverage. |
| No future leakage | Recomputing the historical feature preserved its two readings and 11 kWh average after later data arrived. |

The four-interval fixture ended at **50 kWh**, **75% window coverage**, and **one spike**. With all 96 daily slots as the denominator, the same three readings gave **3.125% daily coverage**. All six cases passed on PySpark 4.0.1 and Delta Lake 4.0.0 using Python 3.12 and Java 17. The saved notebook demonstration used the portable SQLite backend. [Native Delta results](evidence/acceptance.json) · [Portable results](evidence/acceptance_sqlite.json)

## Technical pipeline

```mermaid
flowchart TD
    A["Meter JSONL and reference CSVs"] --> B["Bronze receipts"]
    B --> C["Silver validation and revision history"]
    C --> D["Quarantine and batch reports"]
    C --> E["Current readings"]
    C --> F["Point-in-time features"]
    E --> G["Daily building indicators"]
```

Batch checkpoints commit with the processed records. Energy totals use accepted readings, and coverage uses the 96 expected daily meter intervals. Times are stored in UTC and displayed using `Asia/Riyadh` for reporting and schedules. The project scope covers simulated data, batch processing, and feature preparation. [Design decisions](evidence/DECISIONS.md) · [Project notes](evidence/PROJECT_NOTES.md)

## Repository structure

| Path | Contents |
|---|---|
| [Campus_Energy_Pulse.ipynb](Campus_Energy_Pulse.ipynb) | Combined notebook with the pipeline, acceptance cases, and chart |
| [energy/](energy/) | Generator, batch pipeline, storage, products, and notebook entry points |
| [tests/](tests/) | Acceptance runner and the independent reference fixture |
| [evidence/](evidence/) | Reports, chart, trace, and verified test results |
| [DATA_DICTIONARY.md](DATA_DICTIONARY.md) | Fields, keys, units, and counting rules |
| [LEARNING_AR.md](LEARNING_AR.md) | Arabic walkthrough |
| [requirements.txt](requirements.txt) | Pinned project dependencies |

## Run the project

### Run locally

Use Python 3.12 and Java 17 or 21. From the repository root, install the pinned packages and run the demo and acceptance suite. The first Spark run downloads the Delta Lake JARs.

```bash
python -m pip install -r requirements.txt
python -m energy.run
python -m tests.acceptance
```

For the portable acceptance suite, run `python -m tests.acceptance --backend sqlite`. Run outputs go under `outputs/`.

### Run in Colab

Open the combined notebook. Add this setup cell above the notebook's first code cell and run it in a fresh CPU runtime with Java 17 or 21.

```python
!git clone https://github.com/FerasNasser1/campus-energy-pulse.git /content/campus-energy-pulse
import os
os.environ["PULSE_PROJECT_DIR"] = "/content/campus-energy-pulse"
```

Run the remaining cells in order. The notebook installs dependencies and uses Delta Lake by default.

## Course credit

*Campus Energy Pulse Student Guide* by Meaad Al-Marri · [Modern Data Engineering for AI Systems (SDA-DSC-214)](https://almiyead-rgb.github.io/masar-ai-data-engineering-ksu/) · [SDAIA Academy](https://github.com/SDAIAAcademy) · #SDAIAAcademy

The demonstration outputs and native acceptance evidence were originally recorded across commits [`70c741b`](https://github.com/FerasNasser1/campus-energy-pulse/commit/70c741bf4a91cb7efdf3488c000cc4f3832810fa) and [`0cf9d84`](https://github.com/FerasNasser1/campus-energy-pulse/commit/0cf9d848efb4429ce955d99d95d8571ecfcfb786). Repository organization follows [Abdulwahab Alnassar's Campus Energy Pulse project](https://github.com/Abdulwahab-Alnassar/campus-energy-pulse).

Codex assisted with implementation, notebook assembly, documentation, and verification.
