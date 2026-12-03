"""Small entry points shared by the daily and combined notebooks."""
import json
from pathlib import Path

from .pipeline import Pipeline
from .run import open_store
from .source import generate


def stage(output, backend, number):
    root = Path(output)
    source = root / "source"
    if number == 1:
        generate(source)
    elif not (source / "manifest.json").exists():
        raise FileNotFoundError("Run Day 1 first in this project directory.")
    store = open_store(root, backend, "ledger")
    try:
        p = Pipeline(source, store)
        ranges = {1: (0, 1), 2: (1, 2), 3: (2, 4), 4: (4, 15)}
        begin, end = ranges[number]
        missing = [r["batch_id"] for r in p.manifest["batches"][:begin]
                   if ("batch", r["batch_id"]) not in p.state]
        if missing:
            raise RuntimeError(f"Run the preceding notebooks. Missing checkpoints: {', '.join(missing)}")
        reports = [p.process(entry) for entry in p.manifest["batches"][begin:end]]
        return dict(backend=backend, day=number, receipts_to_date=len(p.rows("bronze")),
                    unique_readings_to_date=len(p.rows("current")),
                    reports=reports if number != 4 else [reports[0], reports[-1]])
    finally:
        store.close()


def show(value):
    print(json.dumps(value, indent=2))
