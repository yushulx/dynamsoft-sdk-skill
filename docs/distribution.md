# Distribution

Where this plugin is available, what each listing carries, and what still has to be
submitted by a person. Requirements were re-checked against the vendors' own docs on
2026-12-08; they change, so re-read the linked page before submitting.

## Live now (no submission needed)

| Channel | How users install | Carries |
| --- | --- | --- |
| Claude Code repository marketplace | `claude plugin marketplace add yushulx/dynamsoft-sdk-skill`, then `claude plugin install dynamsoft-sdk@dynamsoft-plugins` | skills + `.mcp.json` (stdio) |
| Cursor | `/add-plugin dynamsoft-sdk` from the repository marketplace | skills + `.cursor-plugin/plugin.json` MCP entry |
| Codex CLI / Copilot CLI repository marketplace | `codex plugin marketplace add yushulx/dynamsoft-sdk-skill` | skills + `mcpServers: ./.mcp.json` |
| Gemini CLI | `gemini extensions install https://github.com/yushulx/dynamsoft-sdk-skill` | `skills/` + `gemini-extension.json` MCP entry |
| skills.sh / `npx skills` | `npx skills add yushulx/dynamsoft-sdk-skill` | `skills/` + `skills.sh.json` |

A repository marketplace is published the moment the manifest is on `main`; there is no review.
`node scripts/verify.mjs` is the gate that keeps the manifests, the icons and the version
baseline consistent.

## Directory listings that need a person

These are reviewed by the vendor and must be submitted from an account that owns the listing.

### Anthropic directory (claude.ai, Cowork, Claude Code)

- Portal: <https://claude.ai/directory/manage> — "Submit new" → **Plugin bundle**.
- Needs a paid claude.ai plan and a connected GitHub account with push access to this
  repository. The repository must be public before the listing goes live.
- Source fields: repository `yushulx/dynamsoft-sdk-skill`, plugin path empty (the manifest is at
  the repository root), tracked branch `main`.
- Local pre-check: `claude plugin validate . --strict` (the CLI is not installed on the
  machine this was prepared on, so run it before submitting).
- The official `anthropics/claude-plugins-official` repository no longer takes pull requests;
  everything goes through the portal.

### Cursor marketplace

- Form: <https://cursor.com/marketplace/publish> — every plugin is reviewed by hand.
- Checklist status: `.cursor-plugin/plugin.json` present, name `dynamsoft-sdk` is lowercase
  kebab-case, MIT licence, public repository, README documents usage, logo committed at
  `assets/logo.svg`, all manifest paths relative, skills have `name` + `description` frontmatter.
- Cursor also reviews the publisher's identity, so the listing has to be submitted from the
  account that should own it.

### OpenAI plugin directory (ChatGPT + Codex)

- Upload a ZIP in the dashboard. Build it with:

  ```sh
  node scripts/build-plugin-zip.mjs
  ```

  It writes `dist/dynamsoft-sdk-<version>-openai.zip` with `.codex-plugin/`, `skills/`,
  `assets/`, `README.md` and `LICENSE` at the archive root, strips `mcpServers` from the
  manifest and leaves `.mcp.json` out, because a skills-only package must not carry MCP
  configuration. The script fails on any limit or path problem before it writes a file.
- The package is skills-only on purpose: an MCP-backed listing would need a production HTTPS
  server, domain verification, a demo recording and exactly five positive plus three negative
  test cases, and this server must run locally to reach the user's browser for the license
  sign-in.
- Still required for a skills-only listing: verified developer or business identity, the policy
  attestations, and a content-safety and information-security scan of every bundled skill
  (up to two hours).
- Listing copy must not mention prices, trials or discounts; `interface.longDescription` does
  not.

## Identity

The manifests name Dynamsoft as author and owner while the repository lives under `yushulx`.
Cursor reviews publisher legitimacy and OpenAI sets the displayed developer name from the
verified identity, so a directory listing that claims to be Dynamsoft has to be submitted from
a verified Dynamsoft account — and moving the repository to a Dynamsoft-owned organisation
would remove the mismatch.

## Gemini CLI gallery

The gallery crawls public repositories tagged `gemini-cli-extension` with
`gemini-extension.json` at the root; there is no submission form. After tagging, expect 24–48
hours. If the extension does not appear, GitHub code search may not have indexed the manifest
yet:

```sh
gh api 'search/code?q=repo:yushulx/dynamsoft-sdk-skill+filename:gemini-extension.json' --jq .total_count
```
