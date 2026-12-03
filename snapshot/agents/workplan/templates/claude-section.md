# Suggested CLAUDE.md section

Show this to the user after setup, with the placeholders filled from `plan/project.json`. The user pastes it into CLAUDE.md or AGENTS.md. Never edit either file yourself. Drop the lines for parts the repo turned off (the TODO file, the chart, the Project, the decision log, the site data).

Placeholders: `{{REPO}}` (owner/name), `{{PROJECT}}` (the Project's title and URL), `{{CODEX}}` (the local folder, such as `.Codex`), `{{CHANGES}}` (the change directory), `{{CHANGELOG}}`, `{{SITE}}` (the site data file), `{{BUMP}}` (the bump command), `{{MILESTONE}}` (such as "the minor series, `0.3` for 0.3.12"), `{{GUIDES}}` (the style guides), `{{HEAVY}}` (the heavy suites and builds).

```markdown
# Keeping track of work

These rules decide where work is recorded and how a record changes. They apply to the root session and to every agent it starts. The `workplan` skill holds the procedures and the change-file reference.

## Where each kind of record lives

- **Choices** go in `{{CODEX}}/DECISIONS.md` as D entries. A D entry records what was chosen and why, never open work. `{{CODEX}}/DECISION_CODE.md` holds one row per entry and its "Current through" line.
- **Open work** is a T item, and every T item is a GitHub issue in `{{REPO}}`. Issue #N is TN for every item, so T320 is #320. `{{CODEX}}/TODO.md` lists the items locally.
- **The Project** {{PROJECT}} holds every issue, with Status, Category, T number, Chart row, Decisions, Commit and Shipped in. Each shipped issue is also in its GitHub milestone, which is {{MILESTONE}}.
- **The plan's data** is in `plan/`. `items.json` holds the items, `gantt.json` the chart, `changelog.json` the changelog, `project.json` the labels, ids and settings, and `schema/` their JSON schemas.
- **Generated files.** `{{CHANGELOG}}`, `{{SITE}}` and each TODO line's `(#N)` suffix are generated from `plan/`. Never edit them by hand.
- **Outside `{{CODEX}}/`, issues are `#N`, never `TN`.** That covers chart notes, changelog entries and commit messages. T numbers stay in `{{CODEX}}/` and in issue titles.

## How a record changes

- Every change to items, the chart, the changelog or a release goes through a change file under `{{CHANGES}}/`, checked against `plan/schema/change.schema.json`.
- Run `node plan/plan.mjs apply <file> --dry-run`, then `apply` without `--dry-run`, then `node plan/plan.mjs check`. `check` must report no drift before anything is committed.
- Every change names the issue it refers to. Work that no issue covers says `"new"`, and the script creates the issue. Never guess a number.
- Search `plan/items.json`, open and closed, by subject and by symptom, before filing. A match becomes a comment on that issue. A sub-case or next step of an open issue is a comment on that issue, never a new one.
- Close two issues for every one opened. Retire an issue only as superseded, duplicate, fixed by another change, or not applicable, each with its reference.
- `apply` refuses hand edits to `{{CHANGELOG}}`. Item text becomes public issue text, so it holds no local paths and no secrets.
- `{{CODEX}}/` is local and untracked. Never reword, reorder or delete a TODO item. Close one with a `close` change, which ticks it with its commit, or append a dated "Update YYYY-MM-DD: …" note.

## When work lands

At each merge to main, in this order:

1. Preview with `git merge-tree`, then merge with `--no-ff` in its own command. Read the merge hash before writing the record. Never chain a merge and its record.
2. Run the change's own tests on the merged tree, by name.
3. Write one change file for the merge:
   - `close` each finished item, with the merge commit and a `comment`: what changed, measurements, what now works, and what's left with the issue it went to;
   - `add` each gap the work found that no open or closed issue covers, as `"new"`;
   - one `changelog` entry per user-visible change, naming the issues it ships, with `refs` for issues it only advances;
   - `row` and `meta` changes for the chart. Each closed issue sits on a row, a row whose issues are all closed is `done`, and work under way is `now`.
4. Apply it, check it, and commit `{{CHANGELOG}}` and `plan/`. Push that commit.
5. Write the D entry and its DECISION_CODE row, and move "Current through". Run `node plan/plan.mjs decisions`.
6. After a batch of merges, release locally with `node plan/plan.mjs release`. It runs `{{BUMP}}`, writes the changelog section and records the release in `plan/`. It is offline and costs what a commit costs. Never release per merge, and never run CI ceremony for a patch.
7. Commit `chore: release x.y.z` and push. Then run `node plan/plan.mjs sync` in the background. Sync closes the shipped issues still open, puts each in its milestone and sets the Project's fields. Until it runs, `check` lists those issues in a note. Tag only milestone versions (x.y.0).

## Agents

- An agent on a branch never touches `{{CHANGELOG}}`, `plan/`, `{{CODEX}}/` or the issues. It ends its report with JSON proposals: closes with a detailed `comment`, changelog entries, and `"new"` gaps. The root applies them at merge.
- A brief names the issues the work covers, by T and # number, and one observable check of the outcome.
- Code an agent writes or changes follows {{GUIDES}}. Existing code isn't refactored only for style.
- Agents run only the tests they added or changed, by name. {{HEAVY}} are the root's to schedule. An agent that needs one finishes everything else, commits and ends with "needs runtime".
- At most three agents compile at once, each in its own worktree with its own target directory. A run at 0% CPU for 10 minutes is a hang. Start no new work below the disk floor. A merged agent's worktree is removed once the check covering its merge passes.
- No `until` or `pgrep` polling loops. Run tests directly or in the background and read the exit status.

## Decisions and questions

- A design call about how the product works goes to the Oracle: three independent read-only experts on the identical question with no lenses. A choice that contradicts a D entry goes to the Tribunal first. A tactical or admin call goes through `/ponder`.
- Bring the user only what no panel can settle: product intent, external authority, or destructive and irreversible scope. Ask once, multiple-choice, with the recommended option first and the question restated in full.

## Drift

- `node plan/plan.mjs check` compares the TODO file, the issues, the Project, the chart, the changelog and the decision log. Run it after every apply and before every release.
- A chart row marked done whose issues are still open is drift. Either close the issues or move the row back.
- A `check` straight after an `apply` that created issues can report problems while GitHub catches up. Run it again before treating them as drift.

## Writing

- Records, commits, briefs and replies use plain sentences with one fact each. No slogans, no marketing tone and no commas for emphasis.
- Commits are Conventional Commits with no scope: `type: subject`, lowercase, imperative, at most 72 characters.
```
