# Campus Energy Pulse · نبض الحرم

**Feras Nasser Alnasser** · Modern Data Engineering for AI Systems (SDA-DSC-214)

Campus Energy Pulse tracks simulated 15-minute electricity consumption. It keeps the raw feed, rejects invalid readings, applies approved revisions, and reports meter coverage alongside consumption. The feature table reconstructs what the pipeline knew at prediction time.

[Combined Colab notebook](Campus_Energy_Pulse.ipynb) · [Project write-up and lab evidence](student/PROJECT_README.md) · [Acceptance results](student/results/acceptance_results.json)

## Key results

| Check | Observed result |
|---|---|
| Seven-day demonstration | 15 batches delivered 1,913 messages. Silver retained 1,908 unique intervals. |
| Coverage | Library had 84 of 96 intervals on June 4. Administration had no readings on June 3, while Science recorded zero kWh with all 96 intervals present. |
| Reference fixture | The four-interval example ends at 50 kWh, 75% coverage, and one spike. The same three accepted intervals give 3.125% coverage over a full 96-interval day. |
| Recovery and cutoff | The resumed run matched the full run. Recomputing the historical feature after a correction and late reading returned the same row. |

The committed evidence was executed on Python 3.12.16 with the SQLite reference backend. The native Delta Lake backend is implemented and selected by default. The six acceptance cases also passed on PySpark 4.0.1 and Delta Lake 4.0.0 using Python 3.12 and Java 17. [Native Delta acceptance results](student/results/delta_acceptance_results.json)

## Repository structure

| Location | Contents |
|---|---|
| [Campus_Energy_Pulse.ipynb](Campus_Energy_Pulse.ipynb) | The complete five-stage notebook |
| [Day 1](day01/) · [Day 2](day02/) · [Day 3](day03/) · [Day 4](day04/) · [Day 5](day05/) | Daily notebooks and guides |
| [student/](student/) | Project write-up, decisions, lab notes, and evidence |
| [data/acceptance/](data/acceptance/) | Independent small fixture with known results |
| [src/pulse/](src/pulse/) | Generator, validation, incremental storage, products, and acceptance checks |
| [docs/](docs/) · [environment/](environment/) | Field dictionary, architecture, and runtime details |

## Run from a fresh environment

Use Python 3.12 and Java 17 or 21 for the default Spark path. From the project root:

```bash
python -m pip install -r requirements.txt
PYTHONPATH=src python -m pulse.run
PYTHONPATH=src python -m pulse.acceptance
```

Colab CPU users can open the combined notebook and extract this project ZIP into the runtime. If the project is under `/content/campus-energy-pulse`, add this cell before the setup cell:

```python
import os
os.environ["PULSE_PROJECT_DIR"] = "/content/campus-energy-pulse"
```

Run top to bottom. The setup cell installs the pinned packages, and the first Spark launch fetches the Delta JARs from Maven Central. The five daily notebooks use the same project folder and checkpoint. For an independent rerun use a fresh folder or runtime. Outputs go to `outputs/` and are ignored by Git.

For a quick portable check with only Python:

```bash
PYTHONPATH=src python -m pulse.acceptance --backend sqlite
```

## Version and course credit

The analysis and acceptance evidence came from implementation commit `70c741bf4a91cb7efdf3488c000cc4f3832810fa`. The later evidence commit packages the observed outputs and documentation.

Based on *Campus Energy Pulse Student Guide* by Meaad Al-Marri, the optional challenge for [Modern Data Engineering for AI Systems](https://almiyead-rgb.github.io/masar-ai-data-engineering-ksu/). [SDAIA Academy](https://github.com/SDAIAAcademy) · #SDAIAAcademy

Codex assisted with implementation, notebook assembly, documentation, and the recorded portable checks. Personal review and testing by the project owner can be recorded here before optional sharing.
