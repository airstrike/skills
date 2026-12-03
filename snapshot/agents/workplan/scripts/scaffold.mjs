#!/usr/bin/env node
// Scaffolds the work plan into a repository: plan/ (the engine, its schemas
// and empty data), the local decision log and its code, the TODO file and the
// change directory. It never overwrites a file, never edits CLAUDE.md,
// AGENTS.md or .gitignore, and never writes to GitHub.
//
//   node scaffold.mjs <repo-dir> [options]
//   node scaffold.mjs <repo-dir> --detect      print what exists and stop
//   node scaffold.mjs <repo-dir> --upgrade     replace plan.mjs, bump-cargo.mjs and the schemas only
//
// Options:
//   --repo owner/name          the GitHub repository (default: the origin remote)
//   --codex <dir>              the local, untracked folder (default .Codex)
//   --changes <dir>            the change-file folder (default target/plan/changes)
//   --no-todo                  keep no local TODO file; items.json and the issues are the record
//   --no-decisions             keep no decision log
//   --no-chart                 keep no chart
//   --no-project               use no GitHub Project
//   --org                      the Project's owner is an organization
//   --project-number <n>       adopt an existing Project instead of creating one at setup
//   --site <path>              also write the chart's site data to this JSON file
//   --changelog import         import an existing CHANGELOG.md (best effort; review the diff)
//   --changelog <file>         generate the changelog at <file> instead of CHANGELOG.md
//   --offline                  skip every gh call during detection
import { execFileSync } from "node:child_process";
import { copyFileSync, cpSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const SKILL = dirname(dirname(fileURLToPath(import.meta.url)));
const ASSETS = join(SKILL, "assets");

function parseArgs(argv) {
  const opts = { dir: null, flags: new Set() };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (["--repo", "--codex", "--changes", "--site", "--changelog", "--project-number"].includes(a)) opts[a.slice(2)] = argv[++i];
    else if (a.startsWith("--")) opts.flags.add(a.slice(2));
    else opts.dir = resolve(a);
  }
  if (!opts.dir) throw new Error("usage: node scaffold.mjs <repo-dir> [options]; see the file's header");
  return opts;
}

const run = (cmd, args, cwd) => {
  try {
    return execFileSync(cmd, args, { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }).trim();
  } catch {
    return null;
  }
};

function tomlVersion(text) {
  let section = null;
  const found = {};
  for (const line of text.split("\n")) {
    const header = /^\s*\[([^\]]+)\]\s*$/.exec(line);
    if (header) { section = header[1].trim(); continue; }
    const v = /^\s*version\s*=\s*"([^"]+)"/.exec(line);
    if (v && section && !(section in found)) found[section] = v[1];
  }
  return found.package ?? found["workspace.package"] ?? null;
}

