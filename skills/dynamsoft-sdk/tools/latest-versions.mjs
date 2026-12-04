#!/usr/bin/env node
// Resolve the current release of every Dynamsoft package the skills mention, so a version
// number never has to be edited by hand.
//
//   node skills/dynamsoft-sdk/tools/latest-versions.mjs            # probe and print a table
//   node skills/dynamsoft-sdk/tools/latest-versions.mjs --md       # print a Markdown table
//   node skills/dynamsoft-sdk/tools/latest-versions.mjs --json     # machine readable
//   node skills/dynamsoft-sdk/tools/latest-versions.mjs --offline  # cached baseline, no network
//   node skills/dynamsoft-sdk/tools/latest-versions.mjs --check    # exit 1 when the cache drifts
//   node skills/dynamsoft-sdk/tools/latest-versions.mjs --write    # refresh versions.json
//
// Versions are read from the registry the package is installed from, not from a release-notes
// page: the registry is the thing a build actually resolves, and its API is a stable contract.
//
// Note that "latest" is per ecosystem, not per product. DBR 11.6 can be 11.6.5000 on npm while
// PyPI is already on 11.6.6000; both are current. Never collapse them into one number.
//
// Set GITHUB_TOKEN to raise the GitHub rate limit for the Swift Package Manager probes.

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const cacheFile = join(here, "versions.json");
const TIMEOUT_MS = 15000;

const argv = new Set(process.argv.slice(2));
if (argv.has("--help") || argv.has("-h")) {
  console.log(readFileSync(fileURLToPath(import.meta.url), "utf8").split("\n").slice(1, 17).join("\n").replace(/^\/\/ ?/gm, ""));
  process.exit(0);
}

const offline = argv.has("--offline");
const asJson = argv.has("--json");
const asMarkdown = argv.has("--md");
const write = argv.has("--write");
const check = argv.has("--check");

// --- registry probes --------------------------------------------------------

async function getText(url, headers = {}) {
  const res = await fetch(url, { headers, signal: AbortSignal.timeout(TIMEOUT_MS) });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.text();
}

async function getJson(url, headers = {}) {
  return JSON.parse(await getText(url, { accept: "application/json", ...headers }));
}

const probes = {
  async npm(def) {
    return (await getJson(`https://registry.npmjs.org/${def.id}/latest`)).version;
  },
  async pypi(def) {
    return (await getJson(`https://pypi.org/pypi/${def.id}/json`)).info.version;
  },
  async maven(def) {
    const group = def.group.replace(/\./g, "/");
    const xml = await getText(`${def.id}/${group}/${def.artifact}/maven-metadata.xml`);
    const release = /<release>([^<]+)<\/release>/.exec(xml)?.[1];
    if (!release) throw new Error("maven-metadata has no <release>");
    return release;
  },
  async nuget(def) {
    const data = await getJson(`https://api.nuget.org/v3-flatcontainer/${def.id.toLowerCase()}/index.json`);
    const stable = (data.versions || []).filter((v) => !v.includes("-"));
    if (stable.length === 0) throw new Error("no stable version");
    return stable.sort(compare)[stable.length - 1];
  },
  async spm(def) {
    const headers = { accept: "application/vnd.github+json" };
    if (process.env.GITHUB_TOKEN) headers.authorization = `Bearer ${process.env.GITHUB_TOKEN}`;
    const tags = await getJson(`https://api.github.com/repos/${def.id}/tags?per_page=100`, headers);
    const versions = (tags || [])
      .map((tag) => String(tag.name).replace(/^v/i, ""))
      .filter((v) => /^\d+\.\d+/.test(v))
      .sort(compare);
    if (versions.length === 0) throw new Error("no version tags");
    return versions[versions.length - 1];
  }
};

// --- version comparison -----------------------------------------------------

function segments(version) {
  return String(version)
    .trim()
    .replace(/^v/i, "")
    .split(/[.+-]/)
    .map((part) => {
      const n = Number.parseInt(part, 10);
      return Number.isFinite(n) ? n : 0;
    });
}

