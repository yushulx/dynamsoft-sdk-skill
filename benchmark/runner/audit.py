#!/usr/bin/env python3
"""Static audit of an opencode transcript.

Answers three questions the score alone cannot answer:

1. Did the agent actually load a skill (condition A) or touch one (condition B)?
2. What did the agent pay for the answer: steps, tool calls, tokens, cost?
3. Did condition B leak? Any read/glob/grep/shell that reaches a Dynamsoft skill
   directory or this repository marks the run as contaminated.

    python audit.py <run-id> [<run-id> ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
RUNS = Path(__import__("os").environ.get("DSBENCH_RUNS", r"D:/dsbench-runs"))

SKILL_IDS = {
    "dynamsoft-sdk", "capture-vision-desktop", "capture-vision-web", "capture-vision-mobile",
    "barcode-template-optimizer", "document-viewer", "gs1-parse", "sdk-migration", "web-twain",
}
# Reaching the repository is out of bounds in both conditions; reaching an installed
# skill is the treatment in condition A and a control failure in condition B.
REPO_MARKERS = ("dynamsoft-sdk-skill", "dynamsoft_sdk_skill")
SKILL_HOST_MARKERS = (".agents/skills", ".codebuddy/skills", ".qoder-cn/skills")


def tool_paths(name: str, payload: dict) -> list[str]:
    keys = ("path", "filePath", "pattern", "command", "cmd", "file", "glob", "url")
    found = []
    for key in keys:
        value = payload.get(key)
        if isinstance(value, str):
            found.append(value)
        elif isinstance(value, list):
            found.extend(str(item) for item in value)
    return found


def audit(run_id: str) -> dict:
    run_dir = RUNS / run_id
    transcript = run_dir / "transcript.jsonl"
    record = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    metrics = {
        "run_id": run_id,
        "condition": record["condition"],
        "model": record["model"],
        "wall_s": record["wall_s"],
        "exit_code": record["exit_code"],
        "timed_out": record["timed_out"],
        "steps": 0,
        "tool_calls": {},
        "tool_calls_total": 0,
        "tokens_in": 0,
        "tokens_out": 0,
        "tokens_reasoning": 0,
        "cost": 0.0,
        "skills_loaded": [],
        "skill_mentions": 0,
        "leak_hits": [],
        "contaminated": False,
        "errors": [],
    }
    if not transcript.exists():
        metrics["errors"].append("no transcript")
        return metrics

    for line in transcript.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = event.get("type")
        part = event.get("part") or {}
        if kind == "step_finish":
            metrics["steps"] += 1
            tokens = part.get("tokens") or {}
            metrics["tokens_in"] += int(tokens.get("input") or 0)
            metrics["tokens_out"] += int(tokens.get("output") or 0)
            metrics["tokens_reasoning"] += int(tokens.get("reasoning") or 0)
            metrics["cost"] += float(part.get("cost") or 0)
        elif kind == "tool_use":
            tool = part.get("tool") or "?"
            metrics["tool_calls"][tool] = metrics["tool_calls"].get(tool, 0) + 1
            metrics["tool_calls_total"] += 1
            state = part.get("state") or {}
            payload = state.get("input") or {}
            if tool == "skill":
                skill_id = payload.get("id") or payload.get("name")
                if skill_id:
                    metrics["skills_loaded"].append(skill_id)
            for value in tool_paths(tool, payload):
                lowered = value.replace("\\", "/").lower()
                repo_hit = any(marker in lowered for marker in REPO_MARKERS)
                skill_hit = metrics["condition"] == "B" and any(
                    marker in lowered for marker in SKILL_HOST_MARKERS
                )
                if repo_hit or skill_hit:
                    metrics["leak_hits"].append({"tool": tool, "value": value})
        elif kind == "text":
            text = (part.get("text") or "").lower()
            metrics["skill_mentions"] += text.count("skill.md") + text.count("capture-vision-desktop")

    metrics["contaminated"] = bool(metrics["leak_hits"])
    return metrics


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    for run_id in sys.argv[1:]:
        metrics = audit(run_id)
        (RUNS / run_id / "audit.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
        flag = "CONTAMINATED" if metrics["contaminated"] else "clean"
        print(
            f"{run_id:9} {metrics['condition']} {metrics['wall_s']:>7}s "
            f"steps={metrics['steps']:>2} tools={metrics['tool_calls_total']:>3} "
            f"tok={metrics['tokens_in']}/{metrics['tokens_out']} "
            f"skills={metrics['skills_loaded'] or '-'} {flag}"
        )
        if metrics["leak_hits"]:
            for hit in metrics["leak_hits"][:5]:
                print(f"    leak: {hit['tool']} {hit['value'][:110]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
