#!/usr/bin/env python3
"""Run the Dynamsoft skill benchmark.

One run = one fresh workspace + one ``opencode run`` with the fixed prompt in
``benchmark/prompt.txt``.

Conditions
----------
A  the normal environment: real home, so the installed skills are advertised.
B  a pristine opencode: ``USERPROFILE``/``HOME`` point at a throw-away directory
   that only carries ``auth.json`` and the same ``opencode.jsonc``. No skills
   exist there, so the agent gets zero Dynamsoft knowledge from the environment.

Both conditions run with ``--standalone`` (their own server, same code path) and
with workspaces **outside** ``C:\\Users\\XiaoLing`` — opencode also scans
``.claude/skills`` / ``.agents/skills`` from the cwd up to the filesystem root, so
a workspace under the real home would leak the skills back into condition B.

    python bench.py --n 1 --models free --conditions A B
    python bench.py --n 3 --models pro,free --conditions A B --grade

Why not move the skill directories out of the way? An earlier attempt did, and
the environment's safe-delete guard aborted a 50+ file batch mid-way. Isolated
HOME does the same job with no writes outside the run directory.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent

DEFAULT_CLI = Path(
    r"C:\Users\XiaoLing\AppData\Local\Programs\ai.opencode.desktop\resources\opencode-cli.exe"
)
CLI = Path(os.environ.get("OPENCODE_CLI", DEFAULT_CLI))
RUNS = Path(os.environ.get("DSBENCH_RUNS", r"D:/dsbench-runs"))
REAL_HOME = Path.home()
PYTHON_ENV = Path(r"C:\Users\XiaoLing\.workbuddy\binaries\python\envs\default\Scripts")

SKILL_NAMES = [
    "dynamsoft-sdk", "capture-vision-desktop", "capture-vision-web", "capture-vision-mobile",
    "barcode-template-optimizer", "document-viewer", "gs1-parse", "sdk-migration", "web-twain",
]
SKILL_HOSTS = [REAL_HOME / ".agents" / "skills", REAL_HOME / ".codebuddy" / "skills",
               REAL_HOME / ".qoder-cn" / "skills"]

MODELS = {
    "pro": "deepseek/deepseek-v4-pro",
    "free": "opencode/deepseek-v4.1-flash-free",
    "lite": "opencode/nemotron-3.5-lightning-free",
    "sav": "opencode/subq-savant-1.4-free",
    "muse": "opencode/muse-ember-1.1-free",
}

PROMPT = (BENCH / "prompt.txt").read_text(encoding="utf-8").strip()
BASELINE_CONFIG = BENCH / "config" / "opencode-baseline.jsonc"
TREATMENT_CONFIG = BENCH / "config" / "opencode-treatment.jsonc"


def cached_key() -> str:
    """Trial key cached by the Dynamsoft license MCP (see PLAN.md stage 0)."""
    path = REAL_HOME / ".dynamsoft-license-mcp" / "licenses.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        for name in ("dcv:desktop", "dcv:cross-platform"):
            key = data.get(name, {}).get("licenseKey")
            if key:
                return key
    raise SystemExit("no DYNAMSOFT_LICENSE_KEY and no cached trial key")


def installed_versions() -> dict[str, str]:
    """Record the SDK build a run actually saw: an agent under test can upgrade it."""
    from importlib.metadata import PackageNotFoundError, version

    found = {}
    for package in ("dynamsoft-capture-vision-bundle", "dynamsoft-barcode-reader-bundle"):
        try:
            found[package] = version(package)
        except PackageNotFoundError:
            found[package] = "missing"
    return found


def skill_visibility() -> list[str]:
    return sorted(name for name in SKILL_NAMES if any((host / name).exists() for host in SKILL_HOSTS))


def recycle(path: Path) -> None:
    """Move an existing artefact aside instead of deleting it.

    Deleting a directory tree of any size is routed through the environment's
    trash helper and can fail closed, so renames keep the runner unblocked.
    """
    if path.exists():
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path.rename(path.with_name(f"{path.name}.prev-{stamp}"))


def make_baseline_home(run_id: str) -> Path:
    """A throw-away home with credentials and config, but no skills."""
    home = RUNS / run_id / "home"
    recycle(home)
    (home / ".local" / "share" / "opencode").mkdir(parents=True)
    (home / ".config" / "opencode").mkdir(parents=True)
    auth = REAL_HOME / ".local" / "share" / "opencode" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / ".local" / "share" / "opencode" / "auth.json")
    config = REAL_HOME / ".config" / "opencode" / "opencode.jsonc"
    if config.exists():
        shutil.copy2(config, home / ".config" / "opencode" / "opencode.jsonc")
    return home


def prepare_workspace(condition: str, run_id: str) -> Path:
    workspace = RUNS / run_id / "workspace"
    recycle(workspace)
    workspace.mkdir(parents=True)
    # Both conditions carry a config: identical web-tool denial (no internet lookup in
    # either arm), plus path protection for the baseline.
    config = BASELINE_CONFIG if condition == "B" else TREATMENT_CONFIG
    shutil.copy(config, workspace / "opencode.jsonc")
    return workspace


def run_once(condition: str, model_key: str, index: int, timeout: int) -> dict:
    model = MODELS[model_key]
    run_id = f"{model_key}-{condition}-{index:02d}"
    run_dir = RUNS / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    workspace = prepare_workspace(condition, run_id)

    env = dict(os.environ)
    env["PATH"] = str(PYTHON_ENV) + os.pathsep + env.get("PATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    env.setdefault("DYNAMSOFT_LICENSE_KEY", cached_key())

    baseline_home = None
    if condition == "B":
        baseline_home = make_baseline_home(run_id)
        # Both spellings: Node's os.homedir() on Windows prefers USERPROFILE.
        env["USERPROFILE"] = str(baseline_home)
        env["HOME"] = str(baseline_home)

    command = [
        str(CLI), "run", "--standalone",
        "--model", model,
        "--auto",
        "--format", "json",
        "--archived",
        "--title", f"dsbench-{run_id}",
        PROMPT,
    ]

    started = time.time()
    exit_code: int | None = None
    timed_out = False
    transcript = run_dir / "transcript.jsonl"
    stderr_path = run_dir / "stderr.log"
    try:
        with transcript.open("w", encoding="utf-8") as out, stderr_path.open("w", encoding="utf-8") as err:
            proc = subprocess.run(command, cwd=workspace, env=env, stdout=out, stderr=err, timeout=timeout)
        exit_code = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True

    record = {
        "run_id": run_id,
        "condition": condition,
        "model": model,
        "index": index,
        "started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started)),
        "wall_s": round(time.time() - started, 1),
        "exit_code": exit_code,
        "timed_out": timed_out,
        "workspace": str(workspace),
        "home": str(baseline_home) if baseline_home else str(REAL_HOME),
        "transcript": str(transcript),
        "sdk_versions": installed_versions(),
        "skills_visible": skill_visibility() if condition == "A" else [],
    }
    (run_dir / "run.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=1)
    parser.add_argument("--models", default="pro", help="comma list of: " + ", ".join(MODELS))
    parser.add_argument("--conditions", nargs="+", default=["A", "B"])
    parser.add_argument("--timeout", type=int, default=1500)
    parser.add_argument("--grade", action="store_true", help="grade each run right after it finishes")
    parser.add_argument("--start-at", type=int, default=1)
    args = parser.parse_args()

    if not CLI.exists():
        print(f"opencode CLI not found: {CLI}", file=sys.stderr)
        return 2
    if REAL_HOME.is_relative_to(RUNS.parent) or RUNS.is_relative_to(REAL_HOME):
        print(f"WARNING: runs root {RUNS} must live outside {REAL_HOME}", file=sys.stderr)

    before = skill_visibility()
    print(f"skills visible before batch: {len(before)} {before}")

    for index in range(args.start_at, args.start_at + args.n):
        for condition in args.conditions:
            for model_key in args.models.split(","):
                record = run_once(condition, model_key.strip(), index, args.timeout)
                print(
                    f"[{record['started']}] {record['run_id']:9} {record['condition']} "
                    f"{record['wall_s']:>7}s exit={record['exit_code']}"
                    f"{' TIMEOUT' if record['timed_out'] else ''}",
                    flush=True,
                )
                if args.grade and not record["timed_out"]:
                    child_env = dict(os.environ, DSBENCH_RUNS=str(RUNS))
                    subprocess.run([sys.executable, str(HERE / "audit.py"), record["run_id"]],
                                   check=False, env=child_env)
                    subprocess.run([sys.executable, str(HERE / "grade.py"), record["run_id"]],
                                   check=False, env=child_env)

    after = skill_visibility()
    print(f"skills visible after batch: {len(after)} {after}")
    return 0 if after == before else 1


if __name__ == "__main__":
    sys.exit(main())
