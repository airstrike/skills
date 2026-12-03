# Change files

A change file is a JSON object with a `changes` array. `plan/schema/change.schema.json` defines it. Each change has an `op`. `apply` runs every change on copies first, so one bad change stops the file before anything is written. Each applied change is marked `"applied": true`, so a rerun resumes where the last one stopped. A change that creates an issue gets the issue's number written back into the file.

Put change files under the repo's change directory (`paths.changes` in `plan/project.json`, `target/plan/changes` by default). Git ignores that directory. Name each file after its work, such as `merge-t312.json`.

```text
node plan/plan.mjs apply <file> --dry-run   # validate and print what would happen
node plan/plan.mjs apply <file>             # write the records and GitHub
node plan/plan.mjs check                    # must report no drift
```

## Items

- `add` creates an item and its issue.
  - It needs `issue`, `category` and `text`.
  - `"issue": "new"` creates the issue, and the item takes the issue's number as its T number.
  - An issue number adopts an existing issue. The issue gets the plan's title and labels.
  - `title` is the issue's short title, at most 120 characters. Without it the first sentence is used, cut to 100 characters.
  - `labels` default to the category's label plus any keyword labels.
  - `gantt` puts the item on a chart row, as `{ "group": "…", "row": "…" }`.
  - `t` instead of `text` adopts a line already in the TODO file that names no issue.
- `close` marks an item done in a commit.
  - It needs `t`, `issue` and `commit`. The commit must exist in the repository.
  - `note` follows "Done in <commit>", such as `"(D12)"`.
  - Always give `comment`. It is markdown under the commit line on the issue. It says what changed, the measurements, what now works, and what's left with the issue it went to. A closed issue should explain itself to someone who never saw the work.
- `retire` closes an open item as not planned. It takes exactly one of four kinds, each with a reference in `by`.
  - `superseded` names the issue that now carries the work (`#N`).
  - `duplicate` names the other issue (`#N`).
  - `fixed` names the commit or the closed issue that fixed it.
  - `not-applicable` names the D entry, issue or commit that removed the premise.
  - `note` adds one sentence. A retired item ships nothing, so no changelog entry may name it.
- `edit` changes any of `title`, `text`, `labels`, `decisions` and `gantt`. `text` replaces the whole item text.

## Changelog

- `changelog` adds an entry under Unreleased.
  - `issues` lists the issues the entry ships. `"new"` with a `category` creates an item for work no issue covers, with the entry's text.
  - `refs` lists issues the entry advances but doesn't finish. They stay open.
  - The rendered line ends in `(#312, #338; part of #344)`.
- `entry` changes or removes an Unreleased entry by its index from 0. With `release`, it corrects only the text of a released entry.
- `note` adds a standing note under Unreleased, or removes one with `"remove": true`. Notes survive releases. Write one only when the user asks.
- `release` releases Unreleased. `node plan/plan.mjs release [x.y.z] [--lede <text>]` runs the same op without a file.

## Chart

- `row` changes a row: `name`, `start`, `size`, `state` (`done`, `now` or `next`), `note`, `milestone` and `issues` (which replaces the list).
- `add-row` adds a full row to a group, after the row `after` names or at the end.
- `remove-row` removes a row.
- `group` changes a group's `title`, `subtitle` or `open`.
- `add-group` adds a group with its rows. `remove-group` removes a group that has no rows.
- `meta` sets the header's `figure` (`label`, `value`, `total`, `note`), `updated` or `version`.

A row lists existing items' issues. Listing an issue on a row gives the item that row if it had none. A note names issues as `#N`, never as T numbers, and each must be an item's issue. Bar length is relative complexity, never time.

## A merge record

This is one change file for one merge. It closes the finished item, files the gap the work found, adds the entry and updates the chart.

```json
{
  "$schema": "../../../plan/schema/change.schema.json",
  "changes": [
    {
      "op": "close", "t": "T312", "issue": 312, "commit": "1311da14b", "note": "(D40)",
      "comment": "A re-export of a std item now resolves as that item.\n\n- Six examples get past it.\n- Calls through a renamed re-export are left as #344."
    },
    {
      "op": "add", "issue": "new", "category": "Bugs",
      "text": "A renamed re-export works in types but not in call paths.",
      "gantt": { "group": "now", "row": "re-exports" }
    },
    { "op": "changelog", "text": "A crate's re-export of a std item is that item.", "issues": [312] },
    { "op": "row", "group": "now", "row": "re-exports", "state": "now", "note": "#312 done. #344 next" }
  ]
}
```

```text
$ node plan/plan.mjs apply target/plan/changes/merge-t312.json --dry-run
would: T312 (#312) closed in 1311da14b
would: T345 is #900001: T345: A renamed re-export works in types but not in call paths
would: entry for #312 added under Unreleased
would: row now/re-exports changed
$ node plan/plan.mjs apply target/plan/changes/merge-t312.json
…
T345 is #347: T347: A renamed re-export works in types but not in call paths
…
$ node plan/plan.mjs check
check: no drift; …
```

The dry run shows placeholder numbers from 900001. The real run takes GitHub's next number. GitHub numbers issues and pull requests together, so the new item is T347 here and not T345.

## Offline

`--offline` swaps GitHub for a local file, `offline-github.json`, next to the change directory. Issues are numbered, commented and closed there. Use it to try the engine in a scratch repository and to test a change to the engine. Never apply offline to a real repo's records. The offline numbers are not GitHub's, so the records would name issues that don't exist. To rehearse a change file in a real repo, use `--dry-run`, which reads GitHub and writes nothing. `check --offline` compares against the offline file when it exists and skips GitHub otherwise.