// What the repository has already.
function detect(dir, opts) {
  const has = (p) => existsSync(join(dir, p));
  const top = run("git", ["rev-parse", "--show-toplevel"], dir);
  const remote = run("git", ["remote", "get-url", "origin"], dir);
  const repo = opts.repo ?? (remote && /github\.com[:/]([^/]+\/[^/]+?)(?:\.git)?$/.exec(remote)?.[1]) ?? null;
  let version = { source: null, bump: null, current: null };
  if (has("Cargo.toml")) {
    const v = tomlVersion(readFileSync(join(dir, "Cargo.toml"), "utf8"));
    if (v) version = { source: "Cargo.toml", bump: "node plan/bump-cargo.mjs {version}", current: v };
  } else if (has("package.json")) {
    const v = JSON.parse(readFileSync(join(dir, "package.json"), "utf8")).version;
    if (v) version = { source: "package.json", bump: "npm version {version} --no-git-tag-version --allow-same-version", current: v };
  } else if (has("VERSION")) {
    version = { source: "VERSION", bump: "printf '%s\\n' {version} > VERSION", current: readFileSync(join(dir, "VERSION"), "utf8").trim() };
  }
  const codex = opts.codex ?? ".Codex";
  let projects = null, issues = null;
  if (repo && !opts.flags.has("offline")) {
    const owner = repo.split("/")[0];
    const list = run("gh", ["project", "list", "--owner", owner, "--format", "json", "--limit", "100"], dir);
    projects = list ? JSON.parse(list).projects.map((p) => ({ number: p.number, title: p.title })) : null;
    const count = run("gh", ["api", `repos/${repo}/issues?state=open&per_page=100`, "--jq", "[.[] | select(.pull_request == null)] | length"], dir);
    issues = count == null ? null : +count;
  }
  return {
    git: Boolean(top),
    top,
    repo,
    version,
    plan: has("plan/plan.mjs"),
    planDir: has("plan"),
    changelog: has("CHANGELOG.md"),
    decisions: has(join(codex, "DECISIONS.md")),
    decisionCode: has(join(codex, "DECISION_CODE.md")),
    todo: has(join(codex, "TODO.md")),
    claude: has("CLAUDE.md"),
    agents: has("AGENTS.md"),
    guides: ["guides", "docs/guides", "STYLE.md", "CONTRIBUTING.md"].filter(has),
    codex,
    projects,
    openIssues: issues,
  };
}

const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
function format(value, indent = "") {
  const inner = indent + "  ";
  if (Array.isArray(value)) {
    if (value.length && value.every(isObj)) return `[\n${value.map((v) => inner + format(v, inner)).join(",\n")}\n${indent}]`;
    return JSON.stringify(value);
  }
  if (isObj(value)) {
    const nested = Object.values(value).some((v) => Array.isArray(v) && v.some(isObj)) || (indent.length <= 2 && JSON.stringify(value).length > 120);
    if (!nested) return JSON.stringify(value);
    return `{\n${Object.entries(value).map(([k, v]) => `${inner}${JSON.stringify(k)}: ${format(v, inner)}`).join(",\n")}\n${indent}}`;
  }
  return JSON.stringify(value);
}

const written = [];
function write(dir, path, text) {
  const full = join(dir, path);
  if (existsSync(full)) {
    console.log(`keep: ${path} exists`);
    return;
  }
  mkdirSync(dirname(full), { recursive: true });
  writeFileSync(full, text);
  written.push(path);
}

const nextPatch = (v) => {
  const [a, b, p] = v.split(".").map(Number);
  return `${a}.${b}.${p + 1}`;
};

