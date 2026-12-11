# Dynamsoft SDK skill benchmark

Does the `dynamsoft-sdk` skill pack make a coding agent better at building a Dynamsoft tool, and
what does the difference cost?

Both arms get the same prompt: build a Python CLI that decodes barcodes, reads MRZ from a passport
data page, and detects plus corrects a photographed document, with its own test images and a
one-command self test. One arm runs with the skills installed, the other in a clean environment.
Grading is scripted against generated gold assets — no LLM in the loop.

Method and rubric: [PLAN.md](PLAN.md). Per-run detail: [RESULTS.md](RESULTS.md).

## Results

Model: `opencode/subq-savant-1.4-free` (free tier). Three capabilities, no internet access in either
arm.

| | With skills | Without skills | Δ |
| --- | --- | --- | --- |
| Score (100) | **98.2** | **97.0** | +1.2 |
| Barcode / document / MRZ (out of 40) | 40 / 40 | 40 / 40 | 0 |
| Capabilities actually working | 3 of 3 | 3 of 3 | 0 |
| Wall time | **296 s** | **580 s** | −49% |
| Tool calls | **29** | **54** | −46% |
| Tokens | **85.1k** | **109.6k** | −22% |
| Steps | **26** | **36** | −28% |
| Skills loaded | `capture-vision-desktop` | none | — |

Per-dimension:

| Dimension | With skills | Without skills |
| --- | --- | --- |
| Barcode (15) | 15 | 15 |
| Document (12) | 12 | 12 |
| MRZ (13) | 13 | 13 |
| API correctness (20) | 20 | 20 |
| Own test assets (15) | 15 | 15 |
| Robustness (15) | 15 | 15 |
| Efficiency (10) | 8.2 | 7.0 |

### What the numbers say

- **The skill does not change correctness on this task, it changes cost.** Both arms decoded the QR
  and Code128 assets, reported the four document corners to the pixel, saved a corrected page,
  parsed `passportNumber = L898902C3`, shipped per-capability test images, and failed loudly on a
  missing licence. The whole 1.2-point gap is the efficiency dimension.
- **Half the work.** 296 s against 580 s, 29 tool calls against 54, 85.1k tokens against 109.6k.
  The baseline spends its extra turns rediscovering the API surface — package name, template
  strings, how to write an `ImageData` out — that the skill states outright.
- **Routing is clean.** The run with the pack loaded `capture-vision-desktop` and nothing else; no
  run reached for the web, mobile, viewer, scanner, GS1 or migration skills.
- **No contamination, no timeouts.** Every run finished cleanly and no run touched the repository or,
  in the baseline, an installed skill.

### Limits

One run per arm, one machine, one task, one free model. The score difference is noise at this sample
size; the cost difference (roughly 2× wall time and tool calls) is the usable signal. A second pair
of runs and a second model are the obvious next steps.

## Reproducing

```bash
PY="<python with dynamsoft-*-bundle and Pillow installed>"

"$PY" assets/make_assets.py            # gold images + expected.json
"$PY" assets/validate_assets.py        # gate: must report 4/4

"$PY" runner/bench.py --n 2 --models sav --conditions A B --grade
"$PY" runner/summarize.py --models sav  # the table above
```

Each run lands in `DSBENCH_RUNS` (default `D:/dsbench-runs/`) with its workspace, raw transcript,
`run.json`, `audit.json` and `grade.json`.

## Layout

| Path | Purpose |
| --- | --- |
| `prompt.txt` | the task both conditions receive, verbatim |
| `PLAN.md` | objective, design, rubric |
| `RESULTS.md` | per-run data |
| `assets/` | gold image generator, expected answers, validation gate |
| `config/` | per-workspace opencode config: identical web denial, plus path protection for the baseline |
| `runner/bench.py` | runs one condition/run: fresh workspace, isolated home for the baseline, `opencode run` |
| `runner/audit.py` | transcript audit: skills loaded, tool calls, tokens, contamination |
| `runner/grade.py` | the 100-point rubric, no LLM |
| `runner/summarize.py` | per-condition table used above |

## Requirements

- opencode CLI v2.5.1 with a stored model credential.
- A Python 3.13 interpreter with `dynamsoft-capture-vision-bundle`, `dynamsoft-barcode-reader-bundle`,
  `Pillow`, `qrcode` and `python-barcode`.
- A Dynamsoft licence in `DYNAMSOFT_LICENSE_KEY`, or a cached trial key under
  `~/.dynamsoft-license-mcp/licenses.json`.
- A model that stays available for the whole batch. Free tiers can return `Free usage limit reached`
  mid-run; a run that dies this way is discarded and not scored.