function compare(a, b) {
  const left = segments(a);
  const right = segments(b);
  for (let i = 0; i < Math.max(left.length, right.length); i += 1) {
    const x = left[i] ?? 0;
    const y = right[i] ?? 0;
    if (x !== y) return x < y ? -1 : 1;
  }
  return 0;
}

// --- resolve ----------------------------------------------------------------

const baseline = JSON.parse(readFileSync(cacheFile, "utf8"));
const packages = baseline.packages;

const results = await Promise.all(
  packages.map(async (def) => {
    const row = {
      ecosystem: def.label || def.ecosystem,
      package: def.package,
      track: def.track,
      cached: def.cached,
      latest: null,
      status: "offline"
    };
    if (offline) return row;
    try {
      row.latest = await probes[def.registry](def);
      const delta = compare(row.latest, def.cached);
      row.status = delta > 0 ? "DRIFT" : delta < 0 ? "AHEAD" : "ok";
    } catch (error) {
      row.status = "error";
      row.detail = error.message;
    }
    return row;
  })
);

const drifted = results.filter((row) => row.status === "DRIFT");
const errored = results.filter((row) => row.status === "error");
const ahead = results.filter((row) => row.status === "AHEAD");

// --- output -----------------------------------------------------------------

if (asJson) {
  console.log(JSON.stringify({ checked: baseline.checked, offline, results }, null, 2));
} else if (asMarkdown) {
  console.log("| Package | Ecosystem | Track | Current |");
  console.log("| --- | --- | --- | --- |");
  for (const row of results) {
    const version = row.latest || row.cached;
    const mark = row.status === "DRIFT" ? ` (cache says ${row.cached})` : "";
    console.log(`| \`${row.package}\` | ${row.ecosystem} | \`${row.track}\` | ${version}${mark} |`);
  }
} else {
  const headers = ["Ecosystem", "Package", "Track", "Cached", "Latest", "Status"];
  const table = results.map((row) => [
    row.ecosystem,
    row.package,
    row.track,
    row.cached,
    row.latest || "-",
    row.status
  ]);
  const widths = headers.map((header, i) => Math.max(header.length, ...table.map((line) => line[i].length)));
  const render = (cells) => cells.map((cell, i) => cell.padEnd(widths[i])).join("  ").trimEnd();
  console.log(render(headers));
  console.log(render(widths.map((width) => "-".repeat(width))));
  for (const line of table) console.log(render(line));

  if (offline) {
    console.log(`\nCached baseline from ${baseline.checked}. Re-run without --offline for live versions.`);
  }
}

if (errored.length > 0 && !asJson) {
  console.error(`\n${errored.length} probe(s) failed:`);
  for (const row of errored) console.error(`  ${row.package} (${row.ecosystem}): ${row.detail}`);
}

if (ahead.length > 0 && !asJson) {
  console.error(`\n${ahead.length} cache entr(ies) are newer than the registry. Check the registry id before trusting them.`);
}

if (drifted.length > 0 && !asJson) {
  console.error(`\n${drifted.length} package(s) behind. Run with --write to update versions.json, then align the skills.`);
}

// --- write back -------------------------------------------------------------

if (write) {
  if (offline) {
    console.error("\n--write needs live versions; drop --offline.");
    process.exit(2);
  }
  const now = new Date();
  const checked = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  const next = packages.map((def, i) => {
    const row = results[i];
    return row.latest && row.status !== "error" ? { ...def, cached: row.latest } : def;
  });
  writeFileSync(cacheFile, `${JSON.stringify({ ...baseline, checked, packages: next }, null, 2)}\n`, "utf8");
  console.error(`\nWrote ${next.filter((def, i) => def.cached !== packages[i].cached).length} update(s) to versions.json (${checked}).`);
}

if (check && (drifted.length > 0 || errored.length > 0)) {
  process.exit(1);
}
