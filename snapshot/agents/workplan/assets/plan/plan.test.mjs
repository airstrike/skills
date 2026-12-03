// node --test plan/plan.test.mjs
import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { changelogMarkdown, doneCommits, format, issueRefs, issueState, milestoneOf, parseTodo, publicText, sentences, shortTitle, siteData, tomlVersion, validate } from "./plan.mjs";

const PLAN = dirname(fileURLToPath(import.meta.url));
const schema = (name) => JSON.parse(readFileSync(join(PLAN, "schema", `${name}.schema.json`)));

test("an item keeps its continuation lines and its issue suffix", () => {
  const { items, sections } = parseTodo([
    "## Bugs",
    "",
    "- [ ] **T034** Saving stops after T013:",
    "  - the form loses its last field.",
    "  (D8) (#34)",
    "- [x] **T038** Done in `1311da14b` (D9). The clock has no binding. (#38)",
  ].join("\n"));
  assert.deepEqual(items.get("T034"), {
    t: "T034", done: false, category: "Bugs", start: 2, end: 4, issue: 34,
    text: "Saving stops after T013:\n  - the form loses its last field.\n  (D8)",
  });
  assert.equal(items.get("T038").done, true);
  assert.deepEqual(doneCommits(items.get("T038").text), ["1311da14b"]);
  assert.equal(sections.get("Bugs").end, 5);
});

test("sentences end outside backticks and parentheses; titles drop a leading Done and keep to 100 characters", () => {
  assert.deepEqual(sentences("A `x.y()` call. Then (D5.2) more."), ["A `x.y()` call.", "Then (D5.2) more."]);
  assert.equal(shortTitle("Done in `607e319ab` (D6). A panic printed the wrong text. More."), "A panic printed the wrong text");
  assert.ok(shortTitle("word ".repeat(40)).endsWith("…"));
  assert.ok(shortTitle("word ".repeat(40)).length <= 100);
});

test("public text loses local paths and refuses secrets and forbidden words", () => {
  assert.equal(publicText("a folder (`/Users/someone/projects/thing-home`)", { forbidden: [] }), "a folder (`../thing-home`)");
  assert.throws(() => publicText("the oldname crate", { forbidden: ["oldname"] }), /forbidden/);
  assert.throws(() => publicText(`token ghp_${"a".repeat(30)}`, { forbidden: [] }), /secret/);
});

test("a change picks its schema by op, and names a real issue or \"new\"", () => {
  const change = schema("change");
  const ok = { changes: [{ op: "close", t: "T001", issue: 1, commit: "607e319ab" }, { op: "add", issue: "new", category: "Bugs", text: "x" }] };
  assert.deepEqual(validate(change, ok, change), []);
  const bad = { changes: [{ op: "close", t: "T001", issue: "new", commit: "607e319ab" }, { op: "shout" }, { op: "add", issue: "soon" }] };
  const errors = validate(change, bad, change);
  assert.ok(errors.some((e) => e.startsWith("$.changes[0].issue")), errors.join("\n"));
  assert.ok(errors.some((e) => e.startsWith("$.changes[1].op: expected one of")), errors.join("\n"));
  assert.ok(errors.some((e) => e.startsWith("$.changes[2].issue")), errors.join("\n"));
  const long = { changes: [{ op: "add", issue: "new", category: "Bugs", text: "x", title: "t".repeat(121) }] };
  assert.ok(validate(change, long, change).some((e) => e.includes("longer than 120")));
});

test("issue states, milestones and manifest versions", () => {
  assert.equal(issueState({ state: "open", state_reason: null }), "open");
  assert.equal(issueState({ state: "closed", state_reason: "completed" }), "closed");
  assert.equal(issueState({ state: "closed", state_reason: "not_planned" }), "retired");
  assert.equal(milestoneOf("0.3.12"), "0.3");
  assert.equal(milestoneOf("1.4.2", "major"), "1");
  assert.equal(milestoneOf("1.4.2", "none"), null);
  assert.equal(tomlVersion('[workspace]\nmembers = ["a"]\n\n[workspace.package]\nversion = "0.2.0"\n'), "0.2.0");
  assert.equal(tomlVersion('[package]\nname = "a"\nauthors = ["x"]\nversion = "1.0.3"\n'), "1.0.3");
});

