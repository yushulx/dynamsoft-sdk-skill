#!/usr/bin/env python3
"""Summarise graded runs into the tables used by README.md and RESULTS.md.

    python summarize.py                 # all runs under DSBENCH_RUNS
    python summarize.py --markdown      # emit the markdown blocks only

Reads ``run.json``, ``audit.json`` and ``grade.json`` for every run that has all
three, groups by condition and model, and reports means with ranges.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
from pathlib import Path

RUNS = Path(os.environ.get("DSBENCH_RUNS", r"D:/dsbench-runs"))

DIMENSIONS = ["barcode", "document", "mrz", "api", "assets", "robust", "efficiency"]
HEADERS = ["total", *DIMENSIONS, "wall_s", "tool_calls", "tokens"]


def load(run_dir: Path) -> dict | None:
    try:
        record = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        grade = json.loads((run_dir / "grade.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    if record.get("exit_code") != 0 or record.get("timed_out") or not grade.get("total"):
        return None
    audit_path = run_dir / "audit.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else {}
    row = {
        "run_id": record["run_id"],
        "condition": record["condition"],
        "model": record["model"].split("/")[-1],
        "total": grade["total"],
        "wall_s": round(audit.get("wall_s") or record["wall_s"], 1),
        "tool_calls": audit.get("tool_calls_total", 0),
        "tokens": (audit.get("tokens_in", 0) or 0) + (audit.get("tokens_out", 0) or 0),
        "skills_loaded": audit.get("skills_loaded", []),
        "contaminated": audit.get("contaminated", False),
        "blocker": grade.get("blocker", ""),
    }
    for dimension in DIMENSIONS:
        row[dimension] = grade["scores"].get(dimension, 0)
    return row


def fmt(values: list[float]) -> str:
    if not values:
        return "-"
    mean = statistics.fmean(values)
    if len(values) == 1:
        return f"{mean:.1f}"
    return f"{mean:.1f} ({min(values):.1f}-{max(values):.1f})"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--models", default="", help="comma list of model name fragments to keep")
    args = parser.parse_args()

    rows = [row for row in (load(path) for path in sorted(RUNS.iterdir()) if path.is_dir()) if row]
    if args.models:
        wanted = [fragment.strip().lower() for fragment in args.models.split(",")]
        rows = [row for row in rows if any(fragment in row["model"].lower() for fragment in wanted)]
    if not rows:
        print("no graded runs found")
        return 2

    groups: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        groups.setdefault((row["condition"], row["model"]), []).append(row)

    header = "| Condition | Model | " + " | ".join(
        ["Total", *[dim.capitalize() for dim in DIMENSIONS], "Time (s)", "Tool calls", "Tokens"]
    ) + " |"
    rule = "| --- | --- | " + " | ".join(["---"] * len(HEADERS)) + " |"
    print(header)
    print(rule)
    for (condition, model), items in sorted(groups.items()):
        cells = [fmt([row["total"] for row in items])]
        cells += [fmt([row[dim] for row in items]) for dim in DIMENSIONS]
        cells.append(fmt([row["wall_s"] for row in items]))
        cells.append(fmt([float(row["tool_calls"]) for row in items]))
        cells.append(fmt([float(row["tokens"]) for row in items]))
        print(f"| {condition} | {model} | " + " | ".join(cells) + " |")

    print()
    print("| Run | Cond | Total | Skills loaded | Contaminated | Blocker |")
    print("| --- | --- | --- | --- | --- | --- |")
    for row in sorted(rows, key=lambda item: (item["condition"], item["model"], item["run_id"])):
        skills = ", ".join(row["skills_loaded"]) or "-"
        print(
            f"| {row['run_id']} | {row['condition']} | {row['total']} | {skills} | "
            f"{'yes' if row['contaminated'] else 'no'} | {row['blocker'] or '-'} |"
        )

    if args.markdown:
        return 0
    contaminated = [row["run_id"] for row in rows if row["contaminated"]]
    print(f"\nruns: {len(rows)}  contaminated: {len(contaminated)} {contaminated or ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
