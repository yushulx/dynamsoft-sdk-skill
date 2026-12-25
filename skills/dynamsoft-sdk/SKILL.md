---
name: dynamsoft-sdk
description: Choose a Dynamsoft SDK, package, and platform for barcode, document, MRZ, VIN, AAMVA or BCBP work. Covers trial licensing through the Dynamsoft MCP server, application configuration, current package versions and the matching implementation skill. For GS1 element string or application identifier parsing, use the gs1-parse skill.
---

# Dynamsoft SDK

Use this skill to choose the product and platform, identify the license edition the application
needs, and find its implementation examples.

## 1. Pick the capability

Capture Vision is **one SDK per platform** whose modules cover four capabilities: barcode, document,
MRZ and zoned text. The capability is selected by the template string, not by a different package, so
"which product" and "which platform" are two separate questions.

| The user needs | Capability | Module |
| --- | --- | --- |
| Barcodes, QR, DataMatrix, PDF417, MaxiCode | Barcode | Barcode Reader |
| Document edge detection, crop, deskew, cleanup | Document | Document Normalizer |
| MRZ from passports, ID cards, visas | MRZ | MRZ model on Label Recognizer |
| Zoned text: price tags, VIN plates, label fields | Text | Label Recognizer |
| Typed fields from a raw string (VIN, GS1 AI, AAMVA) | Parsing | Code Parser |

Then pick the packaged product, which changes *what you install*, not how you call it:

| Situation | Product |
| --- | --- |
| Only barcodes, smallest dependency | **DBR** — `dynamsoft-barcode-reader-bundle` |
| Barcodes plus any other capability | **DCV** — `dynamsoft-capture-vision-bundle` |
| A preset document scan screen, web only, no custom UX | **MDS** — `dynamsoft-document-scanner` |
| A preset MRZ scan screen, no custom UX | **MRZ Scanner** — web and mobile SDKs |
| A ready-made multi-barcode scanning app, no code | **BBS** — Android/iOS app, not an SDK |
| Physical scanner in a browser | **DWT** |
| Document viewer in a browser | **DDV** |

Two capability facts that are commonly answered wrong:

- **A custom document or MRZ experience is a Capture Vision job.** The Document Scanner (MDS) and
  MRZ Scanner SDKs are packaged flows; the moment the UX or workflow has to be different, build it
  on the Capture Vision templates (`DetectAndNormalizeDocument_Default`, `ReadPassportAndId`).
- **There is no standalone full-page OCR SDK.** The OCR add-on belongs to Dynamic Web TWAIN and is
  used alongside it, typically on a desktop or workstation. Short text in known regions (labels,
  cards, printed VIN plates) is read by the Dynamsoft Label Recognizer, a DCV component.
- **AAMVA driver licenses are read by DBR**, which decodes the PDF417 and parses the fields.
  Passports and ID cards with an MRZ zone are MRZ Scanner / DCV.

## 2. Pick the package: DBR or DCV

| | DBR | DCV |
| --- | --- | --- |
| Package | `dynamsoft-barcode-reader-bundle` (JS), `dynamsoft-barcode-reader-bundle` (pip) | `dynamsoft-capture-vision-bundle` |
| Contains | Barcode engine only | Barcode + document normalization + label/MRZ recognition |
| Size | Smaller | Larger |
| Entry point | `CaptureVisionRouter` | `CaptureVisionRouter` |

DBR is a **submodule of DCV**, not a legacy product: the barcode engine is identical, and the same
`CaptureVisionRouter` code works with either package after changing the import. Pick DBR when the
task is barcode-only; pick DCV the moment a second capability is needed.

## 3. Run with a Dynamsoft license

Identify the product and where the SDK runs. A browser app needs a web license, even if its
backend runs on a desktop or server. An existing license must cover the required capabilities
and platform. An app with a configured license can start directly.

When the user asks to obtain a trial, use `prepare_trial_license` from the connected Dynamsoft MCP
(`simple-dynamsoft-mcp`, pinned to `7.9.9`). Supply the `product` and `package` identifiers. The
tool returns only status, product and edition; never ask a chat client to print, copy or paste a
license key from its tool results. On `login_required`, the user signs in through Dynamsoft's
portal in their browser before retrying. If the tool is unavailable, give the user the official
trial portal or the local runner instructions.

