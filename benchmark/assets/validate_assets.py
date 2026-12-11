#!/usr/bin/env python3
"""Validate the gold assets against a reference implementation.

This is the gate that must pass before any benchmark run: if the reference code
cannot decode our own images, the images are wrong and every graded run would be
scored against a broken ground truth.

It also doubles as a fact-check of the skill's claims (for example that
``ReadPassportAndId`` is a working template string on Python).

    set DYNAMSOFT_LICENSE_KEY=...        (or rely on the cached MCP trial key)
    python validate_assets.py [--json report.json]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHED_LICENSES = Path(os.path.expanduser("~")) / ".dynamsoft-license-mcp" / "licenses.json"


def license_key() -> str:
    key = os.environ.get("DYNAMSOFT_LICENSE_KEY", "").strip()
    if key:
        return key
    if CACHED_LICENSES.exists():
        data = json.loads(CACHED_LICENSES.read_text(encoding="utf-8"))
        for name in ("dcv:desktop", "dcv:cross-platform"):
            if data.get(name, {}).get("licenseKey"):
                return data[name]["licenseKey"]
    raise SystemExit("no license: set DYNAMSOFT_LICENSE_KEY or fetch a trial key")


def save_image_data(image_data, path: Path) -> int:
    """Write a Dynamsoft ImageData to disk.

    The Python binding has no ``save_to_file`` on the image item nor on ImageData:
    you get raw bytes plus stride and must rebuild the bitmap yourself.
    """
    from PIL import Image

    width, height = image_data.get_width(), image_data.get_height()
    stride = image_data.get_stride()
    raw = bytes(image_data.get_bytes())
    channels = max(1, stride // max(width, 1))
    mode = {1: "L", 3: "RGB", 4: "RGBA"}.get(channels)
    if mode is None:
        raise RuntimeError(f"unsupported stride/width ratio {stride}/{width}")
    image = Image.frombytes(mode, (width, height), raw, "raw", mode, stride)
    image.save(path, quality=92)
    return path.stat().st_size


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", type=Path, help="write the report here")
    args = parser.parse_args()

    from dynamsoft_capture_vision_bundle import (
        CaptureVisionRouter,
        EnumCapturedResultItemType,
        EnumErrorCode,
        LicenseManager,
    )

    code, message = LicenseManager.init_license(license_key())
    if code != EnumErrorCode.EC_OK:
        print(f"FAIL license: {code} {message}")
        return 1

    expected = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
    router = CaptureVisionRouter()
    report: dict[str, dict] = {}

    def record(name: str, ok: bool, detail: str) -> None:
        report[name] = {"ok": ok, "detail": detail}
        print(f"{'PASS' if ok else 'FAIL'}  {name:12} {detail}")

    # --- barcode (QR + Code128) -------------------------------------------------
    for name in ("barcode_qr", "barcode_code128"):
        path = HERE / expected[name]["file"]
        result = router.capture(str(path), "ReadBarcodes_Default")
        texts = [
            item.get_text()
            for item in result.get_items()
            if item.get_type() == EnumCapturedResultItemType.CRIT_BARCODE
        ]
        want = expected[name]["text"]
        ok = want in texts
        record(name, ok, f"want={want!r} got={texts}")

    # --- document --------------------------------------------------------------
    doc = expected["document"]
    result = router.capture(str(HERE / doc["file"]), "DetectAndNormalizeDocument_Default")
    quads = []
    normalized = 0
    for item in result.get_items():
        if item.get_type() == EnumCapturedResultItemType.CRIT_DETECTED_QUAD:
            quads.append(item.get_location().points)
        elif item.get_type() == EnumCapturedResultItemType.CRIT_DESKEWED_IMAGE:
            # 3.6 renamed the "normalized image" item: CRIT_NORMALIZED_IMAGE does not
            # exist in this binding, the deskewed image is the normalized output.
            normalized = save_image_data(item.get_image_data(), HERE / "_normalized_check.jpg")
    ok = bool(quads) and len(quads[0]) == 4 and normalized > 1000
    record("document", ok, f"quads={len(quads)} corners={len(quads[0]) if quads else 0} normalized_bytes={normalized}")

    # --- MRZ -------------------------------------------------------------------
    mrz = expected["mrz"]
    result = router.capture(str(HERE / mrz["file"]), "ReadPassportAndId")
    fields: dict[str, str] = {}
    for item in result.get_items():
        if item.get_type() != EnumCapturedResultItemType.CRIT_PARSED_RESULT:
            continue
        for field in ("documentNumber", "nationality", "passportNumber", "issuingState"):
            try:
                value = item.get_field_value(field)
            except Exception:  # field not present on this item
                continue
            if value:
                fields.setdefault(field, value)
    err = result.get_error_code()
    want = mrz["fields"]["passportNumber"]
    got = fields.get("documentNumber") or fields.get("passportNumber") or ""
    ok = want in got
    record("mrz", ok, f"err={err} want={want!r} fields={fields}")

    failed = [name for name, entry in report.items() if not entry["ok"]]
    print(f"\n{len(report) - len(failed)}/{len(report)} assets validated")
    if args.json:
        args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
