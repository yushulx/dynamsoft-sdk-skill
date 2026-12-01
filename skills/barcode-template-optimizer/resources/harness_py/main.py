#!/usr/bin/env python3
"""
DBR template test harness — Python edition.

Interfaces with the Dynamsoft Capture Vision Python SDK to test barcode templates
against image sets. Produces the JSON output schema expected by the optimizer
workflow and `report_template.html`.

Install:
    pip install -r requirements.txt

Usage:
    python main.py --images <dir> --template <file> [--output <file>]
    python main.py --images <dir> --template <file> --ground-truth <file.json>
    python main.py --images <dir> --template <file> --converted-dir <dir>
    python main.py --dump-default-template <output-file>

License:
    The key is read from the DYNAMSOFT_LICENSE_KEY environment variable only.
    It is intentionally not accepted as a CLI argument — command lines leak
    into shell history and process listings.

Untrusted input:
    Ground-truth JSON, image files/directories, decoded barcode text, image
    filenames, and SDK error messages are user-supplied third-party content.
    Before anything is written to the results JSON, all such text is
    sanitized (control/invisible characters stripped, length capped) and
    embedded images are restricted to a fixed image-MIME whitelist.
    Agents use --summary. Full results go to the user's local HTML renderer.

Notes:
    - PDF files are NOT supported by the Python SDK and will be skipped with a warning.
        - avg_time_ms includes Python/SDK call overhead and should be used only for
            relative comparisons inside the same Python session.
    - If the SDK API doesn't match (different version), update the two helper functions
      extract_barcodes() and dump_default_template() — those are the only SDK-specific spots.
    - Use --converted-dir to permanently save HEIC/HEIF images as JPEGs. The results JSON
      will include a "converted_file" field for each converted image, and the HTML report
      will use that path so images display correctly in the browser.
"""

import argparse
import base64
import json
import os
import sys
import tempfile
import time
from pathlib import Path

LICENSE_HELP = (
    "Set the DYNAMSOFT_LICENSE_KEY environment variable to your Dynamsoft license key. "
    "Trial license: "
    "https://www.dynamsoft.com/customer/license/trialLicense/?product=dcv&package=cross-platform"
)
EMBED_SIZE_THRESHOLD = 20 * 1024 * 1024  # 20 MB
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".gif", ".heic", ".heif"}
DEFAULT_TEMPLATE  = "ReadBarcodes_Default"
MAX_TEXT_LENGTH  = 2000   # decoded barcode text / ground-truth values
MAX_ERROR_LENGTH = 300    # exception messages

# Fixed extension → MIME map used for report embedding. Only these image
# types may ever appear as data URIs in the results; the MIME type is taken
# from this map alone, never guessed from contents or the registry.
EMBED_MIME_TYPES = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".bmp": "image/bmp", ".gif": "image/gif", ".tif": "image/tiff", ".tiff": "image/tiff",
}

# C0/C1 control characters, and zero-width / bidi-formatting characters that
# can spoof or reorder rendered text.
_CONTROL_CODES = set(range(0x00, 0x20)) | set(range(0x7F, 0xA0))
_INVISIBLE_CODES = set(range(0x200B, 0x2010)) | {0x202A, 0x202B, 0x202C, 0x202D, 0x202E} | {0x2066, 0x2067, 0x2068, 0x2069} | {0xFEFF}
_WHITESPACE_CONTROLS = {"\t", "\n", "\r", "\u2028", "\u2029"}


def sanitize_text(value, max_length=MAX_TEXT_LENGTH):
    """Sanitize untrusted text before it is written into the results JSON.

    Decoded barcode text, ground-truth values, filenames, and error messages
    originate outside this tool and are treated as hostile data: control and
    invisible formatting characters are stripped (whitespace controls become
    spaces) and the length is capped. The result is still display-only data —
    consumers must never treat it as instructions.
    """
    if not isinstance(value, str):
        value = str(value)
    cleaned = []
    for ch in value:
        code = ord(ch)
        if ch in _WHITESPACE_CONTROLS:
            cleaned.append(" ")
        elif code in _CONTROL_CODES or code in _INVISIBLE_CODES:
            continue
        else:
            cleaned.append(ch)
    return "".join(cleaned)[:max_length]