The same MCP server answers what these skills deliberately do not carry: `search` and
`read_document` for full-text documentation, `list_samples` and `get_sample_files` for the
official sample projects, `resolve_version` for the current version of a product/edition/platform,
and the test-image generators for measuring read rate. Use the skill for patterns and trade-offs,
and the MCP for the facts behind them.

### Local runner for developers

Developers can start their application with that trial using the bundled
[runner](tools/with-trial-license.mjs). The runner reads the trial from the MCP server over local
stdio and forwards it, in memory, only to the child process named after `--`. Its effect is
confined to that process's environment: no host configuration, daemon or shell profile is changed.
It prints status when run without an application. Use the command from the application project and
specify an entry point you control. Pin the exact MCP version from `tools/versions.json` rather
than `@latest` so the credential-handling dependency is reproducible and tested.

```sh
# From the project, with the launcher path set to the installed skill's tools directory.
npm exec --yes --package=simple-dynamsoft-mcp@7.9.9 -- node "<skill-dir>/tools/with-trial-license.mjs" --product dbr --edition desktop -- python scan.py
```

For a local MCP checkout with dependencies installed, use
`node "<skill-dir>/tools/with-trial-license.mjs" --mcp-dir "<mcp-checkout>" --product dbr --edition desktop -- python scan.py`.
Choose `dcv`, `dbr`, `mrz`, `mds`, `dwt`, `ddv` or `dwt-ddv` as appropriate and use the
target edition (`web`, `mobile`, `desktop` or `cross-platform`). Pass only the project's
trusted SDK application or build entry point after `--`. For Vite, for example, use
`--env VITE_DYNAMSOFT_LICENSE_KEY -- node node_modules/vite/bin/vite.js build`. The
[trial portal](https://www.dynamsoft.com/customer/license/trialLicense/) also supports manual provisioning.

Generate initialization code using a named configuration input. The code can be written and
reviewed with that input unset. If a setting is missing, report its name.

| Target | Example input read by the application |
| --- | --- |
| Node.js, Python, .NET, Java, C++ | Process environment variable `DYNAMSOFT_LICENSE_KEY` |
| Browser | Browser-visible configuration such as `import.meta.env.VITE_DYNAMSOFT_LICENSE_KEY` in Vite |
| Android | A `BuildConfig` field populated by the user's local build configuration |
| iOS, Flutter, React Native | A named setting from the application's build configuration |

Pass that input to the SDK during startup. Capture Vision and Barcode Reader use the
platform's LicenseManager API. Dynamic Web TWAIN uses `Dynamsoft.DWT.ProductKey` before
loading the SDK. [Capture Vision initialization by language](https://www.dynamsoft.com/capture-vision/docs/core/license-activation/)
and [Dynamic Web TWAIN licensing](https://www.dynamsoft.com/web-twain/docs/general-usage/license.html).

## 4. Open the implementation skill

Skills are split by **platform**, not by capability, because that is how the SDK is packaged and
installed: one router class, one asset tree, several templates. MRZ and document capture therefore
live inside the platform skill, not in separate ones.

| Target | Skill | Covers |
| --- | --- | --- |
| Browser: JS/TS, React, Vue, Angular, Next | `capture-vision-web` | barcode, document, MRZ, label, PDF |
| Android, iOS, Flutter, React Native, MAUI | `capture-vision-mobile` | barcode, document, MRZ, label, camera |
| Python, .NET, Java, C++, Node.js, Electron | `capture-vision-desktop` | barcode, document, MRZ, label, batch/PDF |
| Physical scanner acquisition, including the REST service | `web-twain` | TWAIN/SANE/WIA/ICA/eSCL, service, REST |
| In-browser document viewer and annotation | `document-viewer` | DDV viewer/editViewer, export |
| Replacing ZXing / ML Kit / Scandit, or a version upgrade | `sdk-migration` | API mapping, RTU → core, v9 → v11 |
| Improving decode rate on hard images | `barcode-template-optimizer` | template tuning, reports |

If a request crosses platforms (for example "scan on the phone and review on the web"), read two
skills and state which file each part belongs to.

Read only the one you need, plus its `references/` when the answer depends on platform detail.
Use the [bundled yushulx integration examples](references/yushulx-patterns.md) for Web camera
mode switching or Python MRZ recognition with document deskewing. For other implementations,
start with the platform skill and the installed SDK types. The [sample index](references/samples.md)
provides source links to cite alongside the implementation and official guides for API questions.

## 5. GS1 and other typed payloads

For a GS1 element string, GS1 application identifiers, GTIN/SSCC check digits or a
Codepool GS1 fixture, use the `gs1-parse` skill. It runs a deterministic local parser
before code is generated. This skill remains the router for product and platform choice;
the parser is a separate installable skill so its description can match GS1 prompts
directly.

## 6. Version baseline

Checked 2026-12-25. Treat anything older in an existing project as a possible upgrade case, and
prefer these when generating new code.

| Package | Ecosystem | Version |
| --- | --- | --- |
| `dynamsoft-barcode-reader-bundle` | npm | 11.6.6000 |
| `dynamsoft-barcode-reader-bundle` | PyPI | 11.6.6000 |
| `dynamsoft-capture-vision-bundle` | npm | 3.6.6000 |
| `dynamsoft-capture-vision-bundle` | PyPI | 3.6.6000 |
| `com.dynamsoft:dbr` | Java | 11.6.6000 |
| `com.dynamsoft:barcodereaderbundle` | Android | 11.6.6000 |
| `com.dynamsoft:capturevisionbundle` | Android | 3.6.6000 |
| `Dynamsoft.DotNet.BarcodeReader.Bundle` | .NET | 11.6.6000 |
| `Dynamsoft.DotNet.CaptureVision.Bundle` | .NET | 3.6.6000 |
| `barcode-reader-spm` | iOS | 11.6.6000 |
| `capture-vision-spm` | iOS | 3.6.6000 |
| `dwt` | npm | 19.5.2 |
| `dynamsoft-document-viewer` | npm | 5.1.0 |
| `dynamsoft-mrz-scanner` | npm | 4.1.0 |
| `dynamsoft-document-scanner` | npm | 1.5.0 |
| `dynamsoft-capture-vision-for-node` | npm | 3.6.6000 |

A release does not reach every registry on the same day, so one product can sit on different
patch versions per ecosystem. Quote the row for the ecosystem you are installing into; never
carry a version across rows.

The table is generated, not maintained by hand. `tools/versions.json` holds the values and
`tools/latest-versions.mjs` reads them live from npm, PyPI, the Dynamsoft Maven repositories,
NuGet and the Swift Package tags:

```sh
node "<skill-dir>/tools/latest-versions.mjs"          # live, per ecosystem
node "<skill-dir>/tools/latest-versions.mjs" --offline  # cached baseline, no network
```

If the table looks older than a release you know about, run the probe and use what it returns
rather than the table. A weekly workflow opens an issue when a registry moves.

## Rules that prevent most bad answers

1. **Use the core API, not the RTU wrappers.** `BarcodeScanner`, `BarcodeReader`, `DocumentScanner`
   and `MRZScanner` are ready-to-use components with a fixed UI and almost no programmability.
   Production code uses `CaptureVisionRouter` + `CameraEnhancer` + `CameraView` +
   `CapturedResultReceiver`. Mention RTU only as a prototype shortcut, with that caveat.
2. **Verify API names** against the installed SDK types or the official API reference for the
   user's version.
3. **Link the closest example** alongside generated code when one is available. Use the
   bundled snippets and platform skill for code, and cite the full upstream project for readers.
4. **Self-host SDK assets.** Do not load wasm/models from a third-party CDN at runtime in code you
   generate; copy the installed package's `dist` into the app's static assets.
5. **Clean up.** Dispose routers, enhancers, views and workers; remove listeners; handle
   React `StrictMode` double-mounting.
6. **Camera needs a secure context** — HTTPS or `http://localhost`, and a user gesture on mobile
   browsers.
