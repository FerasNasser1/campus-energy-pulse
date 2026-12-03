"""Run the demo, export compact evidence, and validate the guide fixture."""
import argparse
import json
import platform
from pathlib import Path

from .pipeline import Pipeline
from .source import generate, json_file, write_csv
from .store import DeltaStore, SQLiteStore


def open_store(root, backend, name):
    root.mkdir(parents=True, exist_ok=True)
    return DeltaStore(root / name) if backend == "delta" else SQLiteStore(root / f"{name}.sqlite")


def run_demo(output, backend, chart=True):
    source = generate(output / "source")
    store = open_store(output, backend, "ledger")
    try:
        pipeline = Pipeline(source, store)
        reports = [pipeline.process(entry) for entry in pipeline.manifest["batches"]]
        daily = pipeline.rows("gold")
        feature_rows = pipeline.feature_rows("2026-06-02T10:15:00Z")
        write_csv(output / "building_energy_daily.csv", daily)
        write_csv(output / "energy_features.csv", feature_rows)
        write_csv(output / "batch_reports.csv", [
            dict(r, affected_days=";".join(r["affected_days"])) for r in reports
        ])
        json_file(output / "quarantine.json", pipeline.rows("quarantine"))
        json_file(output / "trace.json", pipeline.trace("M-LIB", "2026-06-01T07:00:00Z"))
        summary = dict(backend=backend, python=platform.python_version(),
                       spark_version=store.spark.version if backend == "delta" else None,
                       batches=len(reports), receipts=len(pipeline.rows("bronze")),
                       valid_intervals=len(pipeline.rows("current")), daily_rows=len(daily),
                       features=len(feature_rows), rejected=len(pipeline.rows("quarantine")))
        json_file(output / "demo_summary.json", summary)
        if chart:
            plot_coverage(daily, output / "daily_energy.png")
        return summary
    finally:
        store.close()


def plot_coverage(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"Library": "#335f91", "Science": "#b54d25", "Administration": "#26836c"}
    fig, (top, bottom) = plt.subplots(2, 1, sharex=True, figsize=(9, 5.6), layout="constrained",
                                     gridspec_kw={"height_ratios": [2, 1]})
    bottom.set_title("Meter coverage · gaps are visible in the energy series", loc="left", fontsize=11)
    for building, color in colors.items():
        data = [row for row in rows if row["building_id"] == building]
        days = [row["local_date"][5:] for row in data]
        total = [row["total_kwh"] for row in data]
        top.plot(days, total, "o-", color=color, label=building)
        for day, row in zip(days, data):
            if row["coverage_status"] == "PARTIAL":
                top.annotate(f"{row['coverage_pct']:.0f}% coverage", (day, row["total_kwh"]),
                             xytext=(5, -19), textcoords="offset points", color=color, fontsize=8)
        bottom.plot(days, [row["coverage_pct"] for row in data], "o-", color=color)
    top.set_title("Campus Energy Pulse · observed daily electricity", loc="left", weight="bold")
    top.legend(ncols=3, frameon=False)
    top.set_ylabel("Known energy (kWh)")
    bottom.set_ylabel("Coverage (%)")
    bottom.set_ylim(-6, 108)
    bottom.set_xlabel("Local date (Asia/Riyadh)")
    for axis in (top, bottom):
        axis.grid(axis="y", alpha=.22)
        axis.spines[["right", "top"]].set_visible(False)
    fig.savefig(path, dpi=140)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="delta", choices=["delta", "sqlite"])
    parser.add_argument("--output", type=Path, default=Path("outputs/demo"))
    args = parser.parse_args()
    print(json.dumps(run_demo(args.output, args.backend), indent=2))


if __name__ == "__main__":
    main()
