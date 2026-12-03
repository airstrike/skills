# workplan

A global skill that sets up and runs one way of keeping a repo's records. Every open item is a GitHub issue. Changes to the records go through checked change files. D entries record choices. Releases are local.

## Parts

- `SKILL.md` holds the procedures: setup, daily use, the merge checklist, agents, orchestration, design calls and writing style.
- `scripts/scaffold.mjs` detects what a repo has and copies the engine into it. `--detect` only reports. `--upgrade` replaces the engine and leaves the data alone. It never writes to GitHub, CLAUDE.md, AGENTS.md or `.gitignore`.
- `assets/plan/` is the engine that scaffold copies into a repo's `plan/`.
  - `plan.mjs` runs `apply`, `check`, `release`, `render`, `status`, `decisions`, `sync` and `setup`. `--offline` swaps GitHub for a local file, for trying it out and for tests.
  - `schema/` holds the JSON schemas for the data and for change files. `project.schema.json` documents every setting.
  - `bump-cargo.mjs` bumps a Cargo workspace's version for a release.
  - `plan.test.mjs` holds the engine's tests, including one offline run of the whole flow. Run `node --test plan/plan.test.mjs`.
- `assets/codex/` holds the starting decision log, decision code and TODO file.
- `references/changes.md` lists every change op, with a worked merge record.
- `references/oracle.md` and `references/tribunal.md` are the panels for design calls and for conflicts between decisions.
- `templates/brief.md` is the agent brief, and agents end with JSON proposals.
- `templates/sitrep.md` is the recurring sit-rep prompt.
- `templates/now-and-next.md` is the recurring prompt for several builder agents at once, with the working rules it assumes.
- `templates/decision.md` is a D entry and its decision code row.
- `templates/claude-section.md` is the CLAUDE.md section to suggest after setup. The user pastes it.

## Setting it up in a repo

```text
node ~/.agents/skills/workplan/scripts/scaffold.mjs <repo> --detect
node ~/.agents/skills/workplan/scripts/scaffold.mjs <repo> [options]
# edit plan/project.json: labels, categories, keywords, forbidden words
node plan/plan.mjs check --offline
node plan/plan.mjs setup        # writes labels and the Project to GitHub
node plan/plan.mjs check
```

Then paste the section from `templates/claude-section.md` into CLAUDE.md or AGENTS.md, and commit `plan/` and CHANGELOG.md.

Needs node 22 or later, git, and an authenticated `gh` for the online steps.