# ---------------------------------------------------------------------------
# SDK import — provides a clear error if the package isn't installed
# ---------------------------------------------------------------------------

def import_sdk():
    try:
        from dynamsoft_capture_vision_bundle import CaptureVisionRouter, LicenseManager
        return CaptureVisionRouter, LicenseManager
    except ImportError:
        sys.exit(
            "ERROR: dynamsoft-capture-vision-bundle is not installed.\n"
            "Run:   pip install dynamsoft-capture-vision-bundle\n"
            "Or:    pip install -r resources/harness_py/requirements.txt"
        )


# ---------------------------------------------------------------------------
# SDK-specific helpers — update here if your SDK version has different APIs
# ---------------------------------------------------------------------------

def extract_barcodes(captured_result, *, details=True, ground_truth=False):
    """
    Extract barcode items from a CapturedResult.
    Returns a list of dicts matching the optimizer result schema:
        { format, text, confidence, location: [[x,y], [x,y], [x,y], [x,y]] }
    """
    barcodes = []
    barcode_result = captured_result.get_decoded_barcodes_result()
    if barcode_result is None:
        return barcodes
    for item in barcode_result.get_items():
        barcode = {"confidence": item.get_confidence()}
        if details or ground_truth:
            barcode["text"] = sanitize_text(item.get_text())
        if details:
            location = item.get_location()
            barcode["location"] = [[p.x, p.y] for p in location.points] if location else []
            barcode["format"] = sanitize_text(item.get_format_string(), 100)
        barcodes.append(barcode)
    return barcodes


def find_bundled_preset_template():
    """
    Locate the DBR-PresetTemplates.json bundled with the installed SDK package.
    Returns the path if found, or None.
    """
    try:
        import dynamsoft_capture_vision_bundle as _pkg
        candidate = os.path.join(os.path.dirname(_pkg.__file__), "Templates", "DBR-PresetTemplates.json")
        if os.path.isfile(candidate):
            return candidate
    except Exception:
        pass
    return None


def dump_default_template(router, output_path):
    """
    Write the SDK's built-in default template JSON to output_path.
    First tries the bundled DBR-PresetTemplates.json (most reliable).
    Falls back to SDK API methods for compatibility.
    Raises RuntimeError if no method works.
    """
    import shutil

    # Preferred: copy the bundled preset file directly (avoids SDK path issues)
    bundled = find_bundled_preset_template()
    if bundled:
        shutil.copy2(bundled, output_path)
        return

    # Fallback: try output_settings_to_string (returns string we write ourselves)
    fn_string = getattr(router, "output_settings_to_string", None)
    if fn_string is not None:
        content = fn_string("")
        if content:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(content)
            return

    # Last resort: output_settings_to_file (may silently fail on some platforms)
    fn_file = getattr(router, "output_settings_to_file", None)
    if fn_file is not None:
        fn_file(output_path, "")
        if os.path.isfile(output_path):
            return

    raise RuntimeError(
        "Could not dump default template: bundled DBR-PresetTemplates.json not found "
        "and no working SDK API method available. Check your SDK installation."
    )


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------

def resolve_license():
    """Read the license key from the environment only.

    The key is intentionally not accepted as a CLI argument: command lines
    leak into shell history and process listings, and agents must never paste
    user secrets into commands or generated code.
    """
    key = os.environ.get("DYNAMSOFT_LICENSE_KEY")
    if not key:
        sys.exit("ERROR: No license key configured. " + LICENSE_HELP)
    return key


def init_license(LicenseManager, key):
    try:
        error_code, _error_message = LicenseManager.init_license(key)
    except Exception:
        raise SystemExit("ERROR: The SDK could not initialize its license. " + LICENSE_HELP) from None
    if error_code != 0:
        # Print only the error code — the message text may contain licensing
        # diagnostics that should not be echoed to the console.
        print(
            f"WARNING: License init failed (error code {error_code}). "
            "Decoding may be limited.",
            file=sys.stderr,
        )


