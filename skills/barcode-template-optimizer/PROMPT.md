# Template Optimizer Prompt

Use this prompt when you have the standalone `template-optimizer/` folder and do not want to rely on `.github/skills` or `.github/prompts`.

## Copyable Prompt

Read `template-optimizer/SKILL.md` and `template-optimizer/KNOWLEDGE.md` first. Follow the Python-only template-optimizer workflow and use the bundled helper scripts under `tools/` for single-image triage before broad benchmarking.

Task: tune this barcode image.

- Image path: `<image-path>`
- Current template path: `<template-path-or-none>`
- Format hint: `<format-or-none>`
- Reference template path: `<template-path-or-none>`
- Preprocessing allowed: `<yes-or-no>`

Constraints:

- Use the user's observations and the local decoder's summary before editing JSON. Pass paths to the tools. Keep images, ground-truth values, full results and rendered reports outside the agent context. If the user requests an HTML report after tuning, run the winning template with `--html-report` and share the path.
- If no template is provided, generate a minimal focused template first from the skill knowledge.
- Change one parameter family at a time.
- Use the cheapest trustworthy evidence first.
- For tiny single-code DataMatrix crops, compare the standard path against `DPMCRM_GENERAL` before resorting to ROI rescue or center-only crops.
- If raw plus basic variants all fail, say template-only tuning is likely exhausted.

Use these bundled commands when needed:

- `python tools/validate_dbr_template.py <image> --summary --template-file <template>`
- `python tools/probe_dbr_templates.py <image> --summary`
- `python tools/probe_dbr_templates.py <image> --summary --variant-set basic`
- `python tools/compare_dbr_template_profiles.py <current-template> <reference-template>`

Expected output:

- Diagnosis supported by the variant results or the user's observations
- Initial focused template when none was provided
- Example-template relevance
- Exact JSON change
- Validation command
- Next fallback step if it still fails

## Other Prompt Variants

Dataset optimization:

`Read template-optimizer/SKILL.md and template-optimizer/KNOWLEDGE.md. Use the template-optimizer workflow to optimize all images in <image-dir> with ground truth <ground-truth-json-or-none>. Save the best template and generate an HTML report.`

Education:

`Read template-optimizer/SKILL.md and template-optimizer/KNOWLEDGE.md. Explain which DBR parameter families matter most for <problem-type> and include practical tuning advice.`

Report generation:

`Read template-optimizer/SKILL.md. Generate an HTML report from <results-json>, baseline <baseline-json-or-none>, and image directory <image-dir>.`
