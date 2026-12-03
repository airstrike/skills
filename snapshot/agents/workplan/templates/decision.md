# D entry

Append the entry to the end of the decision log, numbered one above the latest. Then add its row to the decision code and move "Current through" to it. Run `node plan/plan.mjs decisions` and fix what it reports.

An entry records what was chosen and why. It holds no open work. A known bug, a divergence or queued work is an issue, and the entry cites it as `#N`. Never rewrite an older entry. When this entry amends, supersedes or retires one, change only that entry's Status line to name this one.

```markdown
## D<n> — <what was chosen, as a short sentence>

**Date:** <YYYY-MM-DD> · **Context:** <branch or merge commit, and the issues as #N> · **Status:** active

### Issue

<The question in two or three sentences: what had to be decided and why now.>

### Evidence

<What was found, with file and line references or measurements. Facts only.>

### Options

| | A — <name> | B — <name> | C — <name> |
|---|---|---|---|
| Approach | | | |
| Cost | | | |
| Correctness | | | |
| Fit | | | |

### Decision

<The choice, in one or two sentences.>

### Why

<The reasons, one per sentence.>

### Open work

<The issues this leaves or creates, as #N. Write "None." when there are none.>
```

The decision code row, one per entry:

```markdown
| D<n> | <title> | active | <the rule in force, in one sentence> |
```

When a later entry changes an earlier one, set the earlier row's Status to `amended by D<m>`, `superseded by D<m>` or `retired by D<m>`, and rewrite its rule to what holds now.
