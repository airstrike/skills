---
name: lanes
description: Run several builder agents in parallel on one machine through a fixed pool of long-lived worktree lanes (wt-01 to wt-04), each with its own warm build directory (target-01 to target-04), instead of a fresh worktree per agent. Covers why lanes beat fresh worktrees, setting the pool up, starting each assignment in a free lane, keeping one build per lane, renaming an old worktree into a lane, the stale caches a rename leaves, how the root merges lane work cheaply, and cleanup. Use when dispatching implementation agents that compile a large workspace, when a new agent's first build is slow, when choosing where an agent should work, or when the user asks for /lanes. Pairs with the workplan skill's now-and-next prompt, which assumes lanes.
---

# Lanes

A lane is a long-lived git worktree with its own build directory, reused by one agent after another. A session keeps a fixed pool of them, usually four: `wt-01` to `wt-04`, each paired with `target-01` to `target-04`. Every new assignment takes a free lane and starts its branch there. Nobody creates a fresh worktree for an agent.

## Why lanes

- **Builds are keyed by absolute path.** Cargo fingerprints each workspace crate by its source path. A worktree at a new path rebuilds every workspace crate from scratch, even with a copied or shared target. On a large workspace that's a cold build of tens of minutes per agent, and more on a slow disk.
- **A lane stays warm.** The next agent in the same lane changes only what its branch changes, so its first build is incremental.
- **A fixed pool caps contention.** Four lanes means at most four builds compete for CPU, memory and disk. On a slow external disk, even four is the ceiling. More builders make each one slower, not the session faster.
- **One build directory per lane.** Two worktrees sharing a target collide on path crates and serve each other stale artifacts, and every build waits on the other's lock.

## Set up the pool

1. Choose the count from the machine. Four suits a laptop with fast storage. Use fewer on a slow or external disk.
2. Create each lane once, from the main branch, beside the main checkout:

   ```bash
   git worktree add ../wt-01 -b lane/wt-01 origin/<main>
   ```

   Its build directory is `../target-01`. Agents pass it as `CARGO_TARGET_DIR`, or the lane's local build config names it. Never commit a build-dir override.
3. Warm each lane with one build of the workspace before the first agent arrives, if time allows. Otherwise the first agent pays for it once.
4. The main checkout keeps its own default build directory, used only by the root's merge checks. Never borrow a lane's directory for those, or a lane agent and the root wait on each other's lock.
5. Write the lane names and their directories into the agents' standing rules file.

## Start an assignment in a lane

1. Pick a free lane: no agent running in it, no build process on its directory, and a clean tree with no uncommitted files and no stash of its own.
2. Start the branch inside it from the latest main:

   ```bash
   git -C ../wt-0N fetch origin && git -C ../wt-0N switch -c <branch> origin/<main>
   ```

3. The brief names the lane path, the build directory, and the rule that the agent uses no other worktree or directory.
4. Keep three assignments briefed ahead, so a freed lane refills within a minute.

## Rules inside a lane

- **One build at a time per lane.** Chain test passes in one background command with `&&` or `;`. Never start a second cargo run on the same directory while one is running, because it only queues on the lock.
- **Wait without polling.** Long builds run in the background, and the agent ends its turn. No `sleep`, `tail -f` or repeated greps.
- **Never stash.** The stash list is shared by every worktree of the repository, so a stash in one lane shows up in every other, and `git stash pop` in one lane can apply another branch's stash. Commit work in progress to the lane's branch instead.
- **Format only touched files,** with the formatter told not to follow module declarations into untouched files (for rustfmt, `--config skip_children=true`).
- **Land in slices.** Merge main into the branch first, run the scoped tests once on that tree, push, and report the sha. Each slice should take about 45 minutes, and up to 2 hours for complex work.
- **Leave the lane clean** when the assignment ends: everything committed and pushed, no stash, no background build left running.
- **Freeze a lane while a file-watching runtime builds from it.** Rawr, for example, restarts its whole preparation when a source file changes mid-build, so an edit, format, checkout or merge in that worktree keeps it "building" for good. Make no changes in the lane while the session is starting or building. Wait for it to report running, or stop it. A long-lived follow-along session gets its own worktree, advanced to main only while the session is idle or running, never mid-build.
- **Heavy runtime tools take turns.** When agents launch the app or another heavy tool against their lane's directory, only one may be starting or building at a time. The others wait for the root to hand out turns. No cargo runs on a lane's directory while that lane's tool session builds.

