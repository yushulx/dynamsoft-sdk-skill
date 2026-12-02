import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const cli = join(root, "skills", "gs1-parse", "tools", "codepool-gs1.mjs");
const fixturePath = join(root, "skills", "gs1-parse", "fixtures", "gs1-datamatrix.json");
const fixture = JSON.parse(readFileSync(fixturePath, "utf8")).fixtures[0];

function assertFixture(output) {
  assert.equal(output.schema_version, 1);
  assert.equal(output.tool, "codepool-gs1");
  assert.equal(output.ok, true);
  assert.equal(output.summary.gtin, fixture.expected.gtin);
  assert.equal(output.summary.gtin_verified, true);
  assert.equal(output.summary.expiry, fixture.expected.expiration);
  assert.equal(output.summary.batch, fixture.expected.batch);
  assert.equal(output.summary.serial, fixture.expected.serial);
  assert.equal(output.summary.warnings.length, 0);
  assert.equal(output.summary.errors.length, 0);
  assert.equal(output.result.count, 4);
  assert.match(output.summary.digital_link, /^https:\/\/id\.gs1\.org\/01\//);
}

test("fixture file produces the published GS1 result", () => {
  const stdout = execFileSync(process.execPath, [cli, "--fixture", fixturePath, "--pretty"], {
    encoding: "utf8"
  });
  assertFixture(JSON.parse(stdout));
});

test("stdin produces the same result", () => {
  const child = spawnSync(process.execPath, [cli, "--format", fixture.format], {
    input: fixture.input.value,
    encoding: "utf8"
  });
  assert.equal(child.status, 0, child.stderr);
  assertFixture(JSON.parse(child.stdout));
});
