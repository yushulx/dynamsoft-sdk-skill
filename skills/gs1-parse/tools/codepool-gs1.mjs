#!/usr/bin/env node
/*
 * codepool-gs1 — deterministic GS1 element-string parser for local agent use.
 *
 * Input is text, not an image. It validates application identifiers and check
 * digits; it does not prove that a product, label or barcode is authentic.
 */
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const require = createRequire(import.meta.url);
const GS1 = require("./gs1-parser.js");

const args = process.argv.slice(2);

function take(flag) {
  const index = args.indexOf(flag);
  if (index === -1) return null;
  const value = args[index + 1];
  if (!value || value.startsWith("--")) {
    throw new Error(`${flag} requires a value`);
  }
  args.splice(index, 2);
  return value;
}

function usage() {
  return `Usage:
  codepool-gs1 --input "<GS1 element string>" [--format "GS1 DataMatrix"] [--pretty]
  codepool-gs1 --fixture ./fixture.json [--pretty]
  echo "<GS1 element string>" | codepool-gs1

The output is JSON. Exit code is 1 when the parser reports errors.
`;
}

async function readStdin() {
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  return Buffer.concat(chunks).toString("utf8").trim();
}

async function main() {
  if (args.includes("--help") || args.includes("-h")) {
    process.stdout.write(usage());
    return;
  }

  const fixturePath = take("--fixture");
  const formatArg = take("--format");
  const inputArg = take("--input");
  const pretty = args.includes("--pretty");

  let input = inputArg;
  let format = formatArg;

  if (fixturePath) {
    const payload = JSON.parse(readFileSync(resolve(fixturePath), "utf8"));
    const fixture = Array.isArray(payload.fixtures) ? payload.fixtures[0] : payload;
    if (!fixture) throw new Error("fixture file has no fixtures");
    input = fixture.input?.value ?? fixture.input;
    format = format || fixture.format || fixture.input?.format;
  }

  if (!input && !process.stdin.isTTY) input = await readStdin();

  if (!input) {
    process.stderr.write(usage());
    process.exitCode = 2;
    return;
  }

  format = format || "GS1 DataMatrix";
  const result = GS1.parse(input, { format });
  const byAi = Object.fromEntries(result.elements.map((element) => [element.ai, element]));
  const gtin = byAi["01"] || byAi["02"] || null;

  const output = {
    schema_version: 1,
    tool: "codepool-gs1",
    input: { value: input, format },
    ok: result.errors.length === 0,
    summary: {
      gtin: gtin?.value ?? null,
      gtin_verified: Boolean(gtin?.verified),
      expiry: byAi["17"]?.display ?? null,
      batch: byAi["10"]?.value ?? null,
      serial: byAi["21"]?.value ?? null,
      hri: result.hri,
      digital_link: result.digitalLink,
      warnings: result.warnings,
      errors: result.errors
    },
    result
  };

  process.stdout.write(JSON.stringify(output, null, pretty ? 2 : 0) + "\n");
  if (result.errors.length) process.exitCode = 1;
}

main().catch((error) => {
  process.stderr.write(`${error.message}\n`);
  process.exitCode = 1;
});
