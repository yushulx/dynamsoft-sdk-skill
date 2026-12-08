# Dynamsoft agent skills

[![skills.sh](https://skills.sh/b/yushulx/dynamsoft-sdk-skill)](https://skills.sh/yushulx/dynamsoft-sdk-skill)

> **Staging copy.** This repository is where the skills are being validated before they move to the
> Dynamsoft organization. The plugin and marketplace names are already final (`dynamsoft-sdk`,
> `dynamsoft-plugins`), so installation commands and generated projects keep working after the move.

AI agent skills for integrating the [Dynamsoft](https://www.dynamsoft.com/) SDKs.
The plugin also connects to the Dynamsoft MCP server, which serves trial-license provisioning
alongside documentation, samples and versions.

Each skill is scoped to one job — barcode scanning on web, mobile or server, MRZ, document capture,
Web TWAIN scanning, document viewing, migration, template tuning — and carries the code patterns,
licensing, pitfalls and sample links for that job. The agent loads only the one your prompt needs.

## Install

```bash
npx skills add yushulx/dynamsoft-sdk-skill                    # pick skills interactively
npx skills add yushulx/dynamsoft-sdk-skill --skill web-twain  # just one skill
```

`npx skills add` also targets OpenCode, Codex and other agents (`--agent opencode`); `--list` shows
the skills without installing.

Or install through your agent's own marketplace:

| Agent | Install |
| --- | --- |
| Claude Code | `/plugin marketplace add yushulx/dynamsoft-sdk-skill` then `/plugin install dynamsoft-sdk@dynamsoft-plugins` |
| Cursor | `/add-plugin dynamsoft-sdk`, or the marketplace listing |
| Codex CLI | `codex plugin marketplace add yushulx/dynamsoft-sdk-skill` then `codex plugin add dynamsoft-sdk@dynamsoft-plugins` |
| Gemini CLI | `gemini extensions install https://github.com/yushulx/dynamsoft-sdk-skill` |

Every channel except the OpenAI directory also connects the Dynamsoft MCP server, which needs
Node.js and runs locally so it can open a browser for the trial-license sign-in. The OpenAI
directory package is skills-only; see [docs/distribution.md](docs/distribution.md) for what each
listing carries and how to submit or update it.

## Verify GS1 locally

The `gs1-parse` skill includes a deterministic GS1 element-string parser. It runs
locally with Node.js, has no SDK or network dependency, and is intended to verify AIs and
check digits before an agent generates integration code:

```bash
npx skills add yushulx/dynamsoft-sdk-skill --skill gs1-parse
node skills/gs1-parse/tools/codepool-gs1.mjs \
  --input "01009506001375621728081310LOT-32763|21SN19531256" \
  --format "GS1 DataMatrix" --pretty
```

Use `--fixture skills/gs1-parse/fixtures/gs1-datamatrix.json` to run the checked-in
Codepool fixture. The fixture ships inside the skill, so a single-skill install can run it
without the repository tests. The command prints JSON and exits non-zero when the parser
reports errors. A valid GTIN check digit does not prove product authenticity.

Run its tests with:

```bash
node --test tests/codepool-gs1.test.mjs
```

## Skills

| Skill | Platform | Capabilities |
| --- | --- | --- |
| `dynamsoft-sdk` | — | Product/package choice, VIN/AAMVA/BCBP routing, license key, version baseline |
| `gs1-parse` | — | GS1 element strings, application identifiers, GTIN/SSCC check digits |
| `capture-vision-web` | JS/TS, React, Vue, Angular, Next | barcode, document, MRZ, label, PDF |
| `capture-vision-mobile` | Android, iOS, Flutter, React Native, MAUI | barcode, document, MRZ, label, camera |
| `capture-vision-desktop` | Python, .NET, Java, C++, Node.js, Electron | barcode, document, MRZ, label, batch |
| `web-twain` | Browser + service/REST | TWAIN/SANE/WIA/ICA/eSCL acquisition |
| `document-viewer` | Browser | View, annotate, export |
| `sdk-migration` | All | ZXing, ML Kit, Scandit, older DBR/DCV |
| `barcode-template-optimizer` | All | Decode-rate tuning and reports |

Skills are split by **platform**, because that is how the SDK is packaged: one router per platform,
several capabilities selected by template. Barcode, document, MRZ and label capture therefore live in
the same platform skill — there is no separate `mrz-*` or `document-*` mobile skill.

Coverage of every published SDK, and what has been executed versus verified against sample code, is
tracked in [`docs/coverage.md`](docs/coverage.md).

## License keys

The plugin connects to the unified Dynamsoft MCP (`simple-dynamsoft-mcp`), which serves the
trial-license tools alongside documentation, samples and versions. Run your app with a trial from
that server using the [launcher](skills/dynamsoft-sdk/tools/with-trial-license.mjs).
To prepare a license from chat, call the MCP's `prepare_trial_license` tool with the product and
edition. The response contains the provisioning status. To run code, the launcher calls the
programmatic `get_trial_license` tool, reuses the server's cache and passes the key to the SDK
process in its environment. From a checkout of this repository:

```sh
npm exec --yes --package=simple-dynamsoft-mcp@latest -- node skills/dynamsoft-sdk/tools/with-trial-license.mjs --product dbr --edition desktop -- python scan.py
```

If you installed an individual platform skill and want MCP provisioning, install its companion
with `npx skills add yushulx/dynamsoft-sdk-skill --skill dynamsoft-sdk` and use the installed
launcher's path. For an existing MCP checkout, pass `--mcp-dir PATH` to the launcher in place
of using npm exec. The [SDK selection skill](skills/dynamsoft-sdk/SKILL.md) lists the product,
edition and build settings. Existing deployment credentials and the
[manual trial portal](https://www.dynamsoft.com/customer/license/trialLicense/) are also supported.

The skills can generate and explain initialization code using just the setting name. Capture
Vision initializes `LicenseManager`, Dynamic Web TWAIN uses `Dynamsoft.DWT.ProductKey`, and
Document Viewer uses `Dynamsoft.DDV.Core.license`.

## What the MCP adds

The skills are the primary source for patterns, product trade-offs and pitfalls. The same MCP
server answers the questions a skill cannot carry:

- `search` / `read_document` — full-text search over the official documentation, for API details
  beyond a skill's curated references.
- `list_samples` / `get_sample_files` — the official sample projects, with their source links.
- `resolve_version` — the current version for a product/edition/platform.
- `describe_test_image_generators`, `generate_test_images`, `generate_mrz_test_images` — seeded
  test images with ground truth, for measuring read rate and speed.

## Version baseline

The skills target these versions (checked 2026-12-08):

| Package | Ecosystem | Version |
| --- | --- | --- |
| `dynamsoft-barcode-reader-bundle` | npm | 11.6.6000 |
| `dynamsoft-barcode-reader-bundle` | PyPI | 11.6.6000 |
| `dynamsoft-capture-vision-bundle` | npm | 3.6.6000 |
| `dynamsoft-capture-vision-bundle` | PyPI | 3.6.6000 |
| `com.dynamsoft:dbr` | Java | 11.6.6000 |
| `com.dynamsoft:barcodereaderbundle` | Android | 11.6.5000 |
| `com.dynamsoft:capturevisionbundle` | Android | 3.6.5000 |
| `Dynamsoft.DotNet.BarcodeReader.Bundle` | .NET | 11.6.6000 |
| `Dynamsoft.DotNet.CaptureVision.Bundle` | .NET | 3.6.6000 |
| `barcode-reader-spm` | iOS | 11.6.5000 |
| `capture-vision-spm` | iOS | 3.6.5000 |
| `dwt` | npm | 19.5.1 |
| `dynamsoft-document-viewer` | npm | 5.0.2 |
| `dynamsoft-mrz-scanner` | npm | 4.1.0 |
| `dynamsoft-document-scanner` | npm | 1.5.0 |
| `dynamsoft-capture-vision-for-node` | npm | 3.6.4003 |

A release does not publish to every registry on the same day, so the same product can sit on
different patch versions per ecosystem. Do not collapse the rows.

`skills/dynamsoft-sdk/tools/versions.json` is the source of truth. Refresh every row and the
skills that quote them with:

```sh
node skills/dynamsoft-sdk/tools/latest-versions.mjs --write   # or --md to preview
```

The [version drift workflow](.github/workflows/version-drift.yml) runs the same probe weekly and
opens an issue when a registry moves ahead of the file.

## Repository layout

```text
.claude-plugin/    Claude Code plugin and marketplace manifests
.cursor-plugin/    Cursor plugin and marketplace manifests
.codex-plugin/     Codex / OpenAI plugin manifest
.mcp.json          the Dynamsoft MCP server entry
skills/            one directory per skill
scripts/verify.mjs manifest, frontmatter and encoding checks
```

## Privacy and data flow

The launcher connects to the [`simple-dynamsoft-mcp` server](https://github.com/yushulx/simple-dynamsoft-mcp)
over local stdio. The following steps describe a fresh trial. An eligible cached license skips sign-in.

| Step | What happens | Where the data goes |
| --- | --- | --- |
| 1 | `get_trial_license` opens the Dynamsoft customer portal in your browser | your browser → `www.dynamsoft.com` |
| 2 | You sign in with Google | Google → the Dynamsoft portal (the portal's own OAuth) |
| 3 | The server reads the portal's session cookies over the DevTools protocol | local only |
| 4 | It calls three portal endpoints (`User/Info`, `Trial/GetCompanyRecordList`, `Trial/RequestFromWeb`) | local → `www.dynamsoft.com` |
| 5 | It stores the session and the key under `~/.dynamsoft-license-mcp` with owner-only permissions | local only |
| 6 | The MCP tool returns the key to its caller | launcher memory, then the specified SDK process |

Calling the legacy `get_trial_license` tool directly from a chat client exposes its full response
to that client. The launcher keeps this response out of the model's context. Browser license
settings included in an application build are visible to its clients.

- **Signing out** is deleting `~/.dynamsoft-license-mcp`.

Dynamsoft's own privacy policy: <https://www.dynamsoft.com/privacy/>.

## Development

```bash
node scripts/verify.mjs                    # manifests, frontmatter, BOM and mojibake
```

Contribution rules — skill structure, licence wording, and the checks to run — are in
[`CONTRIBUTING.md`](CONTRIBUTING.md).

Every skill's frontmatter is deliberately limited to `name` and `description` so the same file works
unchanged in Claude Code, Cursor and Codex.

## Tests

`scripts/verify.mjs` runs on Linux, Windows and macOS in CI, and the SDK smoke tests decode the same
generated QR fixture through every language binding:

| Binding | Test | Tier |
| --- | --- | --- |
| Python | `tests/sdk-smoke/python/scan.py` | executed |
| Node.js | `tests/sdk-smoke/node/scan.mjs` | executed |
| Java | `tests/sdk-smoke/java/Scan.java` | executed |
| .NET | `tests/sdk-smoke/dotnet` | builds; decode runs in CI |

The workflow needs a repository secret named `DYNAMSOFT_LICENSE_KEY`; without it the SDK jobs are
skipped with a warning rather than failing. See [`docs/coverage.md`](docs/coverage.md) for the tier
of every product, platform and framework, and [`docs/e2e-2026-11-10.md`](docs/e2e-2026-11-10.md) for
the defects these runs already caught.

## License

MIT. Dynamsoft SDKs themselves are commercial products with their own licenses.
