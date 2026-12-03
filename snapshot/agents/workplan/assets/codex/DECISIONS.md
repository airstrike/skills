# Decisions

This append-only log records the project's choices. Each entry is a `## D<n> — Title` heading, numbered upward. An entry records what was chosen and why. Open work never goes here. A known bug, a divergence or queued work is an issue, and the entry cites it as `#N`. An entry is never rewritten. A later entry amends, supersedes or retires it, and the older entry's Status line names the later one.

`DECISION_CODE.md` holds one row per entry and its "Current through" line. `node plan/plan.mjs check` fails when the two files disagree.
