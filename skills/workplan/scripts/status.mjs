#!/usr/bin/env node
// A sit-rep's opening lines: how much is open, what still gates the next
// milestone, and which version every surface the project ships is running.
// Copy it to the repo's `scripts/status.mjs`, fill in SURFACES, and run
//
//   node scripts/status.mjs
//
// at the top of every sit-rep (templates/sitrep.md). It reads the plan files
// the skill sets up (plan/items.json, plan/gantt.json) and asks each surface
// for its version. It changes nothing.
//
// The gate is the next milestone's chart group: the group whose subtitle
// begins with that version and a colon ("0.6: ..."), found from the repo's
// current version (0.5.x gates 0.6.0). A project with no such group prints
// its open rows under way instead.

import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";

// ---------------------------------------------------------------- per project

// Where the repo's version lives, and how to read it.
const VERSION_FILE = "Cargo.toml"; // or "package.json"
const VERSION = /^version = "([^"]+)"/m; // or /"version":\s*"([^"]+)"/

// Every place the project's code runs besides main, each asked for the
// version it is on. A surface that lags main is flagged. Kinds:
//   { kind: "command", args: [...] }         a locally installed tool's --version
//   { kind: "url", url, pattern }            a deployed page; pattern's group 1 is the version
//   { kind: "json", url, field }             a health endpoint; field holds a git sha or version
//   { kind: "workflow", files: [...] }       the newest successful run of these GitHub workflows
// Drop the examples that don't apply.
const SURFACES = [
  { name: "local tools", kind: "command", args: ["mytool", "--version"] },
  { name: "work plan", kind: "url", url: "https://example.com/todo", pattern: /<b>(\d+\.\d+\.\d+)<\/b>/ },
  { name: "playground", kind: "workflow", files: ["playground.yml", "release.yml"] },
  { name: "bot", kind: "json", url: "https://example.com/bot/health", field: "deployed" },
];

// ---------------------------------------------------------------- reading

const read = (path) => JSON.parse(readFileSync(new URL(`../${path}`, import.meta.url), "utf8"));
const run = (command, args) => {
  try {
    return execFileSync(command, args, { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"], timeout: 30_000 }).trim();
  } catch {
    return null;
  }
};
const fetchText = async (url) => {
  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(15_000) });
    return response.ok ? await response.text() : null;
  } catch {
    return null;
  }
};
// A git sha as the release that made it, when its commit is `chore: release x.y.z`.
const releaseOf = (sha) => {
  const subject = run("git", ["log", "-1", "--format=%s", sha]) ?? "";
  return /release (\d+\.\d+\.\d+)/.exec(subject)?.[1] ?? run("git", ["log", "-1", "--format=%h %s", sha]) ?? sha;
};

const items = read("plan/items.json").items;
const gantt = read("plan/gantt.json");
const byIssue = new Map(items.map((item) => [item.issue, item]));
const repoVersion = VERSION.exec(readFileSync(new URL(`../${VERSION_FILE}`, import.meta.url), "utf8"))?.[1] ?? "unknown";

// ---------------------------------------------------------------- items

// A retired item was closed as not planned: it is not open.
const open = items.filter((item) => item.state === "open").length;
const retired = items.filter((item) => item.state === "retired").length;
console.log(`Items: ${open} open of ${items.length} (${((100 * open) / items.length).toFixed(1)}% open${retired ? `, ${retired} retired` : ""})`);
console.log("");

// ---------------------------------------------------------------- the gate

const [major, minor] = repoVersion.split(".").map(Number);
const next = `${major}.${minor + 1}`;
const milestone = gantt.groups.find((group) => group.subtitle?.startsWith(`${next}:`));
console.log(
  milestone
    ? `Gating ${next}.0 (${milestone.title}: ${milestone.subtitle.slice(next.length + 1).trim()})`
    : `Under way (no chart group's subtitle starts with "${next}:")`,
);
if (gantt.examples) console.log(`  examples running: ${gantt.examples.running} of ${gantt.examples.total} (${gantt.examples.note})`);
for (const group of gantt.groups) {
  if (milestone ? group !== milestone : false) continue;
  for (const row of group.rows) {
    if (row.state === "done" || (!milestone && row.state !== "now")) continue;
    const left = row.issues.filter((n) => byIssue.get(n)?.state === "open");
    if (!left.length) continue;
    console.log(`  ${row.name}: ${left.length} open (${row.state})`);
    for (const n of left.slice(0, 5)) console.log(`    #${n} ${byIssue.get(n).title.replace(/^T\d+: /, "").slice(0, 90)}`);
    if (left.length > 5) console.log(`    and ${left.length - 5} more`);
  }
}
console.log("");

// ---------------------------------------------------------------- surfaces

async function versionOf(surface) {
  switch (surface.kind) {
    case "command":
      return run(surface.args[0], surface.args.slice(1))?.split("\n")[0] ?? "not installed";
    case "url": {
      const text = await fetchText(surface.url);
      return text ? (surface.pattern.exec(text)?.[1] ?? "no version on the page") : "unreachable";
    }
    case "json": {
      const text = await fetchText(surface.url);
      const value = text ? JSON.parse(text)[surface.field] : null;
      return value ? releaseOf(value) : "unreachable";
    }
    case "workflow": {
      const built = [];
      for (const file of surface.files) {
        const runs = run("gh", ["run", "list", "--workflow", file, "--status", "success", "-L", "1", "--json", "headSha,createdAt"]);
        for (const entry of runs ? JSON.parse(runs) : []) built.push({ ...entry, file });
      }
      built.sort((a, b) => b.createdAt.localeCompare(a.createdAt));
      return built[0] ? `${releaseOf(built[0].headSha)} (${built[0].file}, ${built[0].createdAt.slice(0, 16).replace("T", " ")} UTC)` : "no successful run";
    }
    default:
      return "unknown kind";
  }
}

console.log("Versions");
console.log(`  ${"repo (main)".padEnd(14)}${repoVersion}`);
for (const surface of SURFACES) {
  const version = await versionOf(surface);
  const behind = /\d+\.\d+\.\d+/.exec(version)?.[0];
  const lag = behind && behind !== repoVersion ? "  <- lags main" : "";
  console.log(`  ${`${surface.name}:`.padEnd(14)}${version}${lag}`);
}
