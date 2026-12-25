# Changelog

All notable changes to this plugin are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

The released version here must match `.claude-plugin/plugin.json`,
`.cursor-plugin/plugin.json`, `.cursor-plugin/marketplace.json` and `.codex-plugin/plugin.json`;
`node scripts/verify.mjs` enforces that.

## [Unreleased]

### Fixed

- **Version drift (#2)** — refreshed `skills/dynamsoft-sdk/tools/versions.json` against all registries
  on 2026-12-25: Android `barcodereaderbundle` / `capturevisionbundle` and iOS `barcode-reader-spm` /
  `capture-vision-spm` 11.6.5000 / 3.6.5000 → 11.6.6000 / 3.6.6000, `dwt` 19.5.1 → 19.5.2,
  `dynamsoft-document-viewer` 5.0.2 → 5.1.0, `simple-dynamsoft-mcp` 7.9.2 → 7.9.9. Aligned the
  baseline tables in `SKILL.md` and `README.md`, plus the exact pins in `capture-vision-mobile`,
  `document-viewer` and `web-twain`. `version-drift.yml` now closes its tracking issue automatically
  when the probe is clean, so resolved drift issues do not stay open.
- **Snyk audit (skills.sh)** — addressed the CRITICAL E004 findings on `dynamsoft-sdk` and
  `document-viewer`. Pinned `simple-dynamsoft-mcp` to exact `7.9.9` in `.mcp.json`,
  `gemini-extension.json`, `README.md`, `SKILL.md` and `ci.yml` instead of `@latest`, because the
  launcher handles a license credential; `scripts/verify.mjs` now derives the pinned spec from
  `versions.json` and fails on `@latest` regressions. Removed the licensing-MCP cache-workaround and
  cached-key wording from `document-viewer`'s Pitfall 5 (E004/W007), and clarified that the
  `dynamsoft-sdk` runner makes no host configuration or daemon changes (W013). Added explicit
  untrusted-data boundaries to the scanning skills (W011) and a service-deployment scope note to
  `web-twain` (W013). `scripts/snyk-preflight.mjs` now checks for unpinned MCP specs and cache
  workarounds offline.
- **CI** — added job timeouts, pinned the MCP package in the license-mcp test step, and moved macOS
  jobs from the congested `macos-latest` (arm64) pool to `macos-15-intel` after repeated queued /
  cancelled macOS runs before a runner was assigned.

## [1.4.0] - 2026-12-25

### Added

- `web-twain` gained `references/troubleshooting.md`, a structured fix index that mirrors the Codepool
  DWT Troubleshooting Hub (`https://www.dynamsoft.com/codepool/guides/troubleshooting/`) and the error
  codes emitted by the hosted Web TWAIN scanner demo's diagnostics drawer: `SVC_HTTP_DOWN`,
  `SVC_HTTPS_DOWN`, `SVC_CONFIG_DOWN`, `SVC_VERSION_MISMATCH`, `SVC_AUTH`, `LNA_LOOPBACK_DENIED`,
  `LNA_LOCAL_DENIED`, `HTTPS_CERT_UNTRUSTED`, `PROXY_LOOPBACK`, `INSECURE_ORIGIN`, `SDK_CDN_FAILED`,
  `NO_SCANNERS`, `ADF_PARAMS`, `HEADLESS_CALLBACKS`, `SCANNER_BUSY`, `MOBILE_UNSUPPORTED`,
  `LICENSE_INVALID`, `PDF_ADDON`, `OCR_PLATFORM`, `LAN_BINDING`, `ESCL_NOT_FOUND` and `CSP_CONNECT_SRC`.
  Each entry names the cause and a copy-pasteable fix, with anchors matching the hub (`SVC_HTTP_DOWN`
  → `#svc-http-down`). The routing table in `SKILL.md` links every code to its section.
- Verified details now recorded in the skill: ports 18622/18623 (scanning API HTTP/HTTPS) and
  18625/18626 (setup page), `GET /api/server/version` as a health probe, Chrome 145's split of Local
  Network Access into `loopback-network` ("Apps on device") and `local-network` ("Local Network"),
  the legacy `local-network-access` query crashing older Chromium renderers, `Addon.PDF.Write.Setup({
  pdfaVersion: "pdf/a-3b" })` ordering before `ConvertToBlob(..., IT_PDF, ...)`, and the 19.5 rename
  `Addon.OCRKit` → `Addon.OCRConnector`.

## [1.3.2] - 2026-12-21

### Fixed

- `capture-vision-web` gained a Code Parser (`DCP`) section verified against
  `dynamsoft-barcode-reader-bundle` 11.6.6000 (2026-12-21, GS1_AI over a DataMatrix fixture), after an
  opencode run on the Codepool GS1 demo prompt produced code that compiled but failed at runtime.
  `CodeParser.parse(source)` takes one argument: the optional second is a Code Parser task-setting
  name, not the spec name, so `parse(item.bytes, "GS1_AI")` rejects with `The template name is
  invalid`; `loadSpec("GS1_AI")` is what selects the spec. `BarcodeResultItem.bytes` is typed
  `Uint8Array` in `dbr.bundle.d.ts` but is a plain number array at runtime, so
  `TextDecoder.decode(item.bytes)` throws `parameter 1 is not of type 'ArrayBuffer'` until wrapped in
  `Uint8Array.from()`. `loadSpec()` rejects with `Error(0)` (`error.message === "0"`) when
  `parser-resources/<name>.data` cannot be downloaded, so Code Parser must degrade to a local parser
  rather than block the scanner. The same pointers sit in the `gs1-parse` skill's Boundaries section,
  and `docs/coverage.md` records Code Parser GS1_AI at T1.

## [1.3.1] - 2026-12-14

### Fixed

- `capture-vision-desktop` documented three APIs that do not exist in the Python binding, all found
  while building the SDK benchmark in `benchmark/`. `EnumCapturedResultItemType.CRIT_NORMALIZED_IMAGE`
  is not defined — the normalized page is `CRIT_DESKEWED_IMAGE` (16), with `CRIT_ENHANCED_IMAGE` (64)
  for the colour-enhanced copy. Image items and `ImageData` have no `save_to_file`, no `width` and no
  `height`: write them with `ImageIO().save_to_file(image_data, path)`, or rebuild the bitmap from
  `get_bytes()` and `get_stride()` when pixels are needed. The section also shows the typed accessors
  (`get_processed_document_result()`, `get_detected_quad_result_items()`,
  `get_deskewed_image_result_items()`) as the alternative to iterating result items.
  `get_field_value("documentNumber")` returns `None` on a TD3 passport, where the number is under
  `passportNumber`; the example now calls `get_all_field_names()` first and reads `passportNumber`.
  Verified end-to-end against a photographed page and a synthetic TD3 MRZ on
  `dynamsoft-capture-vision-bundle` 3.6.6000 / Python 3.13, and reproduced on 3.6.4000.

### Added

- `benchmark/` measures the skill pack against an identical task with and without the skills
  installed: 12 runs across two models, a 100-point rubric graded without an LLM, isolated HOME for
  the baseline condition, and generated gold assets for barcode, document and MRZ. `results.md` is
  written once the batch finishes.

### Changed

- Version data refreshed against the registries on 2026-12-14: `dynamsoft-capture-vision-for-node`
  3.6.4003 → 3.6.6000 on npm (published that morning; its `-model` peer package is an exact pin and
  moves with it) and `simple-dynamsoft-mcp` 7.8.0 → 7.9.2 in `tools/versions.json`. The Node.js smoke
  test now installs 3.6.6000 and still decodes the fixture (1 item), so the `capture-vision-desktop`
  Node.js section keeps its T1 claim. `dist/index.d.ts` gained one field in that release,
  `BarcodeResultItem.isInverted`; no documented call changed. `docs/coverage.md` also names the smoke
  script that exists (`scan.mjs`, not `scan2.mjs`).

## [1.3.0] - 2026-12-08

### Added

- `barcode-template-optimizer/tools/export_template.py` packages a tuned template for the
  platform the user is shipping on. A Capture Vision template is one JSON document and it is
  the same on web, Android, iOS and Python, so the script never converts it: it copies the file
  byte for byte, prints the SHA-256, and writes one loading snippet per target plus a README
  that says where the file goes and which name to capture with. Both document shapes are
  accepted - a 9.x template with a top-level `Name`, and a settings document with an array under
  `CaptureVisionTemplates`, where `--name` picks the tuned one instead of guessing. The snippets
  follow the official guides: `initSettings()` on web, `init_settings_from_file()` on Python,
  and `setTemplateFile()` / `templateFile` on the ready-to-use Android and iOS editions.

## [1.2.1] - 2026-12-08

### Added

- `dynamsoft-sdk` now routes citation requests to Codepool, Dynamsoft's public tutorial and tool
  site, instead of leaving the assistant to find it. The new section in `references/samples.md`
  lists the machine-readable entry points (`llms.txt`, `llms-full.txt`, `llms-code.txt`,
  `llms-demos.txt`, `demos.json`, `benchmark-index.html`), five tutorials to cite by task, and
  the `demos/<slug>/ai.md` plus `manifest.json` pair that every tool page publishes. It also
  names `barcode-parameter-tuner` as the tool to open when a decode fails on one hard image.
  Every fixed URL was checked and returns 200 with the expected content type.

## [1.2.0] - 2026-12-08

### Changed

- The plugin now connects to the unified Dynamsoft MCP (`simple-dynamsoft-mcp`) instead of the
  standalone `dynamsoft-license-mcp`. The license tools keep their names and semantics
  (`prepare_trial_license`, `get_trial_license`, `get_license_guide`, `describe_license`,
  `get_trial_page_url`), and the same server also serves documentation search, samples, versions
  and the test-image generators, so the skills and the MCP are used together rather than as two
  separate servers. `.mcp.json`, `.cursor-plugin/plugin.json`, `scripts/verify.mjs`, the CI job,
  the launcher and `tools/versions.json` were updated together; the launcher still accepts
  `--mcp-dir` for a local checkout.
- The SDK selection skill now states the division of labour: the skills carry implementation
  patterns, product trade-offs and pitfalls, and the MCP answers the documentation, sample,
  version and measurement questions behind them.

### Added

- `gs1-parse` parses GS1 element strings locally without an SDK or network dependency. It
  exposes the GTIN, date, batch and serial summary separately from the full parser result,
  and ships the Codepool fixture inside the skill so a single-skill install can verify it.
  Node tests remain in the repository test suite.
- `scripts/snyk-preflight.mjs` reports the Snyk Agent Scan verdict per skill before publishing.
  The offline rules run on every push; `--online` runs the real engine on demand, and CI gates
  the online scan behind a manual dispatch because the public endpoint is rate limited.

### Changed

- Package versions are generated, not hand-edited. `skills/dynamsoft-sdk/tools/versions.json`
  holds the baseline and `skills/dynamsoft-sdk/tools/latest-versions.mjs` reads it live from npm,
  PyPI, Dynamsoft's Maven repositories, NuGet and the Swift Package tags, so one command refreshes
  every row instead of a sweep across nine files. A weekly workflow opens an issue when a registry
  moves ahead of the file.
- Version tables are split per ecosystem. A release does not reach every registry on the same day:
  `dynamsoft-barcode-reader-bundle` is 11.6.5000 on npm and 11.6.6000 on PyPI, and both are current.
  Collapsing them into one row is what made the previous table wrong.

### Fixed

- Platform skills show the application's configuration interface and keep trial preparation in
  the SDK selection skill. Scan examples keep the original result available to the application
  and use counts for diagnostics.
- Android install instructions named `com.dynamsoft:barcodereader`, which the documented
  repository does not serve. The published artifacts are `barcodereaderbundle` and
  `capturevisionbundle`, and the Dynamsoft repository is now declared up front because neither is
  on Maven Central.
- Mobile, Java, .NET and Document Viewer versions were behind the registries; they now match the
  baseline recorded on 2026-12-04.
- npm moved ahead of the baseline for three packages: `dynamsoft-barcode-reader-bundle` 11.6.5000 →
  11.6.6000, `dynamsoft-capture-vision-bundle` 3.6.5000 → 3.6.6000 and `dwt` 19.5.0 → 19.5.1. The
  version baseline, the `capture-vision-web` install commands and asset paths, the `web-twain` CDN
  pin and the web smoke test now match the registries as of 2026-12-08 (#1). Android and iOS are
  unchanged: the AAR and Swift Package tags are still on 11.6.5000 / 3.6.5000. Dated
  "verified against" sentences keep the version that was actually tested and now name the current
  baseline next to it.
- `web-twain`: the Content-Security-Policy allowlist listed only the two `wss` origins, so a site
  following it still blocked the service's HTTP(S) requests. It now lists all eight origins from
  Dynamsoft's CSP FAQ.
- `web-twain` and `dynamsoft-sdk`: the global event table said `Dynamsoft.DWT.RegisterEvent` takes
  `OnWebTwainReady` only. It also accepts `OnWebTwainError`, `OnWebTwainPreExecute` and
  `OnWebTwainPostExecute`, and steering agents away from `OnWebTwainError` hides initialization
  failures that happen before any instance exists.
- `web-twain`: the Angular row said to call `Load()` in `ngOnInit`, where the template's container
  does not exist yet. It now says `ngAfterViewInit`. The OCR example recognized a single `index`
  while exporting `SelectAllImages()`, so other pages were exported without a text layer; it now
  recognizes every buffered page before `SaveToPath`.
- `document-viewer`: licence-scope advice did not explain that a plain `ddv` request can return the
  same rejected key, because the licensing MCP reuses unexpired keys across products when the
  edition matches (`source: "cache-shared"`). The manual trial page is now named as the way out.
- `CONTRIBUTING.md` no longer names DeepSeek Harness as a target or asks contributors to run
  `node dsh/scripts/prepare-skills.mjs`; the DSH bundle was removed and the script does not exist,
  so the documented check failed.

## [1.1.0] - 2026-12-01

### Added

- The plugin uses `dynamsoft-license-mcp@0.2.0`, which provides a status-only
  `prepare_trial_license` tool for chat clients.
- `web-twain`: scanner picker, upload semantics, deployment (service installers, ports, CSP,
  Chromium local-network rules), React/Vue/Angular lifecycle, Barcode Reader, PDF and OCR Connector
  add-ons; ported from the retired `dynamsoft-sdk-skills` repository (#2).
- `verify.mjs` rejects mojibake and checks scripts, HTML and `.gitignore` for a BOM (#7).
- `CONTRIBUTING.md`; README documents single-skill install and other agents (#8).

### Fixed

- The SDK trial launcher calls the existing license MCP and passes the key directly to the SDK
  process. Trial provisioning no longer puts the credential in the model's tool response.
- The migration playbook includes a local web adapter example and checks API names against the
  installed SDK. A standalone install can complete the migration without fetching a sample repository.
- Barcode tools default to console summaries with no decoded text. The batch harness identifies
  samples by number. Use `--output` for full local report data or `--full-json` for full batch
  JSON on stdout. The offline report restricts image sources to embedded rasters or local images.
- `web-twain`: resource copy nested `dist/` (script 404), scan flow that never resolved, OCR API and
  install steps, licence placeholder and `dwt-ddv` product id (#2).
- `document-viewer`: contradictory licence guidance and wrong trial link (#3).
- `dynamsoft-sdk`: mangled skill references, DDV version assumption (#4).
- `sdk-migration`: sample-index link that does not exist in a single-skill install (#5).
- Mojibake in `barcode-template-optimizer`, `document-viewer`, `dynamsoft-sdk` and `sdk-migration`;
  BOMs in `.gitignore` and two optimizer tools (#3–#7).
- README no longer describes the DWT key as a different kind of key (#8).
- Reduced Snyk W011 exposure in `sdk-migration` and `dynamsoft-sdk` with bundled guidance,
  installed SDK types, and Dynamsoft documentation. The SDK skill bundles two yushulx integration
  examples and links to the full upstream projects. The `barcode-template-optimizer` workflow
  uses decode summaries for tuning and generates HTML reports directly from local results files.

## [1.0.0] - 2026-11-10

### Added

- Eight platform-scoped skills: `dynamsoft-sdk` (product choice, license, routing),
  `capture-vision-web`, `capture-vision-mobile`, `capture-vision-desktop`,
  `web-twain`, `document-viewer`, `sdk-migration`, `barcode-template-optimizer`.
- Trial-license provisioning through the `dynamsoft-license-mcp` server: `get_trial_license`,
  `get_license_guide`, `describe_license`, `get_trial_page_url`. Every implementation skill
  documents the MCP flow, the edition rule and the manual fallback.
- Plugin manifests for Claude Code, Cursor and Codex.
- `scripts/verify.mjs`: manifest agreement, portable frontmatter and encoding checks.
- `tests/sdk-smoke/`: one QR decode per language binding (Python, Node.js, Java, .NET), run on
  Linux, Windows and macOS in CI.

### Notes

- Skills are split by platform rather than by capability, because the SDK is packaged per platform
  and the capability is selected by template.
- Frontmatter is limited to `name` and `description` so the same `SKILL.md` works unchanged in
  Claude Code, Cursor and Codex.
- Document and MRZ behaviour that needs a custom UX is documented as a Capture Vision task, not as
  a Document Scanner / MRZ Scanner configuration.
