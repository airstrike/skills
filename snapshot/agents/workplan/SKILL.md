---
name: workplan
description: Set up and run a repo's issue, decision, changelog and release discipline, in which every open item is a GitHub issue, every change to the records goes through a checked change file, D entries record choices, and releases are local and cheap. Use when setting this up in a repo for the first time; when filing, closing, retiring or editing an issue; when writing a changelog entry, cutting a release or syncing GitHub; when merging agent work and recording it; when briefing agents or orchestrating several; when writing a D entry; and for a sit-rep. Do not use it to edit CHANGELOG.md, plan/*.json or the TODO file by hand.
---

# Workplan

This skill makes one way of keeping records reproducible in any repo. Every open item is a GitHub issue. A small engine, `plan/plan.mjs`, owns the records. It checks each change against JSON schemas and against GitHub before writing anything, and `check` reports drift between the records, the issues, the Project, the chart, the changelog and the decision log. Releases run locally in under a second.

The skill's folder is `~/.agents/skills/workplan` (symlinked into `~/.claude/skills/`), called `$SKILL` below. `references/changes.md` is the full change-file reference. `templates/` holds the agent brief, the sit-rep prompt, the now-and-next prompt for several builder agents at once, the D entry and the CLAUDE.md section to suggest. `scripts/status.mjs` is a sample of the status script a sit-rep opens with (`templates/sitrep.md` says how to adapt it), and `scripts/merge-tests.py` resolves two branches' appended tests at merge.

## Where each kind of record lives

- **Choices** are D entries in the decision log (`.Codex/DECISIONS.md` by default). An entry records what was chosen and why, never open work. The decision code (`.Codex/DECISION_CODE.md`) holds one row per entry and a "Current through" line.
- **Open work** is a T item, and every T item is a GitHub issue. TN is always issue #N.
- **The Project** (optional) holds every issue with the fields Status, Category, T number, Chart row, Decisions, Commit and Shipped in. Each shipped issue also goes in its milestone, by default its minor series.
- **The plan's data** is in `plan/`: `items.json`, `gantt.json` (the chart), `changelog.json`, `project.json` (labels, categories, ids and settings) and `schema/`.
- **Generated files** are `CHANGELOG.md`, the optional site data and each TODO line's `(#N)` suffix. Nobody edits them by hand.
- **The TODO file** (optional, `.Codex/TODO.md` by default) is a local, untracked list of the items under category headings. Worktrees share the main checkout's copy.
- Outside `.Codex/`, issues are `#N`, never `TN`.

## Setup: the first run in a repo