## Merging lane work

- If main hasn't moved since the agent merged it, the root merges with `--no-ff` and pushes with no build at all. The branch already contains main, and its tests ran on exactly what lands.
- If main moved, the root merges and runs one quick check in the main checkout, never the tests again, and pushes only if that check passes. Put the push inside the check script, so a failed check can't push.
- The check refuses a tree containing conflict markers.
- When two lane branches are ready together and touch different areas, merge both and run one check for the pair.

## Renaming a worktree into a lane

An older per-agent worktree can join the pool when its agent has finished and its tree is clean:

```bash
git worktree move ../wt-old ../wt-0N && mv ../target-old ../target-0N
```

The first build after a rename recompiles the workspace crates, because their path changed. A rename also leaves caches that still name the old absolute path:

- **CMake-based build scripts** (any `-sys` crate that runs CMake) cache their build directory. The next build fails with a CMake error about a changed source or build directory. Delete that crate's build-script output, `target-0N/debug/build/<crate>-*`, and build again.
- **Tool stores keyed by project path,** such as a runtime tool's per-project folder inside the build directory. They keep folders for the old worktree name. They're stale clutter, so delete them in a quiet window.

Search for the old directory name across the renamed build directory once, right after the rename, and clear what turns up before the next agent builds there.

## Cleanup

- Ponder any deletion before doing it (the ponder skill): is the space actually needed, will deleting free anything under copy-on-write, and what rebuild or evidence does it cost? Usually the answer is to keep it, and to slow the builders if space really runs short.
- Keep the lanes themselves and their warm directories. They are the point.
- Copy-on-write clones share blocks. Cleaning a source directory that others were cloned from frees little.
- Never run big copies, deletes or searches over build directories while lanes are compiling. They compete with the builds for the same disk.

## Reporting

Lane state belongs in the recurring check, which is `templates/now-and-next.md` in the workplan skill. That check lists each lane's agent, its branch, its last landed slice, and whether any lane sat empty or waited on the root.

## Incremental caches grow without bound

A lane's `debug/incremental` keeps one session for every crate, feature set and test target it has ever built. On 2026-11-22 the four lanes held 52 to 68 GB of incremental output each, about 244 GB in all, and the drive fell to 635 MB free.
- **When a lane changes assignment, clear its `debug/incremental` first,** while nothing is compiling there. Compiled dependencies in `debug/deps` stay, so only the workspace crates rebuild.
- **When the disk is low, clear the incremental cache of the idle or lowest-priority lane** before pausing any builder. It's a lossless cache.
- **Never run `du` over a whole target during a build wave.** Size `debug/incremental` alone.
- **Run `cargo test` with `CARGO_INCREMENTAL=0`.** Tests run once per slice, so their incremental sessions are rarely reused, and they made up most of the growth. Keep incremental on for `cargo check`, where the edit loop is.
- **Never squash, reset or rebase a lane branch onto origin/master.** Lanes share refs, so a fetch in another lane moves origin/master between your merge and your squash. The squash then puts your tree on a newer master, and master's newer work reads as reverts. This happened twice on 2026-11-22. Merge origin/master into the branch instead.
- **Before checking a merge, read its diff stat against the first parent** (`git diff --shortstat HEAD^1 HEAD`). Deletions far beyond what the agent reported mean the branch reverts master work.

## Style guides
Every lane assignment requires reading `~/inboard-ai/guides/RUST_STYLE.md` and `~/inboard-ai/guides/OPAQUE.md` after planning and before coding, and checking the diff against them before pushing. The root checks for the obvious violations at merge.

## Claude Code and Codex

This skill runs in both harnesses. `~/.agents/skills/workplan/references/harness.md` maps the mechanisms it names (background commands, agents, messages, resumes) onto each.
