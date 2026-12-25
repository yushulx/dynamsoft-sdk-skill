#!/usr/bin/env node
// Repository check: manifests agree, every skill has portable frontmatter, and the
// Runs in CI and on pre-push.
//
//   node scripts/verify.mjs

import { existsSync, readdirSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const readJson = (rel) => JSON.parse(readFileSync(join(root, rel), "utf8"));
const readText = (rel) => readFileSync(join(root, rel), "utf8");

const problems = [];
const notes = [];
const check = (ok, message) => { if (!ok) problems.push(message); };

// --- plugin manifests -------------------------------------------------------
const claudePlugin = readJson(".claude-plugin/plugin.json");
const claudeMarket = readJson(".claude-plugin/marketplace.json");
const cursorPlugin = readJson(".cursor-plugin/plugin.json");
const cursorMarket = readJson(".cursor-plugin/marketplace.json");
const codexPlugin = readJson(".codex-plugin/plugin.json");

const versions = {
  ".claude-plugin/plugin.json": claudePlugin.version,
  ".cursor-plugin/plugin.json": cursorPlugin.version,
  ".cursor-plugin/marketplace.json": cursorMarket.metadata?.version,
  ".codex-plugin/plugin.json": codexPlugin.version
};
const distinctVersions = new Set(Object.values(versions));
check(distinctVersions.size === 1, `plugin versions disagree: ${JSON.stringify(versions)}`);
notes.push(`plugin version: ${claudePlugin.version}`);

const pluginNames = new Set([claudePlugin.name, cursorPlugin.name, codexPlugin.name]);
check(pluginNames.size === 1, `plugin names disagree: ${[...pluginNames].join(", ")}`);

check(claudeMarket.plugins?.some((plugin) => plugin.name === claudePlugin.name), "claude marketplace does not list the plugin");
check(cursorMarket.plugins?.some((plugin) => plugin.name === cursorPlugin.name), "cursor marketplace does not list the plugin");

check(JSON.stringify(claudePlugin.mcpServers) === JSON.stringify("./.mcp.json"), "claude plugin must reference ./.mcp.json");
check(claudeMarket.owner?.name === "Dynamsoft", "claude marketplace owner must be Dynamsoft");
check(cursorMarket.owner?.name === "Dynamsoft", "cursor marketplace owner must be Dynamsoft");

// --- mcp config -------------------------------------------------------------
// Snyk flags an unpinned @latest MCP package because the launcher process handles a license
// credential. Keep the exact version in versions.json and require every manifest, example and
// CI job to agree with it.
const baselineFile = "skills/dynamsoft-sdk/tools/versions.json";
const baseline = existsSync(join(root, baselineFile)) ? readJson(baselineFile) : null;
const mcpVersion = baseline?.packages?.find((entry) => entry.package === "simple-dynamsoft-mcp")?.cached;
check(/^\d+\.\d+\.\d+$/.test(mcpVersion || ""), `${baselineFile} needs a pinned simple-dynamsoft-mcp version`);
const mcpSpec = `simple-dynamsoft-mcp@${mcpVersion}`;

const mcp = readJson(".mcp.json");
const servers = Object.entries(mcp.mcpServers || {});
check(servers.length === 1, `expected exactly one MCP server, found ${servers.length}`);
const [, server] = servers[0] || [];
check(server?.command === "npx", "MCP server must run through npx");
check(JSON.stringify(server?.args || []) === JSON.stringify(["-y", mcpSpec]), `MCP server args must pin ${mcpSpec}`);
check(JSON.stringify(cursorPlugin.mcpServers?.["dynamsoft"]) === JSON.stringify(server), "cursor plugin MCP entry disagrees with .mcp.json");
for (const rel of ["README.md", "skills/dynamsoft-sdk/SKILL.md", ".github/workflows/ci.yml"]) {
  check(readText(rel).includes(`--package=${mcpSpec}`), `${rel} must pin --package=${mcpSpec}`);
  check(!readText(rel).includes("simple-dynamsoft-mcp@latest"), `${rel} must not use an unpinned simple-dynamsoft-mcp@latest`);
}

// --- gemini extension -------------------------------------------------------
// The Gemini CLI gallery crawls repositories tagged `gemini-cli-extension` and
// requires gemini-extension.json at the repository root. Its name has to match
// the extension directory name, which for a git install is the repository name.
const gemini = readJson("gemini-extension.json");
check(gemini.name === "dynamsoft-sdk-skill", `gemini-extension.json name must match the repository directory: ${gemini.name}`);
check(gemini.version === claudePlugin.version, `gemini-extension.json version ${gemini.version} disagrees with the plugin version ${claudePlugin.version}`);
check(Boolean(gemini.description) && gemini.description.length <= 400, "gemini-extension.json needs a short description");
const geminiServers = Object.entries(gemini.mcpServers || {});
check(geminiServers.length === 1, `gemini-extension.json should declare one MCP server, found ${geminiServers.length}`);
check(JSON.stringify(geminiServers[0]?.[1]) === JSON.stringify(server), "gemini-extension.json MCP entry disagrees with .mcp.json");
notes.push(`gemini extension: ${gemini.name}@${gemini.version}`);

// --- codex listing limits ---------------------------------------------------
const iface = codexPlugin.interface || {};
check((iface.displayName || "").length <= 30, `interface.displayName exceeds 30 chars: ${iface.displayName}`);
check((iface.shortDescription || "").length <= 30, `interface.shortDescription exceeds 30 chars: ${iface.shortDescription}`);
check((iface.longDescription || "").length <= 4000, `interface.longDescription exceeds 4000 chars`);
check((iface.developerName || "").length <= 80, `interface.developerName exceeds 80 chars`);
check((iface.capabilities || []).length <= 20, "interface.capabilities accepts at most 20 entries");
for (const capability of iface.capabilities || []) {
  check(capability.length <= 120, `interface.capabilities entry exceeds 120 chars: ${capability}`);
}
check((iface.defaultPrompt || []).length <= 3, "interface.defaultPrompt accepts at most 3 prompts");
for (const prompt of iface.defaultPrompt || []) {
  check(prompt.length <= 128, `defaultPrompt exceeds 128 chars: ${prompt}`);
  check(!prompt.includes("\n") && !prompt.includes("@"), `defaultPrompt must be single-line without @mentions: ${prompt}`);
}
for (const key of ["websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"]) {
  check(typeof iface[key] === "string" && iface[key].startsWith("https://"), `interface.${key} must be an https URL`);
}
// Directory branding assets must be square, at least 48x48, and inside the package.
for (const key of ["composerIcon", "logo"]) {
  const path = iface[key];
  check(typeof path === "string" && path.startsWith("./"), `interface.${key} must be a ./-prefixed relative path: ${path}`);
  check(typeof path === "string" && existsSync(join(root, path)), `interface.${key} points at a missing file: ${path}`);
  if (typeof path !== "string" || !existsSync(join(root, path))) continue;
  if (!path.endsWith(".svg")) continue;
  const svg = readText(path);
  const viewBox = /viewBox\s*=\s*"([^"]+)"/.exec(svg)?.[1]?.trim().split(/[\s,]+/).map(Number);
  const width = Number(/\bwidth\s*=\s*"([\d.]+)"/.exec(svg)?.[1]);
  const height = Number(/\bheight\s*=\s*"([\d.]+)"/.exec(svg)?.[1]);
  const squareViewBox = viewBox?.length === 4 && viewBox[2] === viewBox[3] && viewBox[2] >= 48;
  const squareSize = width > 0 && width === height && width >= 48;
  check(squareViewBox || squareSize, `interface.${key} must be a square SVG of at least 48x48: ${path}`);
}
// The directory requires at least 2:1 contrast against white (light) and #212121 (dark).
if (typeof iface.brandColor === "string" && /^#[0-9a-f]{6}$/i.test(iface.brandColor)) {
  const luminance = (hex) => {
    const channel = (value) => {
      const c = value / 255;
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    };
    const [r, g, b] = [1, 3, 5].map((offset) => parseInt(hex.slice(offset, offset + 2), 16));
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
  };
  const brand = luminance(iface.brandColor);
  const contrast = (other) => (Math.max(brand, other) + 0.05) / (Math.min(brand, other) + 0.05);
  check(contrast(1) >= 2, `interface.brandColor ${iface.brandColor} needs 2:1 contrast against white`);
  check(contrast(luminance("#212121")) >= 2, `interface.brandColor ${iface.brandColor} needs 2:1 contrast against #212121`);
} else {
  check(false, "interface.brandColor must be a #rrggbb value");
}
check(Array.isArray(codexPlugin.skills) || typeof codexPlugin.skills === "string", "codex plugin should declare skills");
check(typeof codexPlugin.mcpServers === "string" && existsSync(join(root, codexPlugin.mcpServers)), `codex plugin mcpServers must point at an existing file: ${codexPlugin.mcpServers}`);

