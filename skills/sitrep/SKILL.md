---
name: sitrep
description: Run or schedule the recurring orchestration prompt for a long session. "Now and next" runs a pool of lane agents for throughput (plan status, a now table, merges, releases, the next three briefed, disk and builds); the plainer sit-rep suits one agent at a time. Use when the user asks for a sit-rep, a "now and next", a status-and-housekeeping pass, or to set either up as a loop or automation.
---

# Sit-rep

Two recurring prompts keep a long session moving. Both live in the workplan skill's templates:

- **`~/.agents/skills/workplan/templates/now-and-next.md`:** for a session running several lane agents at once (see the lanes skill). Its job is throughput, meaning net new code landing on main. It runs plan status, a now table, merges and releases, and keeps the next three slices briefed.
- **`~/.agents/skills/workplan/templates/sitrep.md`:** for a session with one agent at a time. It covers status, finished agents, stuck work, the machine, records and the queue.

## Run one now

1. Pick the template that fits the session, and read it.
2. Fill its brackets from the repo:
   - the repo path;
   - the disk floor;
   - the queue, taken from `node plan/plan.mjs status` and the decision log's order;
   - the tools not to touch.
3. Do what it says, in order, then report in its format: 3 to 6 short lines, and "all green" only when the audit is clean.
4. Restate every question waiting on the user in full.

## Schedule it

- **Claude Code:** `/loop <interval> <filled prompt>`, or CronCreate within the session. A session cron dies with the session. The sit-rep template's "Keeping the loop alive" section shows how to recover its prompt from the transcripts.
- **Codex:** create an automation with the filled prompt as its body and an `rrule` such as `FREQ=MINUTELY;INTERVAL=20`. Pause it by setting `status = "PAUSED"` in its `automation.toml`.
- **Usage:** stop or pause the loop when the user asks for a handoff or to stop all work. A loop left running keeps waking a session that should be idle.

## Harness differences

`~/.agents/skills/workplan/references/harness.md` maps each mechanism these prompts name onto Claude Code and onto Codex: background commands, agents, messages, resumes and recurring prompts.
