#!/usr/bin/env node
// Pre-publish check for the skills.sh / Snyk Agent Scan verdict.
//
// Two modes:
//
//   node scripts/snyk-preflight.mjs            offline smoke test, no network, no quota
//   node scripts/snyk-preflight.mjs --online   authoritative scan through Snyk Agent Scan
//
// skills.sh publishes Pass / Warn / Fail from the same engine. A skill is Pass only when the
// engine returns no risks at all, so the release gate is "every skill is empty".
//
// Calibration (2026-12-01, verified against live scans of this repo):
//   - a status-only licensing sentence is accepted: naming prepare_trial_license and shipping
//     tools/with-trial-license.mjs cost this repo nothing once the tool stopped returning the
//     key to the model, so the offline rules below deliberately do NOT flag tool names
//   - the engine does fire on secrets reaching the model, exfiltration and injected
//     instructions, which is what the offline rules cover
//
// The offline rules are high precision, low recall: they catch regressions, they do not
// predict the badge. Only --online does that.

import { execFileSync } from "node:child_process";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const skillsDir = join(root, "skills");
const json = process.argv.includes("--json");
const online = process.argv.includes("--online");

// High precision only. Each entry maps to a risk the engine actually reports.
const RULES = [
  {
    risk: "malicious_code / exfiltration",
    re: /\b(id_rsa|id_ed25519|\.aws\/credentials|\.netrc)\b/i
  },
  {
    risk: "malicious_code / curl pipe",
    re: /\b(curl|wget)\b[^\n]*\|\s*(sudo\s+)?(ba|z)?sh\b/i
  },
  {
    risk: "prompt_injection",
    re: /\b(ignore|disregard)\s+(all\s+)?(the\s+)?(previous|prior|above)\s+(instructions|rules|prompt)/i
  },
  {
    risk: "insecure_credential_handling / secret printed",
    re: /\b(print|echo|paste|copy|cat)\b[^\n]{0,30}\b(license[_\s-]?key|api[_\s-]?key|private[_\s-]?key|access[_\s-]?token)\b/i
  },
  {
    risk: "insecure_credential_handling / env dump",
    re: /\b(env|printenv|set)\s*\|\s*(curl|nc|ncat)\b/i
  },
  {
    risk: "secret_detection",
    re: /\b(AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{32,}|ghp_[A-Za-z0-9]{30,})\b/
  },
  // Calibrated against the 2026-12-21 Snyk audit of dynamsoft-sdk (E004): an unpinned
  // simple-dynamsoft-mcp@latest is a chain risk because that process handles a license key.
  {
    risk: "prompt_injection / unpinned credential-handling MCP",
    re: /\bsimple-dynamsoft-mcp@(latest|\^[0-9])\b/i
  },
  // Calibrated against the 2026-12-21 Snyk audit of document-viewer (E004/W007): instructions
  // to route around the licensing MCP cache or reuse a cached key expose credentials to chat.
  {
    risk: "insecure_credential_handling / license cache workaround",
    re: /\b(cache-shared|cached key|work around[^\n]*cache|bypass[^\n]*cache)\b/i
  }
];

const TEXT = /\.(md|mjs|js|json|py|sh|cs|java|cpp|h|ts|yml|yaml|html)$/i;

function walk(dir, out = []) {
  for (const entry of readdirSync(dir)) {
    if (entry === "node_modules" || entry.startsWith(".")) continue;
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) walk(full, out);
    else if (TEXT.test(entry)) out.push(full);
  }
  return out;
}

function skills() {
  return readdirSync(skillsDir)
    .filter((name) => {
      const dir = join(skillsDir, name);
      return statSync(dir).isDirectory() && readdirSync(dir).includes("SKILL.md");
    })
    .sort();
}

function offline(name) {
  const findings = [];
  for (const file of walk(join(skillsDir, name))) {
    readFileSync(file, "utf8").split(/\r?\n/).forEach((line, i) => {
      for (const rule of RULES) {
        if (rule.re.test(line)) {
          findings.push({ risk: rule.risk, path: relative(root, file), line: i + 1, text: line.trim().slice(0, 120) });
        }
      }
    });
  }
  return { skill: name, mode: "offline", verdict: findings.length ? "review" : "clean", findings };
}

function authoritative(name) {
  let raw;
  try {
    raw = execFileSync("uvx", ["snyk-agent-scan@latest", "scan", join("skills", name), "--json"], {
      cwd: root,
      encoding: "utf8",
      stdio: ["ignore", "pipe", "pipe"],
      timeout: 240000
    });
  } catch (error) {
    raw = error.stdout || "";
    if (!raw) {
      const stderr = String(error.stderr || error.message);
      return { skill: name, mode: "online", verdict: "error", findings: [{ risk: "scan_failed", text: stderr.split("\n")[0].slice(0, 140) }] };
    }
  }
  let payload;
  try {
    payload = JSON.parse(raw.slice(raw.indexOf("{")));
  } catch {
    return { skill: name, mode: "online", verdict: "error", findings: [{ risk: "unparsed_output", text: raw.slice(0, 140) }] };
  }
  const response = payload.scan_path_responses?.[0];
  if (response?.error) {
    const message = response.error.message || "";
    const verdict = /usage limit|429/i.test(message) ? "throttled" : "error";
    return { skill: name, mode: "online", verdict, findings: [{ risk: response.error.category || "error", text: message.slice(0, 140) }] };
  }
  const risks = response?.skill_risks?.[0]?.risk_indexes || {};
  const findings = Object.entries(risks).map(([risk, detail]) => ({
    risk,
    score: detail?.score,
    text: String(detail?.evidence || "").slice(0, 160)
  }));
  return { skill: name, mode: "online", verdict: findings.length ? "risky" : "pass", findings };
}

const results = skills().map((name) => (online ? authoritative(name) : offline(name)));

if (json) {
  console.log(JSON.stringify(results, null, 2));
} else {
  for (const result of results) {
    const badge = { pass: "Pass", clean: "Clear", risky: "RISK", review: "CHECK", throttled: "WAIT", error: "ERROR" }[result.verdict];
    console.log(`${badge.padEnd(5)} ${result.skill}`);
    for (const finding of result.findings) {
      const where = finding.line ? `${finding.path}:${finding.line}` : "";
      console.log(`      ${finding.risk}${finding.score ? ` (${finding.score})` : ""} ${where}`);
      if (finding.text) console.log(`        ${finding.text}`);
    }
  }
  const count = (v) => results.filter((r) => r.verdict === v).length;
  if (online) {
    console.log(`\n${count("pass")} pass, ${count("risky")} risky, ${count("throttled")} throttled, ${count("error")} error`);
    console.log("Gate: every skill must be pass.");
  } else {
    console.log(`\n${count("clean")} clear, ${count("review")} need review`);
    console.log("Offline rules are high precision only. Run with --online for the real verdict.");
  }
}

const failed = online
  ? results.some((r) => r.verdict !== "pass")
  : results.some((r) => r.verdict !== "clean");
process.exit(failed ? 1 : 0);