// --- skills -----------------------------------------------------------------
const skillsRoot = join(root, "skills");
const skillDirs = readdirSync(skillsRoot, { withFileTypes: true })
  .filter((entry) => entry.isDirectory())
  .map((entry) => entry.name)
  .sort();
check(skillDirs.length > 0, "no skills found");

const skillMeta = [];
for (const dir of skillDirs) {
  const file = join(skillsRoot, dir, "SKILL.md");
  if (!existsSync(file)) { problems.push(`${dir}: missing SKILL.md`); continue; }
  const text = readFileSync(file, "utf8");
  const match = /^---\r?\n([\s\S]*?)\r?\n---/.exec(text);
  if (!match) { problems.push(`${dir}: missing YAML frontmatter`); continue; }
  const front = match[1];
  const name = /^name:\s*(.+)$/m.exec(front)?.[1]?.trim().replace(/^['"]|['"]$/g, "");
  const description = /^description:\s*(.+)$/m.exec(front)?.[1]?.trim();
  check(name === dir, `${dir}: frontmatter name "${name}" must match the directory`);
  check(Boolean(description), `${dir}: missing description`);
  if (description) {
    check(description.length <= 1024, `${dir}: description is ${description.length} chars (limit 1024)`);
    check(description.length >= 40, `${dir}: description is too short to route on (${description.length} chars)`);
  }
  const body = text.slice(match[0].length).trim();
  check(body.length > 200, `${dir}: body is suspiciously short (${body.length} chars)`);
  check(/^## /m.test(body), `${dir}: body should have at least one "## " section`);
  skillMeta.push({ dir, name, description });
}

// --- version baseline -------------------------------------------------------
// The skills quote exact versions and tools/versions.json is the only place those numbers may
// come from. `--write` refreshes the JSON; this check is what catches a JSON update that never
// reached the two tables readers actually see.
if (!baseline) {
  problems.push(`${baselineFile} is missing`);
} else {
  check(/^\d{4}-\d{2}-\d{2}$/.test(baseline.checked || ""), `${baselineFile} needs a "checked" date (YYYY-MM-DD)`);
  const expected = new Map();
  const shown = (entry) => (entry.label || entry.ecosystem).toLowerCase();
  for (const entry of baseline.packages || []) {
    const key = `${entry.package}|${shown(entry)}`;
    check(Boolean(entry.track), `${baselineFile}: ${key} has no track`);
    check(/^\d/.test(entry.cached || ""), `${baselineFile}: ${key} has no cached version`);
    expected.set(key, entry);
  }
  const mustQuote = new Set(
    [...expected.entries()].filter(([, entry]) => entry.quoted !== false).map(([key]) => key)
  );

  // Rows look like: | `package` | npm | 11.6.5000 |
  const tableRows = (rel, marker) => {
    const text = readText(rel);
    const start = text.indexOf(marker);
    if (start < 0) return null;
    const rest = text.slice(start + marker.length);
    const end = rest.search(/^## /m);
    const section = end < 0 ? rest : rest.slice(0, end);
    const found = [];
    for (const line of section.split("\n")) {
      const cells = line.split("|").map((cell) => cell.trim().replace(/^`|`$/g, ""));
      if (cells.length < 5) continue;
      if (!/^\d+\.\d+/.test(cells[3])) continue;
      found.push({ package: cells[1], ecosystem: cells[2], version: cells[3] });
    }
    return found;
  };

  for (const [rel, marker] of [
    ["skills/dynamsoft-sdk/SKILL.md", "## 6. Version baseline"],
    ["README.md", "## Version baseline"]
  ]) {
    const rows = tableRows(rel, marker);
    if (!rows) {
      problems.push(`${rel}: no "${marker}" section`);
      continue;
    }
    const seen = new Set();
    for (const row of rows) {
      const key = `${row.package}|${row.ecosystem.toLowerCase()}`;
      const entry = expected.get(key);
      if (!entry) {
        problems.push(`${rel}: ${key} is not listed in ${baselineFile}`);
        continue;
      }
      seen.add(key);
      check(
        row.version === entry.cached,
        `${rel}: ${key} says ${row.version}, ${baselineFile} says ${entry.cached}`
      );
    }
    const missing = [...mustQuote].filter((key) => !seen.has(key));
    check(missing.length === 0, `${rel}: version table is missing ${missing.join(", ")}`);
  }
  notes.push(`version baseline: ${mustQuote.size} packages, checked ${baseline.checked}`);
}

// --- changelog --------------------------------------------------------------
const changelog = join(root, "CHANGELOG.md");
if (existsSync(changelog)) {
  const text = readFileSync(changelog, "utf8");
  check(
    text.includes(`## [${claudePlugin.version}]`),
    `CHANGELOG.md has no "## [${claudePlugin.version}]" section for the current plugin version`
  );
  check(/^## \[Unreleased\]/m.test(text), "CHANGELOG.md should keep an Unreleased section");
} else {
  problems.push("CHANGELOG.md is missing (Cursor's third-party layout expects one)");
}

// --- skills.sh grouping -----------------------------------------------------
const groupsFile = join(root, "skills.sh.json");
if (existsSync(groupsFile)) {
  const groups = JSON.parse(readFileSync(groupsFile, "utf8"));
  const names = new Set(skillDirs);
  const listed = new Set();
  for (const group of groups.groupings || []) {
    for (const skill of group.skills || []) {
      check(names.has(skill), `skills.sh.json references unknown skill "${skill}"`);
      listed.add(skill);
    }
  }
  const missing = [...names].filter((name) => !listed.has(name));
  check(missing.length === 0, `skills.sh.json does not group: ${missing.join(", ")}`);
}

// --- encoding ---------------------------------------------------------------
// A UTF-8 BOM breaks YAML frontmatter and JSON.parse, and it has slipped in twice.
// Mojibake (UTF-8 read as Windows-1252 and saved again, so an em dash becomes the three
// characters U+00E2 U+20AC U+201D) has slipped in through Windows editors; agents copy it
// verbatim into generated code.
const bomFiles = [];
const mojibakeFiles = [];
const mojibake = /[ÂÃâ][\u0080-\u00bf\u0152-\u0192\u02c6-\u02dc\u2013-\u2122]/;
const walk = (dir) => {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === "node_modules" || entry.name === ".git") continue;
    const full = join(dir, entry.name);
    if (entry.isDirectory()) { walk(full); continue; }
    if (!/\.(md|json|ya?ml|mjs|js|py|html|txt)$|^\.gitignore$/.test(entry.name)) continue;
    const bytes = readFileSync(full);
    const rel = full.slice(root.length + 1);
    if (bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) bomFiles.push(rel);
    if (mojibake.test(bytes.toString("utf8"))) mojibakeFiles.push(rel);
  }
};
walk(root);
check(bomFiles.length === 0, `files start with a UTF-8 BOM: ${bomFiles.join(", ")}`);
check(mojibakeFiles.length === 0, `files contain mojibake (UTF-8 decoded as Windows-1252): ${mojibakeFiles.join(", ")}`);

// --- summary ----------------------------------------------------------------
console.log(`skills: ${skillDirs.length}`);
for (const meta of skillMeta) console.log(`  ${meta.name.padEnd(28)} ${String(meta.description.length).padStart(4)} chars`);
for (const note of notes) console.log(note);

if (problems.length > 0) {
  console.error(`\n${problems.length} problem(s):`);
  for (const problem of problems) console.error(`  - ${problem}`);
  process.exit(1);
}
console.log("\nOK");
