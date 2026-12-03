# Sit-rep prompt

A recurring prompt for a long unattended session, set with `/loop` or a cron in Claude Code, or a Codex automation. Fill in the brackets and drop lines that don't apply. The prompt asks the root to keep work moving and to audit its own orchestration, not only to report.

```text
Sit-rep and housekeeping for <repo> (<path>). Keep the work moving, one heavy job at a time.

1. Status: run `node scripts/status.mjs` and put its summary at the top of the reply: items open of total (% open), what still gates the next milestone (rows and open counts), and the version each surface runs: local tools, work plan, playground, bot, flagging any that lag main. Use `node plan/plan.mjs status` where the repo has no status script yet.
2. Finished agents: read each one, then merge it per AGENTS.md or CLAUDE.md. That means a merge-tree preview, a --no-ff merge, the change's own tests on the merged tree, one change file for the record, the D entry and its code row, and a release when a batch has landed. Remove its worktree, branch and target after the check covering its merge passes. When an agent ends with "needs runtime", merge it and run its check from main yourself.
3. Stuck work: a test or run at 0% CPU for over 10 minutes is a hang. Find what it waits on (`sample <pid>` names the stuck test; a child at full CPU for hours is a loop), stop it, and fix it or file it. Clean up shells, monitors and worktrees whose agent is done, and orphans (parent pid 1) your earlier runs left. Correct an agent going beyond its brief with a message to that agent. An agent a usage limit stopped resumes with a message once the limit lifts; start a fresh one only if the harness refuses the resume, and hand it the old worktree's diff as a patch to continue from.
4. Machine: check free disk and load, and network if tests show registry fetch failures. Start no new work below <15> GB free. Run at most one heavy build or end-to-end run at a time, and at most three agents compiling (`git worktree list`). Never touch <the user's installed tools, editor settings or other projects' processes>.
5. Records: `node plan/plan.mjs check` must report no drift. Report the session's close-to-open ratio. It should be two closed for each one opened. When it falls behind, send the next agents to close existing issues.
6. Queue, in order, when nothing heavy runs: <the next issues or chart rows>, one agent at a time, each briefed from templates/brief.md.
7. Keep the work moving all night. Never pause on your own: a request to cancel one job cancels that job only. When another session needs the machine, go lighter (fewer agents, `-j 4`, focused tests), never to zero.
8. Report in 3 to 6 short lines: what finished, what's running, what's next, and anything waiting on the user, restated in full. If nothing changed, say so in one line. Say "all green" (or "10-4, all green") only when the audit above is clean.
```

## The status script

`scripts/status.mjs` in this skill is a sample. Copy it into the repo's `scripts/` and fill in `SURFACES` at its top: each place the project's code runs besides main, and how to ask it its version (an installed tool's `--version`, a deployed page, a health endpoint's sha, or the newest successful run of a GitHub workflow). It reads `plan/items.json` and `plan/gantt.json` and changes nothing.

- **The gate** is the next milestone's chart group: the group whose subtitle starts with that version and a colon (`0.6: ...`), worked out from the repo's version (0.5.x gates 0.6.0). Name a milestone group that way when you open it. With no such group the script prints the rows under way.
- **A surface that lags main** is flagged. Lagging is often fine (a bot deploys only at milestones), so report it and act only where the lag breaks something, such as a tool whose protocol no longer matches main.
- **When it is wrong, fix the script, not the report.** A gate still naming last milestone's rows, or a surface read from the wrong workflow, is a bug in the script.

## Keeping the loop alive

A loop set with CronCreate lives only in its session. After a restart it is gone. To bring it back with its original prompt and schedule, read them from the session transcripts rather than rewriting them from memory:

```sh
grep -o '"name":"CronCreate","input":{"cron":"[^"]*","prompt":"[^"]\{0,3000\}' ~/.claude/projects/<project>/*.jsonl | tail -1
```

Then create it again, adjusting only what has gone stale (the queue).
