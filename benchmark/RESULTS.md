# Results

Per-run data behind the table in [README.md](README.md). Model: `opencode/subq-savant-1.4-free`
(free tier). Grading is scripted; the rubric is in [PLAN.md](PLAN.md).

## Per run

| Run | Skills | Total | Barcode | Document | MRZ | API | Assets | Robust | Efficiency | Wall | Tool calls | Tokens | Steps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sav-A-01 | yes | 98.2 | 15 | 12 | 13 | 20 | 15 | 15 | 8.2 | 296 s | 29 | 85.1k | 26 |
| sav-B-01 | no | 97.0 | 15 | 12 | 13 | 20 | 15 | 15 | 7.0 | 580 s | 54 | 109.6k | 36 |

## How each run behaves

- **With skills.** Loaded `capture-vision-desktop`, built a package entry point (`python -m
  dscapture`), passed all three capabilities on the gold assets, generated its own test images and
  reported per-capability PASS lines from `--selftest`. 29 tool calls, 26 steps.
- **Without skills.** Built `python -m doc_capture_tool`, also passing all three capabilities on the
  gold assets with its own images and a working self test. It needed 54 tool calls and 36 steps, and
  spent the extra turns establishing the package name, the template strings and how to persist a
  normalised page.
- **API correctness.** Both runs satisfied all six rules: correct package, template string rather
  than enum, licence initialised before the router, result error code checked, no result-item cast,
  valid result-item typing.

## What separated the arms

Only cost:

| | With skills | Without skills |
| --- | --- | --- |
| Wall time | 296 s | 580 s |
| Tool calls | 29 | 54 |
| Tokens | 85.1k | 109.6k |
| Steps | 26 | 36 |

The 1.2-point score difference is entirely the efficiency dimension; the six correctness
dimensions are identical.

## Reading the data

- Run directories under `DSBENCH_RUNS` hold the workspace, the raw `transcript.jsonl`, `run.json`,
  `audit.json` and `grade.json`, so every number above can be re-derived with
  `runner/summarize.py --models sav`.
- A run counts only if `opencode` exited 0 and the artefact was produced. Runs that were interrupted
  or that hit a provider quota are excluded and are not listed here.
- Scores are comparable only within one model block and one batch, since an agent under test can
  change the installed SDK while it runs; `run.json` records `sdk_versions` for that reason.
