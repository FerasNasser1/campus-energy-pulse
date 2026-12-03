"""Assemble the main and daily notebooks and save portable execution evidence."""
import base64
import contextlib
import io
import json
import os
import sys
from pathlib import Path

from pulse.source import json_file

SETUP = '''import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("PULSE_PROJECT_DIR", Path.cwd())).resolve()
if not (ROOT / "src/pulse").is_dir():
    raise FileNotFoundError("Set PULSE_PROJECT_DIR to the unpacked Campus Energy Pulse project folder.")
BACKEND = os.environ.get("PULSE_BACKEND", "delta")
if BACKEND not in {"delta", "sqlite"}:
    raise ValueError("Choose delta or sqlite for PULSE_BACKEND.")
if BACKEND == "delta" and "pulse.notebook" not in sys.modules:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", str(ROOT / "requirements.txt")], check=True)
sys.path.insert(0, str(ROOT / "src"))
from pulse.notebook import stage, show
OUTPUT = ROOT / "outputs" / f"notebook_{BACKEND}"
print(f"Backend: {BACKEND} | workspace: {OUTPUT.relative_to(ROOT)}")
'''
DAYS = [
    ("Generate and ingest", "Generate three metered buildings and seven days of 15-minute synthetic readings with seed 214. Commit the first JSONL batch with its original lines and checkpoint."),
    ("Validate and merge", "Resume the Day 1 workspace and process the next batch. Silver identifies a reading by meter and UTC interval. Only valid revisions enter its tables."),
    ("Correct and retain history", "Apply the correction and late-reading batch. Inspect the affected building-days and retain the original accepted revision for historical reads."),
    ("Monitor and finish ingestion", "Process the remaining batches. Track message and reading counts independently, and keep rejected input in quarantine with a reason and receipt ID."),
    ("Publish and test", "Export the daily report and point-in-time features, trace a reading to Bronze, and run all acceptance cases on a separate fixture."),
]
DAY_FIVE = '''from tempfile import TemporaryDirectory
from pulse.acceptance import verify
from pulse.run import run_demo
from pulse.source import json_file

summary = run_demo(OUTPUT, BACKEND)
show(summary)
with TemporaryDirectory(prefix="pulse-acceptance-") as work:
    results = verify(ROOT / "data/acceptance", Path(work), BACKEND)
json_file(OUTPUT / "acceptance_results.json", results)
show(results)
'''
CHART = '''from IPython.display import Image, display
display(Image(filename=str(OUTPUT / "daily_energy.png")))
'''
INTRO = """# Campus Energy Pulse · نبض الحرم

Feras Nasser Alnasser · SDA-DSC-214 optional enrichment challenge

Open the project directory before running this notebook. In Colab, upload and unpack the repository ZIP in Files, then add a setup cell setting `os.environ["PULSE_PROJECT_DIR"]` to the extracted folder. See README for CPU and Java requirements. Use a new runtime or a new project directory for an independent replay.

The default is Delta Lake. The saved notebook outputs identify the SQLite backend used for the portable verification. Run the sections in sequence to generate fresh native evidence."""
EXPLANATION = """The lower panel reports percentage coverage. A missing day produces a gap in the energy line. On June 3, Science records a measured zero with 96 accepted intervals. On June 4, the Library's total is partial because 12 intervals are absent."""


def markdown(source):
    return {"cell_type": "markdown", "metadata": {}, "source": source.splitlines(keepends=True)}


def code(source, number, result, style="stream"):
    output = {"output_type": "stream", "name": "stdout", "text": result.splitlines(keepends=True)}
    if style == "png":
        output = {"output_type": "display_data", "data": {"image/png": result}, "metadata": {}}
    return {"cell_type": "code", "execution_count": number, "metadata": {},
            "outputs": [output], "source": source.splitlines(keepends=True)}


def notebook(path, cells):
    json_file(path, {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3",
                "language": "python", "name": "python3"}, "language_info": {"name": "python"}},
                "nbformat": 4, "nbformat_minor": 4})


def main():
    # Run the same cell source that is embedded in the notebook.
    os.environ["PULSE_BACKEND"] = "sqlite"
    cells = [markdown(INTRO)]
    scope = {}

    def execute(source, number):
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            exec(compile(source, "<notebook>", "exec"), scope)
        return code(source, number, stream.getvalue())

    setup = execute(SETUP, 1)
    cells.append(setup)
    for day, (title, description) in enumerate(DAYS, 1):
        heading = markdown(f"## Day {day} · {title}\n\n{description}")
        source = f"show(stage(OUTPUT, BACKEND, {day}))\n" if day < 5 else DAY_FIVE
        step = execute(source, day + 1)
        section = [heading, step]
        if day == 5:
            compile(CHART, "<notebook>", "exec")
            png = (scope["OUTPUT"] / "daily_energy.png").read_bytes()
            section.extend([code(CHART, 7, base64.b64encode(png).decode(), "png"), markdown(EXPLANATION)])
        cells.extend(section)
        folder = Path(f"day{day:02d}")
        folder.mkdir(exist_ok=True)
        notebook(folder / "STUDENT.ipynb", [heading, setup] + section[1:])
        (folder / "README.md").write_text(
            f"# Day {day} · {title}\n\n{description}\n\n"
            f"[Stage notebook](STUDENT.ipynb) · [Lab notes](../student/day{day:02d}/LAB_NOTES.md)\n"
        )
    notebook(Path("Campus_Energy_Pulse.ipynb"), cells)


if __name__ == "__main__":
    main()
