#!/usr/bin/env python3
"""Package a tuned DBR template for the platform the user is actually shipping on.

A Dynamsoft Capture Vision template is one JSON document and it is the same
document on web, Android, iOS and Python. What is *not* the same is the handoff:
where the file goes, which call loads it, and which name to pass when capturing.
Getting that last part wrong fails with `[-10036] The template name is invalid`,
which reads like a broken template rather than a wrong call.

So this script never converts the template. It copies it byte for byte, prints
the SHA-256 so two people can prove they are tuning the same file, and writes one
minimal loading snippet per target plus a README that says where the file goes.

The snippets follow the official guides:
  web      CaptureVisionRouter.initSettings(jsonString), verified in the Codepool
           parameter tuner (demos/barcode-parameter-tuner)
  python   CaptureVisionRouter.init_settings_from_file(), per the Python user
           guide and the 9.x to 11.x migration table
  android  BarcodeScannerConfig.setTemplateFile(), the ready-to-use UI edition;
           the file belongs in src/main/assets/Templates/
  ios      BarcodeScannerConfig.templateFile, the ready-to-use UI edition; the
           file belongs in DynamsoftResources.bundle/Templates/

Usage:
    python tools/export_template.py tuned.json --out pack
    python tools/export_template.py tuned.json --targets web,python

Exit codes: 0 written, 1 invalid template, 2 bad arguments.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

TARGETS = ("web", "python", "android", "ios")

PLACEMENT = {
    "web": ("Serve the JSON next to your page, or inline it as a string.", "CaptureVisionRouter.initSettings()"),
    "python": ("Any path the process can read.", "CaptureVisionRouter.init_settings_from_file()"),
    "android": ("src/main/assets/Templates/", "BarcodeScannerConfig.setTemplateFile()"),
    "ios": ("DynamsoftResources.bundle/Templates/", "BarcodeScannerConfig.templateFile"),
}


def load_template(path: Path) -> tuple[dict, bytes]:
    raw = path.read_bytes()
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        sys.exit(f"error: {path} is not valid UTF-8 JSON ({exc})")
    if not isinstance(document, dict):
        sys.exit(f"error: {path} is not a template document")
    return document, raw


def template_names(document: dict) -> list[str]:
    """Names a capture() call could use against this document.

    Two shapes exist. A DBR 9.x template carries `Name` at the top level; a
    Capture Vision settings document (`output_settings_to_file`, and what the
    parameter tuner exports) carries an array under `CaptureVisionTemplates`,
    and there is usually more than one template in it.
    """
    names: list[str] = []
    top = document.get("Name")
    if isinstance(top, str) and top.strip():
        names.append(top)
    for entry in document.get("CaptureVisionTemplates") or []:
        name = entry.get("Name") if isinstance(entry, dict) else None
        if isinstance(name, str) and name.strip() and name not in names:
            names.append(name)
    return names


def resolve_name(document: dict, requested: str | None, path: Path) -> str:
    names = template_names(document)
    if not names:
        # A document without a name cannot be captured: every platform resolves
        # the template by the name inside the file, not by the file name.
        sys.exit(f"error: {path} declares no template Name, so capture() could never find it")
    if requested:
        if requested not in names:
            sys.exit(
                f"error: --name {requested} is not in {path.name}; available: {', '.join(names)}"
            )
        return requested
    if len(names) == 1:
        return names[0]
    sys.exit(
        f"error: {path.name} carries {len(names)} templates; pick one with "
        f"--name <TemplateName>. Available: {', '.join(names)}"
    )


def web_snippet(name: str) -> str:
    return f'''// {name}.json is the tuned template. Serve it, or inline the JSON as a string.
const response = await fetch("./{name}.json");
const templateJson = await response.text();

await Dynamsoft.License.LicenseManager.initLicense("YOUR_LICENSE_KEY");
const cvRouter = await Dynamsoft.CVR.CaptureVisionRouter.createInstance();
await cvRouter.initSettings(templateJson);

// The second argument is the template NAME inside the file, not the preset you
// started from. Any other name fails with [-10036].
const result = await cvRouter.capture(image, "{name}");

// capture() returns `items`; CRIT_BARCODE is 2.
const barcodes = (result.items || []).filter((item) => item.type === 2);
console.log(barcodes.map((item) => item.text));
'''


def python_snippet(name: str) -> str:
    return f'''"""Requires: pip install dynamsoft-barcode-reader-bundle"""

from dynamsoft_barcode_reader_bundle import *

LicenseManager.init_license("YOUR_LICENSE_KEY")

router = CaptureVisionRouter()
# Loads "{name}.json". The template name inside the file is "{name}".
router.init_settings_from_file("{name}.json")

result = router.capture("image.png", "{name}")

barcodes = result.get_decoded_barcodes_result()
if barcodes is None or barcodes.get_items() == 0:
    print("No barcode detected.")
else:
    for item in barcodes.get_items():
        print(item.get_format_string(), item.get_text())
'''


def android_snippet(name: str) -> str:
    return f'''// Ready-to-use BarcodeScanner edition. Put {name}.json in
// src/main/assets/Templates/ - setTemplateFile() resolves it there, by name.
val config = BarcodeScannerConfig().apply {{
    license = "YOUR_LICENSE_KEY"
    templateFile = "{name}.json"
}}

// For the foundational API, load the same file into a CaptureVisionRouter and
// capture with "{name}"; setTemplateFile() only works on the ready-to-use config.
'''


def ios_snippet(name: str) -> str:
    return f'''// Ready-to-use BarcodeScanner edition. Put {name}.json in
// DynamsoftResources.bundle/Templates/ - the config resolves it there, by name.
let config = BarcodeScannerConfig()
config.license = "YOUR_LICENSE_KEY"
config.templateFile = "{name}.json"

// For the foundational API, load the same file into a CaptureVisionRouter and
// capture with "{name}"; templateFile only works on the ready-to-use config.
'''


BUILDERS = {
    "web": web_snippet,
    "python": python_snippet,
    "android": android_snippet,
    "ios": ios_snippet,
}

EXTENSIONS = {"web": "js", "python": "py", "android": "kt", "ios": "swift"}


def readme(name: str, digest: str, targets: list[str], changed: int | None, others: list[str]) -> str:
    rows = "\n".join(
        f"| {target} | {PLACEMENT[target][0]} | `{PLACEMENT[target][1]}` | `{name}` |"
        for target in targets
    )
    changed_line = (
        f"\nThis template differs from what it was based on in **{changed} parameter(s)**.\n"
        if changed
        else ""
    )
    others_line = (
        f"\n`tuned.json` also contains {len(others)} other template(s) - {', '.join(f'`{n}`' for n in others)}.\n"
        "They ride along when the file is loaded; only the name in the table below is the tuned one.\n"
        if others
        else ""
    )
    return f'''# Template pack: {name}

One template, four platforms. `tuned.json` is the single source of truth - the
snippets load that file, they do not carry a copy of it.

- Template name: `{name}`
- SHA-256: `{digest}`
- Targets: {", ".join(targets)}
{changed_line}{others_line}
| Target | Where the file goes | Loads it with | Capture with |
| --- | --- | --- | --- |
{rows}

## Before you ship

1. Capture with `{name}`, never with the preset you started from. Every platform
   resolves a template by the name inside the file, and a mismatch fails with
   `[-10036]`.
2. If you edit `tuned.json`, re-run the tuner's validation on the same images
   before trusting the numbers in your report - the parameters are the result of
   measured runs, not of a reading of the docs.
3. The SHA-256 above is how you prove two people are tuning the same file.
'''


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("template", type=Path, help="tuned template JSON")
    parser.add_argument("--out", type=Path, default=Path("pack"), help="output directory")
    parser.add_argument(
        "--name",
        default=None,
        help="template name to capture with; required when the file holds several",
    )
    parser.add_argument(
        "--targets",
        default=",".join(TARGETS),
        help=f"comma separated subset of {','.join(TARGETS)} (default: all)",
    )
    parser.add_argument(
        "--changed",
        type=int,
        default=None,
        help="optional count of changed parameters, copied from the tuner's export",
    )
    args = parser.parse_args()

    targets = [t.strip().lower() for t in args.targets.split(",") if t.strip()]
    unknown = [t for t in targets if t not in TARGETS]
    if unknown:
        print(f"error: unknown target(s) {unknown}; choose from {list(TARGETS)}", file=sys.stderr)
        return 2
    if not targets:
        print("error: no targets selected", file=sys.stderr)
        return 2

    document, raw = load_template(args.template)
    name = resolve_name(document, args.name, args.template)
    all_names = template_names(document)
    digest = hashlib.sha256(raw).hexdigest()

    out = args.out
    (out / "snippets").mkdir(parents=True, exist_ok=True)

    # Byte copy, not json.dump: re-serialising would reorder keys and change the
    # hash, which is the one thing the hash exists to prevent.
    (out / "tuned.json").write_bytes(raw)

    for target in targets:
        body = BUILDERS[target](name)
        assert name in body, f"{target} snippet lost the template name"
        (out / "snippets" / f"{target}.{EXTENSIONS[target]}").write_text(body, encoding="utf-8")

    others = [n for n in all_names if n != name]
    (out / "README.md").write_text(
        readme(name, digest, targets, args.changed, others), encoding="utf-8"
    )

    print(f"template : {name}")
    print(f"sha256   : {digest}")
    print(f"targets  : {', '.join(targets)}")
    print(f"written  : {out}/tuned.json + {len(targets)} snippet(s) + README.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
