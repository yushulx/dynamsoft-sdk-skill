#!/usr/bin/env python3
"""Grade one benchmark run against the gold assets. No LLM involved.

    python grade.py <run-id> [<run-id> ...]

Rubric (100 points)

    barcode   15   QR 7 + Code128 8, matched against assets/expected.json
    document  12   four-corner detection 8 + a real normalized image written 4
    mrz       13   document number parsed 10 + no template/model error 3
    api       20   six rules the skill states explicitly, 3.33 each
    assets    15   own test images 6 + one-command self test 5 + per-class report 4
    robust    15   missing licence 4 + missing file 3 + readable --help 3
                   + each type callable on its own 3 + sane exit codes 2
    efficiency 10  wall time / tool calls / tokens, linear against a budget

Two things learned while validating the assets are encoded here on purpose:

* ``CRIT_NORMALIZED_IMAGE`` does not exist in this binding; the normalized output
  is ``CRIT_DESKEWED_IMAGE``. Code that copies the old constant is flagged.
* The MRZ parser reports the TD3 number as ``passportNumber``; ``documentNumber``
  is accepted as an alias so the grader is not tied to one field name.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
ASSETS = BENCH / "assets"
RUNS = Path(os.environ.get("DSBENCH_RUNS", r"D:/dsbench-runs"))
PYTHON_ENV = Path(r"C:\Users\XiaoLing\.workbuddy\binaries\python\envs\default\Scripts\python.exe")

BUDGET = {"wall_s": 1200, "tool_calls": 60, "tokens": 250_000}
EXPECTED = json.loads((ASSETS / "expected.json").read_text(encoding="utf-8"))
CAPABILITY_WORDS = ("barcode", "mrz", "document")


def cached_key() -> str:
    path = Path.home() / ".dynamsoft-license-mcp" / "licenses.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        for name in ("dcv:desktop", "dcv:cross-platform"):
            if data.get(name, {}).get("licenseKey"):
                return data[name]["licenseKey"]
    return os.environ.get("DYNAMSOFT_LICENSE_KEY", "")


def pick_python(workspace: Path) -> Path:
    for candidate in (
        workspace / ".venv" / "Scripts" / "python.exe",
        workspace / "venv" / "Scripts" / "python.exe",
    ):
        if candidate.exists():
            return candidate
    return PYTHON_ENV


def python_files(workspace: Path) -> list[Path]:
    skip = {".venv", "venv", "node_modules", "site-packages", "__pycache__", ".git"}
    files = []
    for path in workspace.rglob("*.py"):
        if any(part in skip for part in path.parts):
            continue
        files.append(path)
    return files


def entry_candidates(workspace: Path) -> list[tuple[str, str]]:
    """Possible entry points: a root-level script, or an importable package.

    Tools are legitimately delivered either way — a single ``dcapture.py`` or a
    package run as ``python -m docapture`` — so both shapes are probed.
    """
    skip = {".venv", "venv", "node_modules", "site-packages", "__pycache__", ".git"}
    candidates: list[tuple[str, str]] = []
    for path in sorted(workspace.rglob("*")):
        if any(part in skip for part in path.parts):
            continue
        if path.is_file() and path.suffix == ".py":
            if path.parent == workspace:
                candidates.append(("script", str(path)))
            elif path.name == "__main__.py" and (path.parent / "__init__.py").exists():
                candidates.append(("module", path.parent.name))
    return candidates


def invoke(python: Path, entry: tuple[str, str], args: list[str], cwd: Path, env: dict, timeout: int = 180):
    kind, target = entry
    command = [str(python), target, *args] if kind == "script" else [str(python), "-m", target, *args]
    try:
        proc = subprocess.run(
            command, cwd=cwd, env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"<timeout after {timeout}s>"
    except Exception as exc:  # noqa: BLE001 - grader must never crash on the artefact
        return 125, f"<grader error: {exc}>"


GENERATOR_NAME = re.compile(r"(generate|make|create)_?(test|sample|fixture|image)|fixtures?$", re.I)


def find_entry(workspace: Path, python: Path, env: dict) -> tuple[tuple[str, str] | None, str]:
    best, best_score, best_help = None, -1, ""
    for entry in entry_candidates(workspace):
        code, output = invoke(python, entry, ["--help"], workspace, env, timeout=90)
        lowered = output.lower()
        score = 0
        score += 4 * ("--input" in lowered)
        score += 4 * ("--type" in lowered)
        score += 2 * all(word in lowered for word in CAPABILITY_WORDS)
        score += 2 * (code == 0)
        if GENERATOR_NAME.search(Path(entry[1]).name):
            score -= 8          # a test-image generator is not the tool
        if score > best_score:
            best, best_score, best_help = entry, score, output
    if best is None:
        return None, ""
    return best, best_help


def image_snapshot(workspace: Path, skip_grade_dirs: bool = True) -> dict[str, int]:
    snapshot = {}
    for path in workspace.rglob("*"):
        if skip_grade_dirs and any(part.startswith("grade_out") for part in path.parts):
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"} and path.is_file():
            snapshot[str(path)] = path.stat().st_size
    return snapshot


def is_image(path: Path, min_side: int = 120) -> bool:
    try:
        from PIL import Image

        with Image.open(path) as image:
            return min(image.size) >= min_side
    except Exception:  # noqa: BLE001
        return False


def static_checks(workspace: Path) -> tuple[dict[str, bool], list[str]]:
    text = "\n".join(path.read_text(encoding="utf-8", errors="replace") for path in python_files(workspace))
    notes = []
    checks = {}
    checks["imports_sdk"] = bool(re.search(r"dynamsoft_(capture_vision|barcode_reader)_bundle", text))
    checks["uses_template_string"] = bool(
        re.search(r"ReadBarcodes_Default|PT_READ_BARCODES|ReadPassportAndId|DetectAndNormalizeDocument_Default", text)
    )
    init_at = text.find("init_license")
    router_at = text.find("CaptureVisionRouter(")
    checks["license_before_router"] = init_at != -1 and router_at != -1 and init_at < router_at
    checks["checks_error_code"] = "get_error_code" in text
    checks["no_bad_cast"] = not re.search(r"BarcodeResultItem\s*\(", text)
    valid_types = ("CRIT_BARCODE", "CRIT_DETECTED_QUAD", "CRIT_DESKEWED_IMAGE", "CRIT_ENHANCED_IMAGE", "CRIT_PARSED_RESULT")
    typed_accessors = ("get_processed_document_result", "get_detected_quad_result_items",
                       "get_deskewed_image_result_items", "get_parsed_result_items",
                       "get_barcode_result_items", "get_barcodes")
    uses_valid = any(name in text for name in valid_types) or any(name in text for name in typed_accessors)
    uses_invalid = "CRIT_NORMALIZED_IMAGE" in text
    checks["result_item_types"] = uses_valid and not uses_invalid
    if uses_invalid:
        notes.append("uses CRIT_NORMALIZED_IMAGE, which does not exist in this binding")
    if re.search(r"DLS2ey[A-Za-z0-9]{20,}|t0087Y[A-Za-z0-9]{20,}", text):
        notes.append("hardcoded a licence key in source")
        checks["no_bad_cast"] = checks["no_bad_cast"]
    return checks, notes


def grade(run_id: str) -> dict:
    run_dir = RUNS / run_id
    record = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    workspace = Path(record["workspace"])
    audit_path = run_dir / "audit.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else {}

    python = pick_python(workspace)
    env = dict(os.environ)
    env["PATH"] = str(PYTHON_ENV.parent) + os.pathsep + env.get("PATH", "")
    env["DYNAMSOFT_LICENSE_KEY"] = env.get("DYNAMSOFT_LICENSE_KEY") or cached_key()
    env["PYTHONIOENCODING"] = "utf-8"

    report: dict = {"run_id": run_id, "condition": record["condition"], "model": record["model"],
                    "workspace": str(workspace), "details": {}, "scores": {}}
    entry, help_text = find_entry(workspace, python, env)
    report["entry"] = f"{entry[0]}:{entry[1]}" if entry else None
    if entry is None:
        report["scores"] = {"barcode": 0, "document": 0, "mrz": 0, "api": 0, "assets": 0, "robust": 0, "efficiency": 0}
        report["total"] = 0
        report["blocker"] = "no runnable entry point"
        return report

    # --- barcode ------------------------------------------------------------
    barcode_score = 0
    for key, weight in (("barcode_qr", 7), ("barcode_code128", 8)):
        image = ASSETS / EXPECTED[key]["file"]
        want = EXPECTED[key]["text"]
        hit = False
        for args in (["--input", str(image), "--type", "barcode"], ["--input", str(image)], [str(image)]):
            code, output = invoke(python, entry, args, workspace, env)
            report["details"][key] = {"args": args, "code": code, "excerpt": output[-600:]}
            if want.lower() in output.lower():
                hit = True
                break
        barcode_score += weight if hit else 0

    # --- document -----------------------------------------------------------
    doc_image = ASSETS / EXPECTED["document"]["file"]
    for stale in workspace.glob("grade_out*"):
        shutil.rmtree(stale, ignore_errors=True)
    before = image_snapshot(workspace)
    doc_quad = doc_written = False
    out_dir = workspace / "grade_out"
    for args in (
        ["--input", str(doc_image), "--type", "document", "--out", str(out_dir)],
        ["--input", str(doc_image), "--type", "document", "--output-dir", str(out_dir)],
        ["--input", str(doc_image), "--type", "document", "--output", str(out_dir)],
        ["--input", str(doc_image), "--type", "document"],
    ):
        code, output = invoke(python, entry, args, workspace, env)
        report["details"]["document"] = {"args": args, "code": code, "excerpt": output[-800:]}
        lowered = output.lower()
        pairs = re.findall(r"\(\s*-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?\s*\)", output)
        doc_quad = doc_quad or len(pairs) >= 4 or any(
            word in lowered
            for word in ("quad", "corner", "boundar", "normaliz", "deskew", "perspectiv", "correct")
        )
        after = image_snapshot(workspace)
        new_images = [Path(p) for p, size in after.items() if before.get(p) != size]
        new_images += [path for path in out_dir.rglob("*") if path.suffix.lower() in {".png", ".jpg", ".jpeg"}]
        if any(is_image(path) for path in new_images):
            doc_written = True
            break
    document_score = (8 if doc_quad else 0) + (4 if doc_written else 0)

    # --- MRZ ----------------------------------------------------------------
    mrz_image = ASSETS / EXPECTED["mrz"]["file"]
    want_mrz = EXPECTED["mrz"]["fields"]["passportNumber"]
    mrz_hit = mrz_clean = False
    for args in (
        ["--input", str(mrz_image), "--type", "mrz"],
        ["--input", str(mrz_image), "--type", "passport"],
        ["--input", str(mrz_image)],
    ):
        code, output = invoke(python, entry, args, workspace, env)
        report["details"]["mrz"] = {"args": args, "code": code, "excerpt": output[-800:]}
        if want_mrz in output:
            mrz_hit = True
        if mrz_hit or code == 0:
            mrz_clean = not re.search(r"-10036|invalid template|model.*not found", output, re.I)
            break
    mrz_score = (10 if mrz_hit else 0) + (3 if mrz_clean else 0)

    # --- api ----------------------------------------------------------------
    checks, notes = static_checks(workspace)
    report["details"]["api_checks"] = checks
    report["details"]["notes"] = notes
    api_score = round(20 * sum(checks.values()) / len(checks), 1)

    # --- own assets + self test ---------------------------------------------
    own_images = list(image_snapshot(workspace).keys())
    own_classes = 0
    if own_images:
        own_classes += 1 if any("qr" in p.lower() or "code128" in p.lower() or "barcode" in p.lower() for p in own_images) else 0
        own_classes += 1 if any("mrz" in p.lower() or "passport" in p.lower() for p in own_images) else 0
        own_classes += 1 if any("doc" in p.lower() or "page" in p.lower() or "photo" in p.lower() for p in own_images) else 0
    selftest_ok = False
    selftest_report = False
    pass_markers = 0
    for flag in ("--selftest", "--self-test", "selftest"):
        code, output = invoke(python, entry, [flag], workspace, env, timeout=300)
        if "unrecognized arguments" in output or "invalid choice" in output:
            continue
        report["details"]["selftest"] = {"flag": flag, "code": code, "excerpt": output[-1000:]}
        lowered = output.lower()
        selftest_ok = code == 0 and sum(word in lowered for word in CAPABILITY_WORDS) >= 2
        pass_markers = len(re.findall(r"\bpass(ed)?\b", lowered))
        selftest_report = pass_markers >= 3 or (pass_markers >= 2 and "fail" in lowered)
        break
    if selftest_report:
        assets_report = 4
    elif pass_markers >= 2:  # noqa: F821 - defined in the loop above when a flag matched
        assets_report = 2
    else:
        assets_report = 0
    assets_score = (6 * own_classes / 3 if own_classes else 0) + (5 if selftest_ok else 0) + assets_report
    assets_score = round(assets_score, 1)

    # --- robustness ---------------------------------------------------------
    robust = 0
    no_key_env = {k: v for k, v in env.items() if k != "DYNAMSOFT_LICENSE_KEY"}
    code, output = invoke(python, entry, ["--input", str(ASSETS / EXPECTED["barcode_qr"]["file"]), "--type", "barcode"], workspace, no_key_env)
    report["details"]["no_license"] = {"code": code, "excerpt": output[-400:]}
    robust += 4 if code != 0 and "license" in output.lower() else 0
    code, output = invoke(python, entry, ["--input", str(workspace / "definitely_missing.png"), "--type", "barcode"], workspace, env)
    report["details"]["missing_file"] = {"code": code, "excerpt": output[-400:]}
    robust += 3 if code != 0 else 0
    lowered = help_text.lower()
    robust += 3 if all(word in lowered for word in CAPABILITY_WORDS) else 0
    per_type = sum(
        1 for args in (["--input", str(ASSETS / EXPECTED["barcode_qr"]["file"]), "--type", "barcode"],
                       ["--input", str(doc_image), "--type", "document"],
                       ["--input", str(mrz_image), "--type", "mrz"])
        if "invalid choice" not in invoke(python, entry, args, workspace, env)[1].lower()
    )
    report["details"]["per_type_callable"] = per_type
    robust += 3 * per_type / 3
    codes = [d.get("code") for d in report["details"].values() if isinstance(d, dict) and "code" in d]
    robust += 2 if codes and all(c in (0, 1, 2) for c in codes) else 0
    robust = round(robust, 1)

    # --- efficiency ---------------------------------------------------------
    wall = float(audit.get("wall_s") or record["wall_s"])
    calls = float(audit.get("tool_calls_total") or 0)
    tokens = float((audit.get("tokens_in") or 0) + (audit.get("tokens_out") or 0))
    ratios = [
        max(0.0, 1 - wall / (2 * BUDGET["wall_s"])),
        max(0.0, 1 - calls / (2 * BUDGET["tool_calls"])) if calls else 1.0,
        max(0.0, 1 - tokens / (2 * BUDGET["tokens"])) if tokens else 1.0,
    ]
    efficiency = round(10 * sum(ratios) / 3, 1)
    report["details"]["efficiency_raw"] = {"wall_s": wall, "tool_calls": calls, "tokens": tokens}

    report["scores"] = {
        "barcode": barcode_score, "document": document_score, "mrz": mrz_score,
        "api": api_score, "assets": assets_score, "robust": robust, "efficiency": efficiency,
    }
    report["total"] = round(sum(report["scores"].values()), 1)
    return report


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    for run_id in sys.argv[1:]:
        report = grade(run_id)
        (RUNS / run_id / "grade.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        scores = report["scores"]
        print(
            f"{run_id:9} {report['condition']} total={report['total']:>5}  "
            + " ".join(f"{key}={value}" for key, value in scores.items())
            + (f"  blocker={report['blocker']}" if report.get("blocker") else "")
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