1. **Detect.** Run `node $SKILL/scripts/scaffold.mjs <repo> --detect`. It reports the GitHub remote, the version source (Cargo.toml, package.json or VERSION), an existing `plan/`, CHANGELOG.md, decision log, TODO file, CLAUDE.md, AGENTS.md and style guides, the owner's Projects and the open issue count. Read CLAUDE.md and AGENTS.md too, for rules the repo already has.
2. **Choose the options.** Settle what you can from the detection. Ask the user only what it can't settle, in one multiple-choice question:
   - whether to keep the local TODO file (`--no-todo` keeps only items.json and the issues);
   - whether to keep a chart (`--no-chart`) and a GitHub Project (`--no-project`, `--org` for an organization, `--project-number N` to adopt one);
   - what to do with an existing CHANGELOG.md (`--changelog import` imports it as releases with no issues, `--changelog <file>` writes the plan's changelog elsewhere);
   - where the local folder lives (`--codex <dir>`), when the repo already keeps one.
3. **Scaffold.** Run `node $SKILL/scripts/scaffold.mjs <repo> <options>`. It copies the engine and schemas into `plan/`, writes empty data, creates the decision log, the decision code and the TODO file in the main checkout, makes the change directory and renders CHANGELOG.md. It never overwrites a file and never touches GitHub, CLAUDE.md, AGENTS.md or `.gitignore`. An existing decision log is kept, and its D headings seed the decision code's rows.
4. **Configure.** Edit `plan/project.json` with the user: the labels, the categories (the TODO file's headings must match), keyword labels, `forbidden` words such as an old project name, `milestones` (`minor`, `major` or `none`) and the `version` bump command. A Cargo workspace gets `node plan/bump-cargo.mjs {version}`, which moves every member at the root's version, the path pins and Cargo.lock.
5. **Check offline.** `node plan/plan.mjs check --offline` must report no drift. Add the `.gitignore` lines scaffold printed, with the user's agreement.
6. **Go online.** `node plan/plan.mjs setup` creates the labels, the Project and its fields on GitHub and writes their ids into project.json. It writes to GitHub, so run it only once the user agrees. Then `node plan/plan.mjs check`.
7. **Adopt existing issues** that should be in the plan, with `add` changes that name each issue's number. Dedupe them first. Adopting gives the issue a `TN: ` title and the plan's labels.
8. **Suggest the AGENTS.md or CLAUDE.md section.** Fill `templates/claude-section.md` from project.json and show it to the user to paste. Never edit CLAUDE.md or AGENTS.md yourself.
9. **Commit** `plan/`, CHANGELOG.md and the `.gitignore` change as `chore: add the work plan`.

To upgrade the engine later, run `node $SKILL/scripts/scaffold.mjs <repo> --upgrade`. It replaces `plan.mjs`, `bump-cargo.mjs` and the schemas and leaves the data alone. Run `node --test plan/plan.test.mjs` and `check` afterwards.

## Daily use

Every change goes through a change file under the change directory (`paths.changes`, `target/plan/changes` by default):

```text
node plan/plan.mjs apply <file> --dry-run
node plan/plan.mjs apply <file>
node plan/plan.mjs check
```

`references/changes.md` lists every op and has a worked merge record.

### Filing

- Dedupe first. Search `plan/items.json`, open and closed titles, by subject and by symptom. Search the issues too with `gh issue list --search`. A match becomes a comment on that issue, never a new one.
- A sub-case or next step of an open issue is a comment on that issue. A gap the same branch fixed is never filed.
- File with `add` and `"issue": "new"`. Never guess a number. The script creates the issue and writes the number back into the change file.
- Close two issues for every one opened. Keep the session's ratio and report it in each sit-rep. When it falls behind, point the next agents at existing issues.
- Give old open issues a verdict with evidence. None stays open by inertia.

### Closing, retiring and editing

- `close` takes the commit and always a `comment`. The comment says what changed, the measurements, what now works, and what's left with the issue it went to.
- `retire` takes exactly one of four kinds with its reference: superseded (by `#N`), duplicate (of `#N`), fixed (by a commit or a closed `#N`), or not applicable (after a D entry, `#N` or a commit).
- `edit` changes a title, text, labels, decisions or chart row. Never reword, reorder or delete an item by any other route. Append a dated "Update YYYY-MM-DD: …" sentence when something new is learned.

### Changelog entries

- One `changelog` entry per user-visible change. It says what changed for a user, in plain sentences.
- `issues` lists what the entry ships. `refs` lists issues it advances without finishing. An entry that only advances an issue still ships one issue, which may be a `"new"` one for exactly that piece.
- Write no standing `note` and no release `lede` unless the user asks.

### Releases

- Release after a batch of merges, never per merge: `node plan/plan.mjs release`, or `release x.y.0 --lede "<paragraph>"` for a milestone the user asked for.
- It is local and offline. It runs the bump command, moves Unreleased into a section, marks each shipped item closed and shipped in the version, ticks open TODO lines with "Done in x.y.z" and sets the chart's version.
- Commit as `chore: release x.y.z` and push. Then run `node plan/plan.mjs sync` in the background (see `references/harness.md`) and read its exit status. Don't wait on it.
- Tag only milestone versions (x.y.0). Never run CI release ceremony for a patch.

### The chart

- Groups of rows. A row's bar length is relative complexity, never time. A row is `done`, `now` or `next`, and lists its issues.
- Each closed issue sits on a row. A row whose issues are all closed is `done`. Work under way is `now`. No stale subtitle survives, such as a done group drawn as "the last step". `check` reports the first two.
- The header's `figure` is one progress number, such as examples that run.

### Sync

`node plan/plan.mjs sync` closes released issues still open on GitHub, puts shipped issues in their milestones and sets the Project's fields. It retries network failures itself. Run `check` after it. A note about released issues waiting right after a sync is GitHub catching up. Never edit records by hand to make `check` pass.

### When work lands

At each merge to main, in this order:

1. Preview with `git merge-tree --write-tree main <branch>`. Merge with `--no-ff` in its own command and read the hash. Never chain a merge and its record with `&&` or `;`. Reconcile any version numbers both branches bumped. When several branches are ready, merge them all first and run one check on the merged tree.
2. Run the change's own tests on the merged tree, by name, plus a lint pass. Add an extra test only for a specific risk.
3. Write one change file for the merge, from the agent's JSON proposals (see below): the closes, the new gaps, the changelog entries, and the chart's rows and figure.
4. Apply it with a dry run first, check it, and commit CHANGELOG.md and `plan/`. Push.
5. Write the D entry and its decision code row, and move "Current through" (`templates/decision.md`). Run `node plan/plan.mjs decisions`. With `decisions.publish` set, `decisions --publish` also runs that command.
6. After a batch, release, commit, push and sync as above.
7. Keep the merged agent's worktree until the check covering its merge passes. Then remove the worktree, its branch and its target directory.

When several agents land on one shared test file, merges conflict there every time:

- **Appended tests.** When the test file is the only conflict, resolve it with `$SKILL/scripts/merge-tests.py` (its header shows the four `git show` lines). It keeps main's file and adds the branch's new tests and the helpers they need. Read its "both changed" list by hand.
- **Code conflicts** you resolve by hand, keeping both sides' behaviour: two new arms of one `match`, two new `mod` lines, one side's logic plus the other's bookkeeping. If you can't see what both sides need, abort the merge (`git merge --abort`) and send the branch back to merge main itself.
- **Compile after every merge,** even a clean one. Branches conflict semantically where git sees no conflict: a field one branch added to a struct the other constructs, a helper both added.
- **A stopped check run** goes first when you abort a merge, so it never builds a conflicted tree.
- **Size-guard tests** (`size_of::<T>()` asserts) fail when a branch widens a hot type. Send it back to box the new payload, never loosen the test.
- **A stale assertion** is not always a regression. When a test fails because a merged branch now prints rustc's exact output, check the output against rustc, then update the test.
- **Before blaming a merge, take a baseline:** run the failing test on the commit before it. A failure there predates the merge, so file it and release.

### Writing a D entry

Use `templates/decision.md`. Number it one above the latest. It records what was chosen and why. Known bugs, divergences and queued work go in issues that the entry cites as `#N`. Never rewrite an older entry. A later entry amends, supersedes or retires it, and only the older entry's Status line and code row change. Write one at every merge that made a real choice.

## Agents

- Delegate bounded work with a precise brief. Keep the root for synthesis, decisions, merges and sequencing. Read only the agent's summary.
- Draft each brief from `templates/brief.md`, critique it, and send only the revision. A brief names the issues by T and # number, one observable check, the scope, the repo's style guides if it has any, and the tests to run by name. It says that runtime and heavy builds are the root's.
- Agents never touch CHANGELOG.md, `plan/`, the TODO file, the decision log or the issues. They end with JSON proposals:

```json
{
  "closes": [{ "t": "T312", "issue": 312, "comment": "…" }],
  "changelog": [{ "text": "…", "issues": [312], "refs": [] }],
  "new": [{ "category": "Bugs", "text": "…", "title": "…" }]
}
```

- The root applies the proposals at merge. Each close becomes a `close` op with the merge commit. Each changelog item becomes a `changelog` op. Each new gap is deduped first. A match becomes a comment on that issue, a sub-case becomes a comment on its parent, and the rest become `add` ops with `"issue": "new"`. Read each close comment before applying it, because it becomes public.
- At merge, send back new style violations of the repo's guides. Never open a style-only refactor of old code.

## Orchestration

- Run truly parallel work as worktree agents, each with its own target directory. Priority sets the merge order.
- When an agent lands, merge it and dispatch the next one at once. Never wait for the user between batches.
- At most three agents compile at once. Count them with `git worktree list`. Triage, docs and plan-tooling agents don't count.
- Run one heavy job at a time: a full suite, a cold build, an end-to-end run or a benchmark. Say "don't run X, another agent is" in a brief case by case. Never make it a standing protocol.
- Keep a disk floor. Start no new work below about 15 GB free. Fix the producer of disk use instead of hand-deleting caches.
- A run at 0% CPU for 10 minutes is a hang. Find what it waits on, stop it, and fix it or file it. A run past 10 minutes gets looked at at once.
- No `until` or `pgrep` polling loops. Run commands directly or in the background, and read the exit status (`references/harness.md`).
- In a shared checkout, never stash, revert or reset tracked files. Commit only your own paths with `git commit -- <paths>`.
- Stop a background shell only if this session started it.
- When several builder agents run at once, use the now-and-next prompt (`templates/now-and-next.md`) instead of the sit-rep. It adds build slots, slices of about 45 minutes, testing once per slice and a ready queue of three briefed assignments.
- At each sit-rep (`templates/sitrep.md`), audit your own orchestration: overlapping heavy runs, stale worktrees, unacted results, idle agents, work waiting on you and the close-to-open ratio. Fix what you find. Say "all green" only when that audit is clean.

## Traps

These went wrong in practice. Each has a rule.

- **Commit only after the apply succeeds.** Chain the record as `node plan/plan.mjs apply <file> && git add … && git commit …`, never with `;`. A failed apply followed by a commit still commits whatever records were pending, under a release message with no version bump.
- **Write change files with the Write tool or a quoted heredoc (`<<'EOF'`).** In an unquoted heredoc the shell runs each backtick span as a command, and the text silently loses it. When the file needs `$` values, such as the merge hash, fill them in after writing.
- **Read the apply output before citing numbers.** `"new"` changelog entries and `add` ops take issue numbers in file order. Copy the numbers from the output into any comment that cites them. Never predict them.
- **Keep prose out of commands.** A hook that blocks polling words or piped builds reads the whole command, comments and heredocs included. Reword the prose. Never work around the hook.
- **Blame a merge only after a baseline.** Run a failing test alone first.
  - If it passes alone, it fails only in parallel. Note it on one standing issue for parallel-only failures, never file it again.
  - If it fails alone, check whether it also fails on the commit before the merge before sending it back to the agent.
- **Compare timings against a baseline on the same machine.** When a branch makes integration tests slow, run the same tests without it. A loaded machine, such as a new executable's first-run check under load, can look like a regression.
- **Take a regressing merge back with `git revert -m 1`,** so other merges can ship. Revert the revert before merging the fixed branch. Never reset a pushed or shared branch.
- **Resume a stopped agent with a message,** never by starting a new one. Its transcript and its worktree's commits survive a restart. Read `git log main..<branch>` in its worktree first.
- **Check "needs runtime" yourself, end to end, against a real program,** after the agent's unit tests pass. Two hang races here passed every unit test and showed only in the integration run.
- **Install from a worktree at the release commit,** never from main with unchecked merges. Tell peer agent sessions to reload their MCP servers to load a new binary (Claude Code: `/reload-plugins`; Codex: start a new session).
- **Before pausing for a restart or a reboot,** write a handoff file in the repo (not in /tmp) naming anything mid-commit, each running agent's worktree and the next steps.

## Design calls and questions

- A design call about how the product works goes to the Oracle (`references/oracle.md`): three independent read-only experts on the identical question, with no lenses.
- A choice that contradicts a D entry goes to the Tribunal (`references/tribunal.md`) before acting.
- A tactical or admin call goes through the global `ponder` skill. That covers a standing rule for how work runs, spending a shared resource, something hard to undo, and whether to ask the user.
- Decide easy, reversible calls yourself. Ship reversible work the user asked for and show the result afterwards.
- Bring the user only what no panel can settle: product intent, external authority, or destructive and irreversible scope. Ask once, multiple-choice, with the recommended option first. Whenever you mention an open question, restate it in full.

## Writing style

- Write one fact per sentence, in full sentences. This covers records, issue text, comments, commits, briefs and replies.
- Never write a "Noun, descriptive fragment" construction or a tacked-on clause. Never use commas for emphasis.
- Write no slogans, rhetorical setups or marketing tone. Headings count.
- Never estimate work in days or weeks. Describe its size by what changes.
- Code comments describe the general mechanism. They name no example app or private project.
- Item text becomes a public issue. The engine strips local paths and refuses secrets and `forbidden` words, but write it clean in the first place.
- Commits are Conventional Commits with no scope: `type: subject`, lowercase, imperative, at most 72 characters.