test("the changelog renders entries with their issues", () => {
  const md = changelogMarkdown({
    intro: ["Intro."],
    tracked_from: "0.3.12",
    unreleased: { notes: ["Aim."], entries: [{ text: "Shipped.", issues: [312, 338], refs: [344] }] },
    releases: [{ version: "0.3.11", date: "2026-10-28", lede: "Lede.", entries: [{ text: "Old.", issues: [] }] }],
  });
  assert.equal(md, "# Changelog\n\nIntro.\n\n## Unreleased\n\n- Aim.\n- Shipped. (#312, #338; part of #344)\n\n## 0.3.11 (2026-10-28)\n\nLede.\n\n- Old.\n");
});

test("records print one per line; notes name issues as #N", () => {
  assert.equal(format({ items: [{ t: "T001", issue: 1 }, { t: "T002", issue: 2 }] }), '{\n  "items": [\n    {"t":"T001","issue":1},\n    {"t":"T002","issue":2}\n  ]\n}');
  assert.deepEqual(issueRefs("exit runs. #336, #340, part of #345, r#for, &#123;"), [336, 340, 345]);
});

test("the site data names each recorded T number as its issue", () => {
  const plan = {
    project: { repo: "owner/repo" },
    items: { items: [{ t: "T009", issue: 2, title: "T009: Fix T010", state: "open", category: "Bugs", release: null }, { t: "T010", issue: 10, title: "T010: X", state: "closed", category: "Bugs", release: "0.3.1" }] },
    gantt: { updated: "2026-10-28", version: "0.3.14", groups: [{ id: "g", title: "G", subtitle: "", open: true, rows: [{ id: "r", name: "R", start: 0, size: 1, state: "now", note: "T009. #10", issues: [2] }] }] },
    changelog: { intro: [], unreleased: { notes: [], entries: [] }, releases: [{ version: "0.3.1", date: "2026-10-01", entries: [{ text: "Fixed T010.", issues: [10] }] }] },
  };
  const data = siteData(plan);
  assert.equal(data.groups[0].rows[0].note, "#2. #10");
  assert.equal(data.changelog.releases[0].entries[0].text, "Fixed #10.");
  plan.changelog.intro = ["T999"];
  assert.throws(() => siteData(plan), /T999 is no recorded item/);
});

