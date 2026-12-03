# Now-and-next prompt

A recurring prompt for a session that runs several builder agents at once, set with `/loop` or a cron in Claude Code, or a Codex automation, every 20 minutes or so. Its job is throughput: net new code landing on main. Reporting comes second. Fill in the brackets and drop lines that don't apply. The plainer sit-rep (`templates/sitrep.md`) suits a session with one agent at a time.

It assumes the working rules below. Put them in the agents' standing rules file, and point each brief at it.

- **Lanes.** Agents work in a fixed pool of long-lived worktrees, each with its own warm build directory (the lanes skill covers setup, renames and cleanup). A new assignment takes a free slot and starts its branch there from main. Never create a fresh worktree for an agent. Cargo, and most build tools, fingerprint by absolute path, so a new path rebuilds the whole workspace cold.
- **Land in slices.** Each agent lands something within about 45 minutes. Complex work may take 2 hours. Longer than that is a rabbit hole, unless the work is new territory or a gnarly part of the code.
- **Test once per slice.** The agent merges main into its branch first, runs its scoped tests once on that merged tree, pushes, and reports the sha. It never tests, merges, then tests again.
- **Merge without rebuilding when possible.** If main hasn't moved since the agent merged it, the root merges and pushes with no build. If main moved, the root merges and runs one quick check, never the tests again, and pushes only if the check passes.
- **Waiting.** Nobody waits with sleep, `tail -f`, `grep -m1` or repeated greps. Long commands run in the background, and the agent ends its turn.

```text
Now and next for <goal or decision id>: <the goal in one line>. Optimise for net new code landing in <main branch>. Take the time to think. Don't just run shells and answer fast.

1. Now: every background task, in one table. For each agent and background shell: what it's delivering, its state (working, waiting, stalled or finished), the evidence, and minutes since its last landed slice. An agent's evidence is its last 2 or 3 transcript steps. A shell's evidence is the tail of its output and its live CPU.
   - Put these first, and fix them at once: stalls; polling loops (tail -f, grep -m1, sleep, repeated greps); an agent queued on its own build lock; a tool's child process that is defunct or stuck in uninterruptible I/O; orphaned processes (parent pid 1).
   - Before calling a slot idle or misbehaving, map each build process to its worktree and build directory. Build processes from other sessions on the machine are not yours to stop.
2. Ponder what's slow. Run the /ponder skill on each of these, one at a time, against the real evidence (the transcript, the processes, CPU and I/O, the git state):
   - every agent past 45 minutes without landing a slice;
   - every <visual verification tool> session starting or building past 15 minutes;
   - every shell or build running past 30 minutes;
   - anything that looks stuck.
   Settle whether it is making progress and what it actually waits on. Decide whether cutting the slice smaller, landing what's green, stopping and restarting, moving it to another slot, or ending it gets net new work into main sooner. Act on the decision, and say what you decided and why.
3. Shipped since the last check: merges to <main branch>, with their issue numbers, and the session's merges per hour.
4. Next: the ready queue. Keep three assignments briefed ahead, in this order:
   <1. the highest-priority area>
   <2. ...>
   <n. ...>
   When a slot frees, launch the next assignment within a minute:
   - Never create a fresh worktree. Use a free slot, <slot names> with <their build directories>.
   - The agent starts its branch inside the slot from the latest <main branch>.
   - Brief it from templates/brief.md, with about 45-minute slices: merge main first, test once, push.
   - Rename an old worktree into the next free slot name only when its agent has finished and the slot is clean.
5. Test once per slice. Agents merge main first, run their scoped tests once, then push. Never ask an agent to rerun its tests after merging.
6. Merge reported slices at once. If main hasn't moved since the agent merged it, merge and push with no build. If it moved, merge, then run <merge check script>, which pushes only on a pass. Never push past a failed check, and refuse a tree with conflict markers. Batch the plan records every few merges.
7. <Visual verification tool>: check its sessions. Only one session may start or build at a time, because concurrent starts fight for CPU and I/O. Give out the next turn when none is starting or building. A session that shows "starting" or "building" with no compiler running and a defunct child gets sampled, then stopped. Landing a finished slice comes before screenshots.
8. Disk: check free space on <build volume>. Pause the newest builder under <10> GB free. Don't run large disk jobs, such as copies, deletes or searches over build caches, during a build wave.

Report briefly: the now table, what you pondered and decided, what shipped, and the next three. Put design calls to the Oracle (references/oracle.md).
```

## What each part prevents

These failure modes each cost hours in practice.

- **The now table with evidence:** a status that says "running" while the process waits on a lock, a dead child or the network. Transcript tails and process CPU show the difference.
- **Ponder at 45 minutes:** slices that drift into multi-hour rabbit holes, and the opposite mistake of interrupting a build that is nearly done.
- **Three briefed ahead:** a freed slot sitting idle while the root writes the next brief.
- **Test once, merge without rebuilding:** each slice paying for the same tests two or three times. On a slow disk every extra run costs 10 to 30 minutes.
- **Fixed slots with warm build directories:** cold rebuilds of the whole workspace for every new agent.
- **One start at a time for heavy tools:** concurrent starts that each take more than twice as long.
- **Push only on a passing check:** a push chained after the command that printed the result rather than after the check, so a failed check still pushed.