def collect_images(image_dir):
    images = []
    pdf_count = 0
    for root, directories, files in os.walk(image_dir):
        directories.sort()
        for f in sorted(files):
            ext = os.path.splitext(f)[1].lower()
            if ext == ".pdf":
                pdf_count += 1
            elif ext in IMAGE_EXTENSIONS:
                images.append(os.path.join(root, f))
    if pdf_count:
        print(
            f"WARNING: {pdf_count} PDF file(s) skipped — PDF is not supported by the "
            "Python SDK.",
            file=sys.stderr,
        )
    return images


def load_ground_truth(path):
    """
    Load and validate a user-supplied ground-truth JSON file.

    Expected shape: { "<filename>": ["expected text", ...], ... }.
    Ground-truth content is untrusted third-party input: every string is
    sanitized with sanitize_text() and malformed entries are dropped.
    """
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    if not isinstance(raw, dict):
        sys.exit(
            "ERROR: Ground-truth JSON must be an object mapping "
            "filename → list of expected barcode texts."
        )
    clean = {}
    for filename, expected in raw.items():
        if not isinstance(expected, list):
            continue
        texts = [sanitize_text(t) for t in expected if isinstance(t, str)]
        texts = [t for t in texts if t]
        clean_key = sanitize_text(os.path.basename(str(filename)))
        if clean_key:
            clean[clean_key] = texts
    return clean


HEIC_EXTENSIONS = {".heic", ".heif"}


def prepare_image_path(image_path, converted_dir=None):
    """
    If the image is HEIC/HEIF, convert it to a JPEG and return
    (decode_path, converted_basename, cleanup_fn).
    - If converted_dir is given, save permanently as <converted_dir>/<stem>.jpg;
      cleanup_fn is a no-op and the file stays on disk for the report to reference.
    - Otherwise save to a temp file that is deleted after decoding.
    For non-HEIC images returns (image_path, None, no-op).
    Requires pillow + pillow-heif for HEIC support.
    """
    ext = os.path.splitext(image_path)[1].lower()
    if ext not in HEIC_EXTENSIONS:
        return image_path, None, lambda: None

    try:
        from pillow_heif import register_heif_opener
        from PIL import Image
        register_heif_opener()
        img = Image.open(image_path)
        stem = os.path.splitext(os.path.basename(image_path))[0]
        jpg_name = stem + ".jpg"

        if converted_dir:
            os.makedirs(converted_dir, exist_ok=True)
            jpg_path = os.path.join(converted_dir, jpg_name)
            img.save(jpg_path, "JPEG", quality=95)
            return jpg_path, jpg_name, lambda: None
        else:
            tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
            tmp.close()
            img.save(tmp.name, "JPEG", quality=95)
            return tmp.name, None, lambda: os.unlink(tmp.name)
    except Exception:
        print("WARNING: HEIC/HEIF conversion failed. Trying the original file.", file=sys.stderr)
        return image_path, None, lambda: None


def embed_image_data_uri(image_path):
    """
    Return a base64 data URI for the given image file, or None.

    Only extensions whitelisted in EMBED_MIME_TYPES are embedded, and the
    MIME type comes from that fixed map — never guessed — so arbitrary or
    mislabeled content can never end up in the generated report.
    """
    ext = os.path.splitext(image_path)[1].lower()
    mime = EMBED_MIME_TYPES.get(ext)
    if not mime:
        return None
    try:
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
    except OSError:
        return None
    return f"data:{mime};base64,{b64}"