// The whole flow offline, in a scratch repository: add, close, a changelog
// entry, a release, sync and check. The gh on its PATH fails, so anything
// that went online would fail.
test("add, close, changelog, release, sync and check run offline", () => {
  const dir = mkdtempSync(join(tmpdir(), "workplan-test-"));
  try {
    cpSync(join(PLAN, "plan.mjs"), join(dir, "plan/plan.mjs"));
    cpSync(join(PLAN, "schema"), join(dir, "plan/schema"), { recursive: true });
    mkdirSync(join(dir, "bin"));
    mkdirSync(join(dir, "changes"));
    writeFileSync(join(dir, "bin/gh"), "#!/bin/sh\necho \"gh $*: offline\" >&2\nexit 1\n", { mode: 0o755 });
    const json = (path, value) => writeFileSync(join(dir, path), format(value) + "\n");
    json("plan/project.json", {
      repo: "owner/repo", project: null,
      labels: [{ name: "bug", color: "d73a4a", description: "Bugs" }], categories: { Bugs: "bug" }, keywords: [],
      version: { source: "VERSION", bump: "printf '%s\\n' {version} > VERSION" },
      paths: { todo: "TODO.md", changes: "changes" },
      decisions: { log: "DECISIONS.md", code: "DECISION_CODE.md" },
    });
    json("plan/items.json", { items: [] });
    json("plan/gantt.json", { updated: "2026-01-01", version: "0.1.0", groups: [{ id: "now", title: "Now", subtitle: "", open: true, rows: [{ id: "first", name: "First", start: 0, size: 1, state: "now", note: "", issues: [] }] }] });
    json("plan/changelog.json", { intro: [], tracked_from: "0.1.1", unreleased: { notes: [], entries: [] }, releases: [] });
    writeFileSync(join(dir, "VERSION"), "0.1.0\n");
    writeFileSync(join(dir, "TODO.md"), "# Open work\n\n## Bugs\n");
    writeFileSync(join(dir, "DECISIONS.md"), "# Decisions\n\n## D1 — Keep a plan\n\nChosen.\n");
    writeFileSync(join(dir, "DECISION_CODE.md"), "**Current through:** D1\n\n| D | Title | Status | Rule |\n|---|---|---|---|\n| D1 | Keep a plan | active | Keep it. |\n");
    const env = { ...process.env, PATH: `${join(dir, "bin")}:${process.env.PATH}` };
    const sh = (cmd, ...args) => execFileSync(cmd, args, { cwd: dir, env, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
    const plan = (...args) => spawnSync("node", ["plan/plan.mjs", ...args], { cwd: dir, env, encoding: "utf8" });
    sh("git", "init", "-q");
    sh("git", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "init");
    const commit = sh("git", "rev-parse", "--short", "HEAD").trim();
    assert.equal(plan("render").status, 0);
    json("changes/one.json", { changes: [
      { op: "add", issue: "new", category: "Bugs", text: "Saving loses the last field. (D1)", gantt: { group: "now", row: "first" } },
      { op: "add", issue: "new", category: "Bugs", text: "The window opens off screen." },
    ] });
    let r = plan("apply", "changes/one.json", "--dry-run", "--offline");
    assert.equal(r.status, 0, r.stderr);
    assert.match(r.stdout, /would: T001 is #900001/);
    r = plan("apply", "changes/one.json", "--offline");
    assert.equal(r.status, 0, r.stderr);
    assert.match(readFileSync(join(dir, "TODO.md"), "utf8"), /- \[ \] \*\*T001\*\* Saving loses the last field\. \(D1\) \(#1\)/);
    json("changes/two.json", { changes: [
      { op: "close", t: "T001", issue: 1, commit, comment: "Saving keeps every field." },
      { op: "changelog", text: "Saving keeps every field.", issues: [1] },
      { op: "row", group: "now", row: "first", state: "done" },
      { op: "retire", t: "T002", issue: 2, kind: "not-applicable", by: "D1" },
    ] });
    r = plan("apply", "changes/two.json", "--offline");
    assert.equal(r.status, 0, r.stderr);
    r = plan("release");
    assert.equal(r.status, 0, r.stderr);
    assert.equal(readFileSync(join(dir, "VERSION"), "utf8").trim(), "0.1.1");
    assert.match(readFileSync(join(dir, "CHANGELOG.md"), "utf8"), /## 0\.1\.1 \(\d{4}-\d{2}-\d{2}\)\n\n- Saving keeps every field\. \(#1\)/);
    r = plan("check", "--offline");
    assert.equal(r.status, 0, r.stdout);
    assert.match(r.stdout, /note: 1 released issues wait for GitHub \(#1\)/);
    assert.equal(plan("sync", "--offline").status, 0);
    r = plan("check", "--offline");
    assert.equal(r.status, 0, r.stdout);
    assert.match(r.stdout, /check: no drift; 2 items \(0 open, 1 closed, 1 retired\)/);
    writeFileSync(join(dir, "DECISIONS.md"), "# Decisions\n\n## D1 — Keep a plan\n\n## D2 — Release locally\n\n- [ ] follow up\n");
    r = plan("check", "--offline");
    assert.match(r.stdout, /D2 has no row/);
    assert.match(r.stdout, /current through D1, but the latest entry is D2/);
    assert.match(r.stdout, /holds a checkbox/);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
