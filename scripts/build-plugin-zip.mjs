#!/usr/bin/env node
// Build the skills-only package for the OpenAI plugin directory.
//
//   node scripts/build-plugin-zip.mjs [--out dist]
//
// The directory accepts a ZIP whose root holds .codex-plugin/, skills/ and
// assets/ — no repository wrapper — and a skills-only package must not carry
// MCP configuration. So this export strips `mcpServers` from the manifest and
// leaves .mcp.json, the other agents' manifests and the repository tooling
// behind. Everything else is the repository content the directory reads.
//
// The writer is dependency-free (zlib deflate + CRC32) so the same bytes are
// produced on every platform, with fixed timestamps and sorted entries.

import { createHash } from "node:crypto";
import { deflateRawSync } from "node:zlib";
import { mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, posix, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const outIndex = args.indexOf("--out");
const outDir = resolve(root, outIndex >= 0 ? args[outIndex + 1] : "dist");

const manifest = JSON.parse(readFileSync(join(root, ".codex-plugin", "plugin.json"), "utf8"));
const version = manifest.version;

// Package layout. README and LICENSE travel with the package; everything else
// is what the directory needs to load and brand the plugin.
const INCLUDE = [".codex-plugin", "skills", "assets", "README.md", "LICENSE"];
const EXCLUDE = new Set([".mcp.json", "gemini-extension.json", "skills.sh.json", "CONTRIBUTING.md"]);

const LIMITS = {
  maxEntries: 5000,
  maxFileBytes: 100 * 1024 * 1024,
  maxExtractedBytes: 512 * 1024 * 1024,
  maxCompressedBytes: 100 * 1024 * 1024,
  maxPathSegments: 20
};

function collect(relative) {
  const absolute = join(root, relative);
  const stats = statSync(absolute);
  if (stats.isDirectory()) {
    return readdirSync(absolute).flatMap((entry) => collect(join(relative, entry)));
  }
  return [relative.split(sep).join("/")];
}

const files = INCLUDE.flatMap((entry) => collect(entry))
  .filter((path) => !EXCLUDE.has(path))
  .sort();

const problems = [];
const entries = [];
let extractedBytes = 0;

for (const path of files) {
  const segments = path.split("/");
  if (segments.length > LIMITS.maxPathSegments) problems.push(`${path}: more than ${LIMITS.maxPathSegments} path segments`);
  if (path.startsWith("/") || segments.includes("..")) problems.push(`${path}: unsafe path`);
  const data = readFileSync(join(root, path));
  if (data.byteLength > LIMITS.maxFileBytes) problems.push(`${path}: larger than ${LIMITS.maxFileBytes} bytes`);
  extractedBytes += data.byteLength;
  entries.push({ path, data: path === ".codex-plugin/plugin.json" ? Buffer.from(skillsOnlyManifest(), "utf8") : data });
}

if (entries.length > LIMITS.maxEntries) problems.push(`${entries.length} entries exceeds ${LIMITS.maxEntries}`);
if (extractedBytes > LIMITS.maxExtractedBytes) problems.push(`extracted size exceeds ${LIMITS.maxExtractedBytes} bytes`);

// Declared assets must exist inside the package.
const packaged = new Set(entries.map((entry) => entry.path));
for (const key of ["composerIcon", "logo"]) {
  const asset = manifest.interface?.[key];
  if (typeof asset !== "string" || !asset.startsWith("./")) {
    problems.push(`interface.${key} must be a ./-prefixed relative path`);
    continue;
  }
  if (!packaged.has(asset.slice(2))) problems.push(`interface.${key} is not in the package: ${asset}`);
}
if (manifest.interface?.screenshots) problems.push("skills-only packages must not declare interface.screenshots");

function skillsOnlyManifest() {
  const { mcpServers, ...rest } = manifest;
  return JSON.stringify(rest, null, 2) + "\n";
}

// The export must not carry MCP configuration, whatever the source manifest does.
if ("mcpServers" in JSON.parse(skillsOnlyManifest())) problems.push("the exported manifest still declares mcpServers");
if (packaged.has(".mcp.json")) problems.push(".mcp.json must not be packaged in a skills-only export");

if (problems.length > 0) {
  for (const problem of problems) console.error("problem: " + problem);
  process.exit(1);
}

// --- minimal zip writer -----------------------------------------------------
const CRC_TABLE = (() => {
  const table = new Int32Array(256);
  for (let i = 0; i < 256; i += 1) {
    let c = i;
    for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    table[i] = c;
  }
  return table;
})();

function crc32(buffer) {
  let crc = -1;
  for (const byte of buffer) crc = (crc >>> 8) ^ CRC_TABLE[(crc ^ byte) & 0xff];
  return (crc ^ -1) >>> 0;
}

// Fixed DOS timestamp (1980-01-01 00:00:00) keeps the archive reproducible.
const DOS_TIME = 0;
const DOS_DATE = 33;

const locals = [];
const centrals = [];
let offset = 0;

for (const entry of entries) {
  const nameBytes = Buffer.from(entry.path, "utf8");
  const compressed = deflateRawSync(entry.data, { level: 9 });
  const useDeflate = compressed.byteLength < entry.data.byteLength;
  const payload = useDeflate ? compressed : entry.data;
  const method = useDeflate ? 8 : 0;
  const crc = crc32(entry.data);

  const local = Buffer.alloc(30 + nameBytes.length);
  local.writeUInt32LE(0x04034b50, 0);
  local.writeUInt16LE(20, 4); // version needed
  local.writeUInt16LE(0x0800, 6); // UTF-8 names
  local.writeUInt16LE(method, 8);
  local.writeUInt16LE(DOS_TIME, 10);
  local.writeUInt16LE(DOS_DATE, 12);
  local.writeUInt32LE(crc, 14);
  local.writeUInt32LE(payload.byteLength, 18);
  local.writeUInt32LE(entry.data.byteLength, 22);
  local.writeUInt16LE(nameBytes.length, 26);
  local.writeUInt16LE(0, 28);
  nameBytes.copy(local, 30);

  const central = Buffer.alloc(46 + nameBytes.length);
  central.writeUInt32LE(0x02014b50, 0);
  central.writeUInt16LE(20, 4); // version made by
  central.writeUInt16LE(20, 6); // version needed
  central.writeUInt16LE(0x0800, 8);
  central.writeUInt16LE(method, 10);
  central.writeUInt16LE(DOS_TIME, 12);
  central.writeUInt16LE(DOS_DATE, 14);
  central.writeUInt32LE(crc, 16);
  central.writeUInt32LE(payload.byteLength, 20);
  central.writeUInt32LE(entry.data.byteLength, 24);
  central.writeUInt16LE(nameBytes.length, 28);
  central.writeUInt16LE(0, 30);
  central.writeUInt16LE(0, 32);
  central.writeUInt16LE(0, 34);
  central.writeUInt16LE(0, 36);
  central.writeUInt32LE((0o100644 << 16) >>> 0, 38); // external attributes: regular file, 0644
  central.writeUInt32LE(offset, 42);
  nameBytes.copy(central, 46);

  locals.push(local, payload);
  centrals.push(central);
  offset += local.byteLength + payload.byteLength;
}

const centralBuffer = Buffer.concat(centrals);
const end = Buffer.alloc(22);
end.writeUInt32LE(0x06054b50, 0);
end.writeUInt16LE(0, 4);
end.writeUInt16LE(0, 6);
end.writeUInt16LE(entries.length, 8);
end.writeUInt16LE(entries.length, 10);
end.writeUInt32LE(centralBuffer.byteLength, 12);
end.writeUInt32LE(offset, 16);
end.writeUInt16LE(0, 20);

const archive = Buffer.concat([...locals, centralBuffer, end]);
if (archive.byteLength > LIMITS.maxCompressedBytes) {
  console.error(`problem: archive is ${archive.byteLength} bytes, over the ${LIMITS.maxCompressedBytes} limit`);
  process.exit(1);
}

mkdirSync(outDir, { recursive: true });
const target = join(outDir, `dynamsoft-sdk-${version}-openai.zip`);
writeFileSync(target, archive);

console.log(`package: ${posix.join(outDir.split(sep).pop(), `dynamsoft-sdk-${version}-openai.zip`)}`);
console.log(`entries: ${entries.length}`);
console.log(`extracted bytes: ${extractedBytes}`);
console.log(`archive bytes: ${archive.byteLength}`);
console.log(`sha256: ${createHash("sha256").update(archive).digest("hex")}`);
console.log("manifest: skills-only (mcpServers stripped, no .mcp.json)");