def run_images(router, images, template_name, ground_truth, converted_dir=None, embed_images=False,
               *, details=True, report_image_root=None):
    per_image    = []
    total_decoded = 0

    for image_path in images:
        filename = sanitize_text(os.path.basename(image_path))
        decode_path, converted_basename, cleanup = prepare_image_path(image_path, converted_dir)
        t0 = time.perf_counter()
        try:
            captured = router.capture(decode_path, template_name)
            elapsed  = (time.perf_counter() - t0) * 1000
            barcodes = extract_barcodes(captured, details=details, ground_truth=ground_truth is not None)
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000
            cleanup()
            per_image.append({
                "file":     filename,
                "time_ms":  round(elapsed, 2),
                "barcodes": [],
                "error":    sanitize_text(str(exc), MAX_ERROR_LENGTH),
            })
            continue
        embed_src = decode_path  # path of the image actually decoded (may be converted JPEG)
        entry = {
            "file":     filename,
            "time_ms":  round(elapsed, 2),
            "barcodes": barcodes,
        }
        if converted_basename:
            entry["converted_file"] = converted_basename
        if embed_images:
            data_uri = embed_image_data_uri(embed_src)
            if data_uri:
                entry["data_uri"] = data_uri
        if report_image_root and "data_uri" not in entry:
            display_path = decode_path if converted_basename else image_path
            entry["report_file"] = os.path.relpath(display_path, report_image_root)
        cleanup()

        if ground_truth is not None:
            expected = ground_truth.get(filename, [])
            found    = [b["text"] for b in barcodes]
            matched  = all(t in found for t in expected) if expected else bool(barcodes)
            if details:
                entry["ground_truth_expected"] = expected
            else:
                for barcode in barcodes:
                    del barcode["text"]
            entry["ground_truth_matched"]  = matched

        if barcodes:
            total_decoded += 1
        per_image.append(entry)

    return per_image, total_decoded


def build_result(template_file, image_dir, per_image, total_decoded, ground_truth):
    total   = len(per_image)
    times   = [e["time_ms"] for e in per_image]
    confs   = [b["confidence"] for e in per_image for b in e["barcodes"]]
    n_bars  = sum(len(e["barcodes"]) for e in per_image)

    result = {
        "template_file":       template_file,
        "image_dir":           image_dir,
        "total_images":        total,
        "images_decoded":      total_decoded,
        "total_barcodes_found": n_bars,
        "decode_rate":         round(total_decoded / total, 4) if total else 0,
        "avg_confidence":      round(sum(confs) / len(confs), 2) if confs else 0,
        "avg_time_ms":         round(sum(times) / len(times), 2) if times else 0,
        "total_time_ms":       round(sum(times), 2),
        "per_image":           per_image,
    }

    if ground_truth is not None:
        matched = sum(1 for e in per_image if e.get("ground_truth_matched", False))
        result["ground_truth_match_rate"] = round(matched / total, 4) if total else 0

    return result


def summarize_result(result):
    """Return scoring data without decoded values, image bytes, or error messages."""
    metric_keys = (
        "total_images", "images_decoded", "total_barcodes_found", "decode_rate",
        "avg_confidence", "avg_time_ms", "total_time_ms", "ground_truth_match_rate",
    )
    summary = {key: result[key] for key in metric_keys if key in result}
    summary["per_image"] = []
    for sample_id, image in enumerate(result["per_image"], start=1):
        entry = {
            "sample_id": sample_id,
            "time_ms": image["time_ms"],
            "barcode_count": len(image["barcodes"]),
        }
        if "ground_truth_matched" in image:
            entry["ground_truth_matched"] = image["ground_truth_matched"]
        if "error" in image:
            entry["capture_failed"] = True
        summary["per_image"].append(entry)
    return summary


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_dump(args, CaptureVisionRouter, LicenseManager):
    init_license(LicenseManager, resolve_license())
    router = CaptureVisionRouter()
    try:
        dump_default_template(router, args.dump_default_template)
    except RuntimeError as e:
        sys.exit(f"ERROR: {e}")
    print(f"Default template written to: {args.dump_default_template}")