// A best-effort import of a Markdown changelog: each "## x.y.z" heading is a
// release, each top-level bullet under it an entry with no issues. Subheadings
// ("### Fixed") become a prefix of their entries.
function importChangelog(text) {
  const releases = [];
  let current = null, group = null, last = null;
  for (const line of text.split("\n")) {
    const h = /^##\s+\[?v?(\d+\.\d+\.\d+)\]?(?:\s*[-–(]\s*(\d{4}-\d{2}-\d{2})\)?)?/.exec(line);
    if (h) {
      current = { version: h[1], date: h[2] ?? "1970-01-01", entries: [] };
      releases.push(current);
      group = last = null;
      continue;
    }
    if (/^##\s/.test(line)) { current = null; continue; }
    if (!current) continue;
    const sub = /^###\s+(.+)$/.exec(line);
    if (sub) { group = sub[1].trim(); continue; }
    const bullet = /^[-*]\s+(.+)$/.exec(line);
    if (bullet) {
      last = { text: group ? `${group}: ${bullet[1].trim()}` : bullet[1].trim(), issues: [] };
      current.entries.push(last);
    } else if (last && /^\s{2,}\S/.test(line)) last.text += ` ${line.trim()}`;
  }
  return releases.filter((r) => r.entries.length);
}

function decisionCodeFrom(log) {
  const rows = [...log.matchAll(/^## (D\d+)\s*[—–-]?\s*(.*)$/gm)].map((m) => `| ${m[1]} | ${m[2].replace(/\|/g, "\\|").trim()} | active | See the entry. |`);
  const latest = [...log.matchAll(/^## (D\d+)/gm)].at(-1)?.[1] ?? "none";
  return [rows, latest];
}

function scaffold(opts) {
  const dir = opts.dir;
  const found = detect(dir, opts);
  if (!found.git) throw new Error(`${dir} is not a git repository`);
  if (opts.flags.has("upgrade")) {
    if (!found.plan) throw new Error("no plan/plan.mjs to upgrade; scaffold first");
    copyFileSync(join(ASSETS, "plan/plan.mjs"), join(dir, "plan/plan.mjs"));
    copyFileSync(join(ASSETS, "plan/plan.test.mjs"), join(dir, "plan/plan.test.mjs"));
    if (existsSync(join(dir, "plan/bump-cargo.mjs")) || found.version.source === "Cargo.toml") copyFileSync(join(ASSETS, "plan/bump-cargo.mjs"), join(dir, "plan/bump-cargo.mjs"));
    cpSync(join(ASSETS, "plan/schema"), join(dir, "plan/schema"), { recursive: true });
    console.log("upgraded plan/plan.mjs, plan/plan.test.mjs and plan/schema/; the data files are unchanged. Run `node plan/plan.mjs check`.");
    return;
  }
  if (found.planDir) throw new Error("plan/ exists already; use --upgrade to replace only the engine");
  if (!found.repo) throw new Error("no GitHub repository found; pass --repo owner/name");
  if (found.changelog && !opts.changelog) {
    throw new Error("CHANGELOG.md exists. Pass --changelog import to import it (best effort, review the diff), or --changelog <other file> to generate the plan's changelog elsewhere");
  }
  const codex = found.codex;
  const todo = !opts.flags.has("no-todo");
  const decisions = !opts.flags.has("no-decisions");
  const chart = !opts.flags.has("no-chart");
  const changes = opts.changes ?? (found.version.source === "Cargo.toml" ? "target/plan/changes" : ".plan/changes");
  const changelogPath = opts.changelog && opts.changelog !== "import" ? opts.changelog : "CHANGELOG.md";
  const [owner, name] = found.repo.split("/");
  const version = found.version.current ?? "0.0.0";

  // The engine.
  mkdirSync(join(dir, "plan"), { recursive: true });
  for (const f of ["plan.mjs", "plan.test.mjs"]) copyFileSync(join(ASSETS, "plan", f), join(dir, "plan", f));
  if (found.version.source === "Cargo.toml") copyFileSync(join(ASSETS, "plan/bump-cargo.mjs"), join(dir, "plan/bump-cargo.mjs"));
  cpSync(join(ASSETS, "plan/schema"), join(dir, "plan/schema"), { recursive: true });
  written.push("plan/plan.mjs", "plan/plan.test.mjs", "plan/schema/");

  const categories = { Bugs: "bug", Features: "feature", Health: "health" };
  const project = {
    $schema: "schema/project.schema.json",
    repo: found.repo,
    project: opts.flags.has("no-project") ? null : {
      owner,
      ...(opts.flags.has("org") ? { ownerType: "organization" } : {}),
      title: `${name} work plan`,
      description: "Every open item as an issue.",
      ...(opts["project-number"] ? { number: +opts["project-number"] } : {}),
    },
    labels: [
      { name: "bug", color: "d73a4a", description: "Something works differently from how it should" },
      { name: "feature", color: "a2eeef", description: "New behaviour" },
      { name: "health", color: "c2e0c6", description: "Tests, tooling and the build" },
    ],
    categories,
    keywords: [],
    milestones: "minor",
    version: { source: found.version.source, bump: found.version.bump },
    paths: { todo: todo ? `${codex}/TODO.md` : null, changelog: changelogPath, site: opts.site ?? null, changes },
    decisions: decisions ? { log: `${codex}/DECISIONS.md`, code: `${codex}/DECISION_CODE.md`, publish: null } : null,
    chart,
    forbidden: [],
  };
  write(dir, "plan/project.json", format(project) + "\n");
  write(dir, "plan/items.json", format({ $schema: "schema/items.schema.json", items: [] }) + "\n");
  write(dir, "plan/gantt.json", format({
    $schema: "schema/gantt.schema.json",
    updated: new Date().toLocaleDateString("sv-SE"),
    version,
    groups: chart ? [{ id: "now", title: "Now", subtitle: "Work under way", open: true, rows: [] }] : [],
  }) + "\n");
  const imported = opts.changelog === "import" && found.changelog ? importChangelog(readFileSync(join(dir, "CHANGELOG.md"), "utf8")) : [];
  if (imported.length && found.version.source && imported[0].version !== version) {
    console.log(`note: the changelog's latest release is ${imported[0].version}, but ${found.version.source} says ${version}; check will report it until they agree`);
  }
  write(dir, "plan/changelog.json", format({
    $schema: "schema/changelog.schema.json",
    intro: ["Each release lists what changed for users and the issues it ships."],
    tracked_from: nextPatch(imported[0]?.version ?? version),
    unreleased: { notes: [], entries: [] },
    releases: imported,
  }) + "\n");

  // The local records. They live in the main checkout, untracked.
  const main = dirname(run("git", ["rev-parse", "--path-format=absolute", "--git-common-dir"], dir));
  if (todo) {
    const sections = Object.keys(categories).map((c) => `## ${c}\n`).join("\n");
    const head = readFileSync(join(ASSETS, "codex/TODO.md"), "utf8");
    write(main, `${codex}/TODO.md`, `${head.trimEnd()}\n\n${sections}`);
  }
  if (decisions) {
    const logPath = join(main, codex, "DECISIONS.md");
    if (!existsSync(logPath)) write(main, `${codex}/DECISIONS.md`, readFileSync(join(ASSETS, "codex/DECISIONS.md"), "utf8"));
    const codePath = join(main, codex, "DECISION_CODE.md");
    if (!existsSync(codePath)) {
      const [rows, latest] = decisionCodeFrom(readFileSync(logPath, "utf8"));
      const template = readFileSync(join(ASSETS, "codex/DECISION_CODE.md"), "utf8");
      write(main, `${codex}/DECISION_CODE.md`, template.replace("{{CURRENT}}", latest).replace("{{ROWS}}", rows.join("\n")).replace(/\n{3,}/g, "\n\n"));
    }
  }
  mkdirSync(join(dir, changes), { recursive: true });

  // The first render writes CHANGELOG.md (and the site data) from the records.
  execFileSync("node", ["plan/plan.mjs", "render"], { cwd: dir, stdio: "inherit" });

  console.log(`\nwrote: ${written.join(", ")}`);
  const ignored = (p) => run("git", ["check-ignore", "-q", p], dir) !== null;
  const unignored = [codex + "/", changes + "/"].filter((p) => !ignored(p));
  if (unignored.length) console.log(`\nadd to .gitignore: ${unignored.join(" ")}`);
  console.log(`
next:
  1. Edit plan/project.json: the labels, the categories (and the TODO file's headings to match), keywords and forbidden words.
  2. Run \`node plan/plan.mjs check --offline\`. It must report no drift.
  3. When GitHub should hold the issues: \`node plan/plan.mjs setup\` creates the labels and the Project, then \`node plan/plan.mjs check\`.
  4. Paste the suggested CLAUDE.md section (templates/claude-section.md) into CLAUDE.md or AGENTS.md yourself.`);
}

function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.flags.has("detect")) {
    console.log(JSON.stringify(detect(opts.dir, opts), null, 2));
    return;
  }
  scaffold(opts);
}

try {
  main();
} catch (error) {
  console.error(`scaffold: ${error.message}`);
  process.exitCode = 1;
}
