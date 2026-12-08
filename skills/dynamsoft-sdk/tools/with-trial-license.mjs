#!/usr/bin/env node
// Keep the credential-bearing MCP response inside this process.
import { spawn } from "node:child_process";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { delimiter, dirname, join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { parseArgs } from "node:util";

const usage = "node with-trial-license.mjs --product dbr --edition desktop [--mcp-dir PATH] [--env NAME] [-- PROGRAM ARG ...]";
const settings = new Set([
  "DYNAMSOFT_LICENSE_KEY", "VITE_DYNAMSOFT_LICENSE_KEY",
  "NEXT_PUBLIC_DYNAMSOFT_LICENSE_KEY", "ORG_GRADLE_PROJECT_DYNAMSOFT_LICENSE_KEY",
]);

const MCP_PACKAGE = "simple-dynamsoft-mcp";

function findPackage(directory) {
  if (directory) return join(resolve(directory), "package.json");
  const local = createRequire(join(process.cwd(), "package.json"));
  // npm exec adds its temporary package's node_modules/.bin to PATH.
  const roots = (process.env.PATH || "").split(delimiter)
    .filter(path => /[\\/]node_modules[\\/]\.bin[\\/]?$/.test(path))
    .map(path => dirname(dirname(path)));
  return local.resolve(`${MCP_PACKAGE}/package.json`, { paths: [...roots, process.cwd()] });
}

async function obtainLicense(manifest, product, edition, statusOnly) {
  const pkg = JSON.parse(readFileSync(manifest, "utf8"));
  if (pkg.name !== MCP_PACKAGE) throw new Error();
  const fromServer = createRequire(manifest);
  const sdkModule = name => import(pathToFileURL(fromServer.resolve("@modelcontextprotocol/sdk/client/" + name)).href);
  const { Client } = await sdkModule("index.js");
  const { StdioClientTransport } = await sdkModule("stdio.js");
  const client = new Client({ name: "dynamsoft-sdk-skill", version: "1.0.0" });
  const transport = new StdioClientTransport({
    command: process.execPath,
    args: [resolve(dirname(manifest), pkg.bin[MCP_PACKAGE])],
    stderr: "ignore",
    env: Object.fromEntries(Object.entries(process.env).filter(([key]) =>
      /^(PATH|HOME|USERPROFILE|HOMEDRIVE|HOMEPATH|APPDATA|LOCALAPPDATA|SYSTEMROOT|TEMP|TMP|TMPDIR|DISPLAY|WAYLAND_DISPLAY|XDG_RUNTIME_DIR|DBUS_SESSION_BUS_ADDRESS|CHROME_PATH|DYNAMSOFT_BROWSER_PATH|DYNAMSOFT_BROWSER_PROFILE|DYNAMSOFT_LICENSE_HOME)$/i.test(key))),
  });
  try {
    await client.connect(transport);
    let tool = "get_trial_license";
    if (statusOnly && (await client.listTools()).tools.some(item => item.name === "prepare_trial_license")) {
      tool = "prepare_trial_license";
    }
    for (let attempt = 0; attempt < 2; attempt++) {
      const response = await client.callTool({
        name: tool,
        arguments: { product, package: edition, wait_ms: 120000 },
      }, undefined, { timeout: 150000 });
      if (response.isError) throw new Error();
      const reply = JSON.parse(response.content[0].text);
      if (reply.status === "ok" && statusOnly) return true;
      if (reply.status === "ok" && typeof reply.licenseKey === "string" && reply.licenseKey.length) {
        return reply.licenseKey;
      }
      if (reply.status !== "login_required" || attempt > 0) {
        const status = ["login_required", "email_sent", "unavailable"].includes(reply.status) ? reply.status : "unavailable";
        process.stderr.write("Dynamsoft trial status: " + status + "\n");
        return null;
      }
      process.stderr.write("Complete the Dynamsoft sign-in in your browser. Waiting for the same session.\n");
    }
  } finally {
    await client.close();
  }
}

async function main() {
  const args = process.argv.slice(2);
  const separator = args.indexOf("--");
  const command = separator < 0 ? [] : args.slice(separator + 1);
  const { values } = parseArgs({
    args: separator < 0 ? args : args.slice(0, separator),
    options: {
      help: { type: "boolean" }, product: { type: "string" }, edition: { type: "string" },
      "mcp-dir": { type: "string" }, env: { type: "string", default: "DYNAMSOFT_LICENSE_KEY" },
    },
  });
  if (values.help) { console.log(usage); return 0; }
  if (!values.product || !values.edition || !settings.has(values.env) || (separator >= 0 && !command.length)) {
    console.error(usage);
    return 2;
  }
  let manifest;
  try {
    manifest = findPackage(values["mcp-dir"]);
  } catch {
    console.error(`Install ${MCP_PACKAGE} or pass --mcp-dir for an existing checkout.`);
    return 2;
  }
  const key = await obtainLicense(manifest, values.product, values.edition, !command.length);
  if (!key) return 1;
  if (!command.length) { console.log("Dynamsoft trial license ready."); return 0; }
  const child = spawn(command[0], command.slice(1), {
    env: { ...process.env, [values.env]: key }, stdio: "inherit", shell: false,
  });
  return new Promise((done, reject) => {
    child.once("error", reject);
    child.once("exit", code => done(code ?? 1));
  });
}

try {
  process.exitCode = await main();
} catch {
  // MCP exceptions and portal diagnostics may contain credentials.
  console.error("Could not complete the trial-license command. Check the MCP installation, product, edition and application command.");
  process.exitCode = 1;
}
