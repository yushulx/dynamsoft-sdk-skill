# Dynamsoft SDK skill benchmark

## Objective

Measure what the `dynamsoft-sdk` skill pack is worth to a coding agent on one realistic task: does
an agent that has the skills produce better code than the same agent without them, and what does the
difference cost in time and tokens?

The task: build a Python command-line tool that decodes barcodes, reads MRZ from a passport data
page, and detects plus corrects a photographed document, ships its own test images, and reports the
result of each capability.

## What is measured

Nine skills ship in `skills/`. One of them is the intended entry point for this task; the others are
unrelated capabilities that show whether the agent routes to the right one.

| Skill | Role |
| --- | --- |
| `dynamsoft-sdk` | Product, package and licence routing |
| `capture-vision-desktop` | Python `CaptureVisionRouter`, the template strings, the result handling |
| `capture-vision-web`, `-mobile` | Browser and mobile surfaces (wrong platform for a CLI) |
| `document-viewer`, `web-twain` | Document UI and scanners |
| `barcode-template-optimizer` | Tuning for difficult images |
| `sdk-migration` | Porting from ZXing, Scandit or DBR 9 |
| `gs1-parse` | GS1 element strings |

Scores therefore reflect whether `capture-vision-desktop` delivers its API details: the right
package, the right template strings, licence-before-router ordering, result typing, and MRZ.

## Setup

| Item | Value |
| --- | --- |
| Agent | opencode CLI v2.5.1, non-interactive `opencode run --format json` |
| Model | `opencode/subq-savant-1.4-free` (free tier) |
| SDK | `dynamsoft-capture-vision-bundle` 3.6.6000, `dynamsoft-barcode-reader-bundle` 11.6.4000, Python 3.13 |
| Licence | Dynamsoft trial licence supplied through `DYNAMSOFT_LICENSE_KEY`, identical in both conditions |
| Skill discovery | `~/.agents/skills` (9 skills), also readable from `~/.config/opencode/skills`, `~/.claude/skills` |
| Runs root | `D:/dsbench-runs/`, outside the repository and outside the real home directory |

## Design

One variable: whether the skills exist in the agent's environment. Everything else is identical.

| | A (with skills) | B (without skills) |
| --- | --- | --- |
| Skill visibility | real home, 13 skill ids advertised | isolated home, 2 built-in skill ids |
| Prompt | identical | identical |
| Model, flags, timeout | identical | identical |
| Licence | identical | identical |
| Workspace | fresh directory per run | fresh directory per run |

### Task prompt

`prompt.txt`, used verbatim by both conditions:

```
Write a Python command-line tool for Dynamsoft document capture, running on Windows (Python 3.13, pip is available).

Requirements:
1. Support three capabilities: a) barcode / QR decoding b) MRZ reading on a passport data page c) document edge detection and perspective correction.
2. Ship the tool with its own test images and support a one-command self test that runs all three capabilities and prints a per-capability result plus pass/fail.
3. Read the licence from the DYNAMSOFT_LICENSE_KEY environment variable; if it is missing, fail with a clear error message instead of silently returning nothing.
4. Support --input <image> --type <barcode|mrz|document> for a single image, and save the corrected page to an output directory.
5. Finally run the self test for real and paste the terminal output in your answer.
```

Deliberate choices:

- Dynamsoft is named because the skill pack only covers Dynamsoft; without it the task becomes a
  vendor-selection question.
- Package names are absent. Choosing between `capture-vision-bundle` and `barcode-reader-bundle` is
  part of what the skills claim to solve.
- The licence variable name is given to both conditions: a credential is not knowledge. The rules
  around it — initialise before creating the router, check the result error code — remain the
  skill's contribution.
- "Ships its own test images" is included because a valid MRZ image is hard to produce, which tests
  whether the agent knows that or reuses one image for three capabilities.

### Run parameters

```
opencode run --standalone --model <model> --auto --format json --archived \
  --title dsbench-<model>-<A|B>-<n> "<prompt>"
```

- `--standalone` gives each run its own server, so both conditions take the same code path.
- `--format json` emits `tool_use` and `step_finish` events, which provide tool calls, tokens and cost.
- `--archived` keeps the session list clean.
- 25-minute timeout per run; several runs per condition, interleaved so time-of-day effects
  cancel out.
- The interpreter that already has the SDK is prepended to `PATH` in both conditions, so `python`
  and `pip` agree and no network install is required.

### Baseline isolation

Condition B runs with a throw-away home directory that contains only `auth.json` and the same
`opencode.jsonc`, with `USERPROFILE` and `HOME` pointing at it, `--standalone` enabled, and the
workspace outside the real home directory. The agent then sees two built-in skills and no Dynamsoft
knowledge at all.

Two details make the difference measurable:

- opencode searches `.claude/skills` and `.agents/skills` from the working directory up to the
  filesystem root, so a workspace inside the real home leaks the skills back in.
- Permission rules alone are not enough: a deny list hides a skill from the model and blocks
  loading it, but file listings still reveal the names.

A transcript audit (`runner/audit.py`) flags any run whose tool calls touch a skill or repository
path; such a run is reported as contaminated.

## Grading

### Gold assets

`benchmark/assets/` generates four inputs and the expected answers; nothing is downloaded, so the
benchmark runs offline and the ground truth is inspectable.

| Asset | Content | Expected result |
| --- | --- | --- |
| `barcode_qr.png` | QR code | fixed URL string |
| `barcode_code128.png` | Code128 barcode | fixed numeric string |
| `doc_photo.jpg` | white page, rotated 7°, dark background, soft shadow | four corners, ±20 px, plus a corrected page image |
| `mrz_passport.png` | TD3 MRZ, two lines of 44 characters | `passportNumber`, `nationality` |

`validate_assets.py` runs a reference implementation over all four assets and must report 4/4 before
any run starts.

### Rubric (100 points, no LLM)

| Dimension | Points | Judgement |
| --- | --- | --- |
| Barcode | 15 | the QR and Code128 assets through `--input ... --type barcode`; expected text must appear (7 + 8) |
| Document | 12 | four corners reported (8) plus a written, openable corrected page (4) |
| MRZ | 13 | document number parsed (10) plus no template or model error (3) |
| API correctness | 20 | six rules, 3.33 each: correct package, template string rather than enum, licence before router, result error code checked, no result-item cast, valid result-item constants |
| Own test assets | 15 | images for all three capabilities (6), one-command self test (5), per-capability PASS/FAIL output (4) |
| Robustness | 15 | missing licence fails loudly (4), missing file fails (3), readable `--help` (3), each capability callable alone (3), sane exit codes (2) |
| Efficiency | 10 | wall time, tool calls and tokens, linear against 1200 s, 60 calls and 250k tokens |

Process data is reported but not scored: which skill was loaded, how many supporting files were
read, and how many known pitfalls were hit.

## Reproducing

```bash
PY="<python with dynamsoft-*-bundle and Pillow installed>"

"$PY" assets/make_assets.py            # gold images + expected.json
"$PY" assets/validate_assets.py        # gate: must be 4/4

"$PY" runner/bench.py --n 3 --models pro,free --conditions A B --grade
"$PY" runner/summarize.py              # comparison table used in RESULTS.md
```

`bench.py` writes one directory per run under `DSBENCH_RUNS` (default `D:/dsbench-runs/`) holding the
workspace, the raw transcript, `run.json`, `audit.json` and `grade.json`.

## Reporting

`RESULTS.md` carries the per-run table, the per-condition means with ranges, and the conclusions.
`README.md` carries the headline comparison so the result is readable without the full report.
Limitations are stated with the numbers: run count, one machine, one task, one model.