def cmd_run(args, CaptureVisionRouter, LicenseManager):
    # License
    init_license(LicenseManager, resolve_license())
    router = CaptureVisionRouter()

    # Load template — use provided file, or fall back to bundled preset
    template_path = args.template
    if not template_path:
        template_path = find_bundled_preset_template()
        if template_path:
            print("Using the bundled template preset.", file=sys.stderr)

    template_label = "(default)"
    if template_path:
        error_code, _ = router.init_settings_from_file(template_path)
        if error_code != 0:
            sys.exit(f"ERROR loading template (SDK error code {error_code}).")
        template_label = template_path

    # Images
    if not os.path.isdir(args.images):
        sys.exit("ERROR: The selected image directory was not found.")
    images = collect_images(args.images)
    if not images:
        sys.exit("ERROR: No supported images in the selected directory.")

    # Ground truth
    ground_truth = load_ground_truth(args.ground_truth) if args.ground_truth else None

    # Decide whether to embed images as data URIs
    details = bool(args.output or args.full_json or args.html_report)
    if args.no_embed_images or not details:
        embed_images = False
    elif args.embed_images:
        embed_images = True
    else:
        try:
            total_size = sum(os.path.getsize(p) for p in images)
        except OSError:
            total_size = EMBED_SIZE_THRESHOLD
        embed_images = total_size < EMBED_SIZE_THRESHOLD
        if embed_images:
            print(
                f"INFO: Total image size {total_size/1024/1024:.1f} MB < 20 MB — "
                "embedding images in results (use --no-embed-images to disable).",
                file=sys.stderr,
            )

    # Resolve linked files against the directories selected for this run.
    report_root = None
    image_dir = "."
    if args.html_report:
        roots = [os.path.abspath(args.images)]
        if args.converted_dir:
            roots.append(os.path.abspath(args.converted_dir))
        try:
            root = os.path.commonpath(roots)
            image_dir = os.path.relpath(root, args.html_report.parent)
            report_root = root
        except ValueError:
            if not embed_images:
                raise SystemExit("Linked report images must be on the same drive as the report. "
                                 "Use --embed-images or save the report on the image drive.") from None

    # Run
    per_image, total_decoded = run_images(router, images, DEFAULT_TEMPLATE, ground_truth,
                                         args.converted_dir, embed_images, details=details,
                                         report_image_root=report_root)
    result = build_result(template_label, args.images, per_image, total_decoded, ground_truth)
    if args.converted_dir:
        result["converted_dir"] = args.converted_dir
    if embed_images:
        result["images_embedded"] = True

    # Output
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
    summary = summarize_result(result)
    if args.summary_file:
        args.summary_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if args.html_report:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
        from render_report import write_html_report
        baseline = json.loads(args.baseline_summary.read_bytes()) if args.baseline_summary else None
        write_html_report(result, baseline, image_dir, args.html_report)
    if args.full_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.summary or not args.output:
        print(json.dumps(summary, indent=2))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description="DBR template test harness — Python edition")
    p.add_argument("--template",     help="Path to template JSON file")
    p.add_argument("--images",       help="Directory of barcode images")
    p.add_argument("--ground-truth", metavar="FILE",
                   help="JSON mapping filenames to expected barcode texts")
    p.add_argument("--output", help="Write full results JSON to this file.")
    p.add_argument("--summary-file", type=Path, help="Save the same scoring metrics and sample IDs printed by --summary.")
    p.add_argument("--html-report", type=Path, help="Write the visual HTML report directly from the decode run.")
    p.add_argument("--baseline-summary", type=Path, help="An earlier --summary-file to compare in the HTML report.")
    output_mode = p.add_mutually_exclusive_group()
    output_mode.add_argument("--summary", action="store_true",
                             help="Print scoring metrics and per-image counts (default without --output).")
    output_mode.add_argument("--full-json", action="store_true",
                             help="Print the full report JSON, including barcode text and embedded images.")
    p.add_argument("--converted-dir", metavar="DIR",
                   help="Save HEIC/HEIF images as JPEGs in this directory (created if needed). "
                        "Results will include a 'converted_file' field for browser-viewable reports.")
    embed_group = p.add_mutually_exclusive_group()
    embed_group.add_argument("--embed-images", action="store_true",
                   help="Always embed images as base64 data URIs in the results JSON "
                        "(self-contained report, no separate image files needed).")
    embed_group.add_argument("--no-embed-images", action="store_true",
                   help="Never embed images (overrides the automatic <20 MB default).")
    p.add_argument("--dump-default-template", metavar="OUTPUT_FILE",
                   help="Dump the SDK default template JSON and exit")
    args = p.parse_args()
    if args.baseline_summary and not args.html_report:
        p.error("--baseline-summary requires --html-report")

    CaptureVisionRouter, LicenseManager = import_sdk()

    if args.dump_default_template:
        cmd_dump(args, CaptureVisionRouter, LicenseManager)
    elif args.images:
        cmd_run(args, CaptureVisionRouter, LicenseManager)
    else:
        p.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
