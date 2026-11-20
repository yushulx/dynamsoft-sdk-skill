"""Render a local decode report from harness JSON."""

import argparse
import json
from pathlib import Path


TEMPLATE_PATH = Path(__file__).resolve().parents[1] / "resources" / "report" / "report_template.html"
REPORT_PLACEHOLDER = "__REPORT_DATA__"


def render_report(results_path, baseline_path, image_dir, output_path):
    results = json.loads(results_path.read_text(encoding="utf-8"))
    baseline = json.loads(baseline_path.read_text(encoding="utf-8")) if baseline_path else None
    # The payload lives in a script data block. Escape HTML start delimiters before insertion.
    payload = json.dumps([results, baseline, image_dir], ensure_ascii=True).replace("<", "\\u003c")
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    placeholder_line = f"\n{REPORT_PLACEHOLDER}\n"
    html = template.replace(placeholder_line, f"\n{payload}\n", 1)
    output_path.write_text(html, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="Harness results JSON file")
    parser.add_argument("--baseline", type=Path, help="Optional comparison results JSON file")
    parser.add_argument("--image-dir", default=".", help="Image directory relative to the HTML file")
    parser.add_argument("--output", type=Path, default=Path("optimization_report.html"))
    args = parser.parse_args()
    try:
        render_report(args.results, args.baseline, args.image_dir, args.output)
    except json.JSONDecodeError as exc:
        parser.exit(1, f"Invalid report JSON at line {exc.lineno}, column {exc.colno}.\n")


if __name__ == "__main__":
    main()
