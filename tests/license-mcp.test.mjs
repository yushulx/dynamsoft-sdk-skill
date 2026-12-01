import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { mkdirSync, rmdirSync, unlinkSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import test from "node:test";

const runner = resolve(import.meta.dirname, "../skills/dynamsoft-sdk/tools/with-trial-license.mjs");

test("get_trial_license supplies the SDK process without printing the MCP response", () => {
  const directory = join(import.meta.dirname, "trial-" + randomUUID());
  const cache = join(directory, "licenses.json");
  // A synthetic cache hit drives the real MCP server offline without using an account.
  const fixture = "MCP-TEST-" + randomUUID();
  mkdirSync(directory);
  try {
    writeFileSync(cache, JSON.stringify({
      "dbr:desktop": { licenseKey: fixture, expirationDate: "2099-12-31", product: "dbr", package: "desktop" },
    }));
    const args = ["--product", "dbr", "--edition", "desktop"];
    if (process.env.TEST_DYNAMSOFT_MCP_DIR) args.push("--mcp-dir", process.env.TEST_DYNAMSOFT_MCP_DIR);
    function run(extra) {
      const result = spawnSync(process.execPath, [runner, ...args, ...extra], {
        encoding: "utf8", timeout: 20000,
        env: { ...process.env, DYNAMSOFT_LICENSE_HOME: directory, DYNAMSOFT_LICENSE_KEY: "original" },
      });
      assert.ifError(result.error);
      assert.ok(!(result.stdout + result.stderr).includes(fixture));
      return result;
    }
    const ready = run([]);
    assert.equal(ready.status, 0, ready.stderr);
    assert.match(ready.stdout, /license ready/);
    for (const name of ["DYNAMSOFT_LICENSE_KEY", "VITE_DYNAMSOFT_LICENSE_KEY"]) {
      const child = run(["--env", name, "--", process.execPath, "-e",
        `process.exit(process.env[${JSON.stringify(name)}] === ${JSON.stringify(fixture)} ? 17 : 19)`]);
      assert.equal(child.status, 17, child.stderr);
    }
    assert.equal(run(["--env", "PATH"]).status, 2);
    assert.equal(run(["--", "missing-license-test-executable"]).status, 1);
  } finally {
    unlinkSync(cache);
    rmdirSync(directory);
  }
});
