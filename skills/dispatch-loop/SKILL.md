---
name: dispatch-loop
description: Run a multi-commit plan to completion using subagents, with cron-based heartbeat, self-grading confidence flow, stall recovery, and end-of-phase notify. Use when the user has a mid-to-large plan (multiple commits, named or implicit) they want executed sequentially while they're AFK or otherwise hands-off. The skill dispatches each commit to a subagent, reviews the result, escalates to a 2nd-opinion agent on low confidence, asks the user (AskUserQuestion, which reaches their phone through Remote Control) on genuine breakdown, and notifies on completion. Hands the user a /goal line so the run can't stop early. Do NOT use for one-off commits, exploratory work, or sessions where the user is watching every step.
argument-hint: "[plan-doc-path | inline plan description]"
---

# /dispatch-loop

Run a multi-commit plan autonomously with subagents. Use when the user is AFK
and has a plan large enough that you'd otherwise sit waiting between commits.

## Codex execution adapter

The workflow below originated in Claude Code. In Codex, apply these mappings
wherever its older tool names or lifecycle wording appears:

- `Agent` / `Task` spawning means the available collaboration subagent tools.
  Keep the root turn active, use completion messages or `wait_agent`, and
  continue the plan. Do not end the turn merely because an agent was spawned.
- `TaskCreate`, `TaskUpdate`, `TaskList`, and `addBlockedBy` mean the existing
  plan's status tracking. Preserve the project's plan tooling and schemas;
  do not invent unavailable tools or bypass a repository plan apply command.
- `CronCreate`, `CronList`, and `CronDelete` mean Codex's `automation_update`
  heartbeat workflow, only when the user requested recurring or unattended
  follow-up. An ordinary implementation request does not authorize scheduling.
  Keep unchanged/non-actionable heartbeats quiet and retire the heartbeat at
  completion. Use the actual automation tool schema, not the legacy cron API.
- Notification / `PushNotification` / `AskUserQuestion` steps mean a concise
  chat update or the configured automation notification. Never send SMS or
  place calls: that route (the Vonage `notify-me` skill) is retired.
- The `/goal` steps are Claude Code only (a user-typed stop condition).
  In Codex, skip them; the plan's checklist still records progress.
- Do not select Claude model identifiers (`haiku-4-5`, `sonnet-4-6`, `Opus`).
  Inherit the current model unless the user asks for an available override.
- Read `AGENTS.md` and current project rules first. They control testing,
  issue tracking, commit policy, and decision records over historical examples.
  Use `~/.claude/guides/` for the shared style guides; these are real paths.
- Plans live in `.agents/` (`.agents/minimap/`, `.agents/map/`). In a project, `.agents/` is the real folder, and `.claude/` and `.codex/` are always symlinks to it (`ln -s .agents .claude`, `ln -s .agents .codex`). If either is missing, create the link. If either is a real folder, tell the user and offer to move its contents into `.agents/` and replace it with the link; never do that silently.

## When the user invokes

User typed `/dispatch-loop <args>`. Treat the args as one of:

1. **Path to a markdown plan** (e.g. `MAP_PHASE_9.md`,
   `.agents/minimap/foo.md`, `.agents/map/foo/MAP_PLAN.md`, `/abs/path/plan.md`).
   Read it, look for commit groups (any of: `## P1 — …`, `### C1 — …`,
   `### Phase N — …`, `## Step 1`, numbered subsections, etc.). Extract a
   list of (label, scope, files) tuples.

   Shorthand resolution: if the literal arg doesn't resolve to an existing
   file, try `.agents/minimap/{arg}.md` then `.agents/map/{arg}/MAP_PLAN.md`
   before giving up. Plans live in `.agents/`. In a project, `.agents/` is the real folder, and `.claude/` and `.codex/` are always symlinks to it (`ln -s .agents .claude`, `ln -s .agents .codex`). If either is missing, create the link. If either is a real folder, tell the user and offer to move its contents into `.agents/` and replace it with the link; never do that silently.
2. **Inline description** of the plan (the user typed prose). Treat it as the
   plan; ask clarifying questions if needed.
3. **Empty / "go"**. Look for the most recent plan file across
   `.agents/map/*/MAP_PHASE_*.md` and `.agents/minimap/*.md` (most recent
   by mtime). If none, ASK the user where the plan lives.

If the parsed plan has no clear commit boundaries, **ASK** before proceeding —
"What's the unit of work? Each numbered step? Each H3 heading? Tell me how
you want this split into commits."

Do not silently invent boundaries.

## Step 1 — Bootstrap

Before dispatching anything:

0. **The goal.** A `/goal` keeps the session working toward its condition,
   so the run cannot stop early between phases. Only the user can set one:
   no skill, tool or hook can run `/goal` (or any built-in command). So:
   - Take the plan's goal line (minimap and map plans carry a `**/goal**:`
     line under `## Goal`), or write one from the plan's phases if it has
     none.
   - The goal's evaluator is a small model that sees only the conversation.
     It cannot read files, so the condition must name checks you will run
     and print, e.g.: "Every `- [ ] Phase N` box in `<plan>` is ticked (the
     orchestrator has shown `grep -c '^- \[ \]' <plan>` printing 0), every
     phase's commit appears in `git log --oneline <BASE_SHA>..HEAD`, and
     `git status --short` printed nothing."
   - Show the user the exact line to paste, `/goal <condition>`, and say
     it's optional: the run works without it, but with it the session can't
     end early. If a goal is already active (the user ran `/goal` first),
     skip this. Don't wait for the paste: carry on with the bootstrap.
   - Step 7 runs those same checks so the evaluator sees them pass, and the
     goal clears itself.

1. **Confirm a clean working tree** (`git status --short`). If dirty, see
   "Stall recovery" below — the dirty state may be ongoing user/agent work.
   Do NOT revert.
2. **Note current HEAD** as the phase's base SHA. You'll diff against it at
   the end and reference it in dispatch preambles.
3. **Suggest** creating a TaskCreate task per commit-group with `addBlockedBy`
   chaining to enforce strict-sequential. **Not required** — for casual
   projects, you can track inline. Suggest it once, accept the user's
   preference (or proceed with TaskCreate by default if they're AFK).
4. **Arm the heartbeat cron** (see "Heartbeat" below). One cron job per
   `/dispatch-loop` invocation; it auto-cancels at completion.
5. **If the user is going AFK, check they can be reached.** Pushes and
   questions reach their phone through Remote Control (`/remote-control`)
   with the Claude app installed. In `/config`, "Push when Claude decides"
   covers `PushNotification`, and "Push when actions required" covers
   `AskUserQuestion`. Mention this once, in one line, if they haven't
   already set it up. Never use SMS or phone calls.
6. **Dispatch the first commit's agent** in background (`run_in_background:
   true`). End the turn — the agent's completion notification or the cron
   firing will resume you.

## Step 2 — Per-commit dispatch

For each commit-group:

1. Mark the corresponding TaskList task `in_progress` (if you set up tasks).
2. Spawn an Agent with the dispatch preamble (see template below) tailored
   to the commit's scope. `run_in_background: true`. End the turn.
3. When the agent's `<task-notification>` arrives:
   - **status: completed** → orchestrator review (Step 3).
   - **status: failed** → stall recovery (Step 4).

## Step 3 — Orchestrator review (after each agent)

ULTRATHINK and self-rate confidence 1-10. Read the agent's diff yourself
(`git show <sha>`); cargo-check / clippy passing is necessary but not
sufficient. Per `feedback_semantic_review`: assume 1-2 mistakes exist.

Check for: composite type names, wildcard `_ =>` arms in newly-added match
expressions, `unwrap()` in production code, banner comments, train-of-thought
comments, scope creep, refactoring beyond what was asked.

Then route on YOUR confidence (not the agent's self-rating — the agent often
under-rates its own work; you're the orchestrator):

- **≥8** → mark task `completed`, dispatch the next commit. End turn.
- **6-7** → spawn a 2nd-opinion general-purpose agent (Step 5). End turn.
- **≤5** → ask the user (Step 6). End turn.

**Clean up before dispatching the next phase.** Even when a commit
clears review (≥8 or 2nd-opinion verdict A), if you surfaced specific
concrete objections — lossy round-trips, latent footguns, layout
deviations from the brief — prefer resolving them NOW rather than
carrying them forward as "heads-up" debt in the end-of-phase report.
Compounding known objections across phases makes later review harder
and often blocks the user when they return. Two shapes:

- **Inline**: if the fix is concise (~10 LOC, single file, no design
  question), do it yourself in a follow-up commit. Commit message
  describes the code change, not the process — e.g.
  `fix(branding): preserve Token::Ref binding when opening band fill
  picker`, not `chore: address phase 3 self-review objections`. Don't
  go big — if you'd touch >2 files or need to think, dispatch instead.
- **Cleanup subagent (a "phase N.5")**: spawn a tight agent (model
  `haiku-4-5` or `sonnet-4-6` — faster/cheaper than Opus for narrow
  cleanup), scoped explicitly to the objections list, with a trimmed
  read-list (no full guides) and a cap of ~150 words in the brief.
  Background-dispatch it like a phase; expect a fast turn-around.

Goal: land each phase at 9-10/10 before the next agent starts. The
heads-up debt list at end-of-phase should be reserved for things that
genuinely require user judgment (model-shape changes, scope questions),
not concrete fixes the orchestrator could have closed out.

**If the plan has a checklist** (minimap files in
`.agents/minimap/{slug}.md`, or a map plan with one),
after a commit clears review at ≥8 confidence, also flip the corresponding
`- [ ] Phase N` → `- [x] Phase N` in that file. One Edit call alongside
the per-commit task update. If the plan file is gitignored (`.agents/` often
is), the box is the only record of progress, so never skip it.

## Step 4 — Stall recovery

When `<task-notification status=failed>` arrives (typically "Agent stalled:
no progress for 600s"):

1. **Inspect the working tree.** `git status --short` to see what's modified.
2. **Discern the source of the dirty state:**
   - **Stalled agent's partial work** (most common after a stall): files in
     the scope of the brief, no in-flight commits since the dispatch SHA.
     → orchestrator picks up: read the diff, finish the work locally
     (small remaining edits) or re-dispatch with a tighter brief if the
     work is barely started.
   - **Pre-existing user / other-agent work** (modified files outside the
     brief's scope, untracked files unrelated to the task): leave alone.
     **Do not revert.** Re-dispatch the original brief with instructions
     to use only `git add <specific-paths>` so the unrelated dirty state
     doesn't get caught up in the commit.
   - **Mixed**: try to commit the in-scope work locally; leave out-of-scope
     files alone.
3. After recovery, treat the resulting commit as if the agent had reported
   it — apply Step 3 confidence routing.

**Never revert files unilaterally.** When unsure, leave the file alone and
re-dispatch with explicit per-path `git add` instructions.

## Step 5 — 2nd-opinion agent

Spawn a `general-purpose` Agent with:

- Briefing: the original commit's scope, the 1st agent's diagnosis + fix
  shape, the specific concerns YOU have after reading the diff.
- Reading list (full): the project's CLAUDE.md (or AGENTS.md), the
  relevant feedback memories, and for Rust projects only
  `~/.claude/guides/OPAQUE.md` and `~/.claude/guides/RUST_STYLE.md`.
- Concrete asks: 1-3 specific questions about the diff. Verdict format:
  A (land as-is) / B (request changes, with file:line) / C (escalate) /
  D (revert + redispatch).
- Confidence rating (1-10) at the end.

Run the 2nd opinion in foreground (NOT background) — you need its verdict
to decide before the next commit. Time-box ~600 words.

After the 2nd opinion returns:

- **2nd-opinion confidence ≥7** + verdict A → land as-is, dispatch next.
- **2nd-opinion confidence ≥7** + verdict B → make the requested changes
  yourself (small) or re-dispatch the 1st agent with the change list.
- **2nd-opinion confidence ≤6** → ask the user (Step 6). Genuine
  breakdown: two agents disagree or are jointly uncertain.

## Step 6 — Ask the user (breakdown trigger)

Ask the user when:

- Both 1st and 2nd-opinion agents return ≤6 confidence on the SAME commit, OR
- The same commit has stalled twice (two `failed` notifications in a row), OR
- The orchestrator hits a design decision genuinely outside the plan (per
  `feedback_no_quick_fix` — root-cause and propose, don't patch tactically).

How:

1. In the chat, lay out the issue, what you investigated, the candidate
   solutions you considered, and your own recommendation.
2. Send one `PushNotification` (under 200 characters, leading with the
   decision needed, e.g. "dispatch-loop paused: Phase 4 needs a call on X").
3. Ask with `AskUserQuestion`: the decision as one question, 2–4 options,
   your recommendation first. With Remote Control connected, the question
   reaches their phone and stays open for their answer, so they can decide
   from wherever they are.
4. Act on the answer and carry on. Don't start the next commit while the
   question is open.

Never use SMS or phone calls; the old SMS route is retired.

## Step 7 — End-of-phase

When all commits in the plan are landed (and reviewed at ≥8 confidence):

1. `CronDelete` the heartbeat (use `CronList` to find its ID).
2. Run a final `git log --oneline <base-SHA>..HEAD` to summarize.
3. **Show the goal's checks passing** if a `/goal` is active: run and show
   `grep -c '^- \[ \]' <plan>` (0), `git log --oneline <BASE_SHA>..HEAD`, and
   `git status --short` (empty). The goal's evaluator only sees the
   conversation, so this is what lets it clear.
4. **`PushNotification`** with: phase name, commits landed, branch, base SHA.
   Keep under 200 chars. Any surfaced debt goes in the chat message, not the
   notification.
5. End the turn.

## Heartbeat (cron)

Arm via `CronCreate` with:

- **Schedule**: every 30 minutes, OFF the herd minute. Pick from
  `[7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53]`. Use two values
  30 minutes apart (e.g. `13,43 * * * *` or `17,47 * * * *`).
- **`recurring`: true**. Auto-expires after 7 days; you'll cancel sooner via
  Step 7.
- **`prompt`**: see template below.

The cron only fires while the REPL is idle, so it never interrupts an
in-flight tool call. In practice it's a safety net — primary chain progress
is driven by agent completion notifications. The cron catches you only when
something silently broke.

### Heartbeat prompt template

```
Dispatch-loop heartbeat. Autonomous mode — user is AFK. Do this:

1. Run `git status --short` — must be clean. If dirty, see Step 4 of the
   /dispatch-loop skill (stall recovery): discern source, commit if
   in-scope, leave alone if out-of-scope. NEVER revert.
2. Run `git log --oneline <BASE_SHA>..HEAD` to see what's landed.
3. Run TaskList. Identify any task with status `in_progress`.
4. If any task is `in_progress` AND the dispatched agent is still running:
   do nothing, end turn. The notification mechanism will resume you when
   the agent completes.
5. If all phase commits are `completed`: run /dispatch-loop's Step 7
   (end-of-phase teardown — CronDelete this job, show the goal's checks,
   PushNotification with summary).
6. If there's a `pending` task with no `blockedBy` dependencies: dispatch
   the next commit's agent per the dispatch preamble. Mark the task
   `in_progress` first. Run agent in background. End turn.

Confidence flow per /dispatch-loop:
- ≥8: dispatch next.
- 6-7: spawn 2nd-opinion agent in foreground; route per their verdict.
- ≤5: lay out the issue + investigation + options in the chat, then
  PushNotification and AskUserQuestion (Step 6). Never SMS.

Forbidden: cargo test, cargo clippy as standalone steps (pre-commit hook
handles), --no-verify, --amend, find/glob disk-wide, filing GH issues for
surfaced debt unless explicitly authorized.
```

Substitute `<BASE_SHA>` with the actual base SHA at bootstrap time.

## Agent dispatch preamble

Use as the prompt for each commit's Agent invocation. Substitute
`<COMMIT_LABEL>`, `<SCOPE>`, `<FILES>`, `<HEAD>`, `<PROJECT_PATH>`.

```
ULTRATHINK throughout this task. <COMMIT_LABEL> of the dispatch-loop run
on <PROJECT_PATH>.

Read first, in this order:
1. <PROJECT_PATH>/CLAUDE.md (or AGENTS.md / README — whatever the project
   uses for agent-readable conventions). Its rules win over anything below.
2. Rust projects only: ~/.claude/guides/OPAQUE.md and
   ~/.claude/guides/RUST_STYLE.md (full). Other languages: skip these.
3. The plan document for this dispatch-loop run.
4. <PROJECT_PATH>/.claude/projects/.../memory/MEMORY.md if present
   (skim feedback files referenced in the plan).

Scope: <SCOPE>
Files in scope: <FILES>

Verification (DO ONLY THESE):
- The project's quick-check command, as its conventions file names it
  (e.g. `cargo check --message-format=short --quiet -p <relevant-crate>` in
  Rust, `bun run check` in a TypeScript project). Use the plan's exit checks
  when it names them.
- DO NOT run the full test suite (slow per feedback_agents_no_test)
- DO NOT run linters as standalone steps (pre-commit hook handles)
- DO NOT pipe build output through grep/tail/head per
  feedback_cargo_check_raw
- DO NOT over-run the build check — once per commit AT MOST.

Self-review (mandatory before commit):
After build is clean, ULTRATHINK again. Per feedback_semantic_review and
feedback_agent_self_review, assume 1-2 mistakes exist. Look for:
- Composite type names — module paths only
- Wildcard `_ =>` arms in newly-added match expressions
- unwrap() in production code
- Stale chain-of-thought / banner comments (delete on sight)
- Imports per the project's style guide
- Functions you simplified or rewrote during the move (revert per
  feedback_no_rewrite)
- Scope creep — did you change anything outside <FILES>?

Forbidden:
- Type aliases as transition shims (no backwards compat by default)
- Filing GH issues for surfaced debt (default off — flag in commit body)
- unimplemented!() / todo!() placeholders
- "Claude" or "Co-Authored-By" lines in commit messages (commit hook
  rejects them in some projects)
- --no-verify, --amend (recommit on hook failure, don't bypass)

Commit:
- Conventional commit per the project's convention
- `git add` explicit file paths, not `git add -A`
- Pre-commit hook runs fmt + lint automatically; if it fails, fix and
  create a NEW commit (do not amend)

Report back (concise, ~300-400 words):
1. Commit SHA(s).
2. Confirm build clean.
3. Design choices made (with rationale).
4. Self-review issues found and fixed.
5. Diff size: `git diff --stat <HEAD>..HEAD | tail -1`
6. Out-of-scope debt observed (FLAG in commit body — do NOT file as
   GH issues unless explicitly authorized).
7. Confidence rating (1-10) with rationale.

If you hit a real design decision NOT covered by the plan, STOP and report
back. Per feedback_no_quick_fix, root-cause and propose; don't patch
tactically.

If you stall on the build / cargo / hook, report what's stuck. Don't loop
on `--no-verify` or `cargo clippy --fix --allow-dirty` more than once.

Working directory: <PROJECT_PATH>.
HEAD: <HEAD>.
```

## Push policy

Default: **commit-only, hold locally**. Do not `git push`.

If the user passes `push: true` (or asks at bootstrap), try `git push origin
<branch>` after each commit. If the pre-push hook fails for reasons unrelated
to the commit (transitive `cargo audit` advisories, network errors, GitHub
rate limits), note it in the chat and continue with subsequent commits
without pushing. Do NOT bypass with `--no-verify` unless the user explicitly
authorizes for a specific failure mode. The user can push manually at the
end.

## Issue filing policy

Default: **don't file GH issues for surfaced debt**. If an agent or the
orchestrator surfaces something out-of-scope:

- For debt that fits in a near-term phase: flag in the commit body as
  "Out-of-scope debt observed:" and let the user see it in the
  end-of-phase summary.
- For genuinely far-future work that shouldn't sit in commit bodies: the
  user can opt in by saying "file as issue" — until then, prose in the
  handoff.

This default reverses on a per-invocation flag (e.g., the user typing
`/dispatch-loop foo.md file_issues:true`).

## Open questions to ask if unclear

If, at bootstrap, ANY of these are ambiguous, ASK before dispatching the
first agent:

- "What's the plan?" (if no clear input)
- "How do you want this split into commits?" (if the plan has no obvious
  boundaries)
- "Push or hold local?" (if the project has a pre-push hook that might
  block)
- "File issues for surfaced debt?" (if you sense the project tracks this
  way historically)

Don't ask everything; ask only what's genuinely blocking.

## Re-entry

If `/dispatch-loop` is invoked when some commits already landed (e.g. the
user resumed a prior session), pick up where it left off:

1. Read TaskList — find the first `pending` task with no open `blockedBy`.
2. Note the current HEAD as the resume base (NOT the original base from a
   prior run; just the most recent commit).
3. Skip Step 1's bootstrap; jump to Step 2 dispatch.
4. The cron from a prior run is gone (session-only); re-arm.

If TaskList is empty / inconclusive: ASK the user "where did we leave off?"

<CRITICALLY_IMPORTANT>

## Best Practices

### 1. Every agent reads the full /iced skill

The full `~/.claude/skills/iced/SKILL.md`, which opens with the mental model (formerly the `ICED.md` guide) and covers TEA composition, `Action<I, M>` + `.map()`, view extraction levels, iced API conventions, and pitfalls.

```
Read first, in this order:
1. ~/.claude/guides/OPAQUE.md (full).
2. ~/.claude/guides/RUST_STYLE.md (full).
3. /Users/andy/.claude/skills/iced/SKILL.md (full — TEA composition, ...)
4. /Users/andy/projects/inboard/CLAUDE.md.
```

### 2. Carry forward established patterns from prior phases

Don't let the next agent rediscover decisions made earlier. Explicitly list them:

```
## Context from prior phases — IMPORTANT

Established patterns you MUST follow:
- The chat cell returns `Action<Instruction, Message>`. Parent `.map(Message::Ai)`.
- `ai::Write` is re-exported through the local `wizard/ai` module.
- `Instruction::Writes(Vec<..>)` batches multiple writes per turn.
- No `use foo as bar` aliases. If modules collide, re-export.
- No deep paths (>2 `::`). Import the parent module.
- `cargo fmt` before committing — the pre-commit hook rejects unformatted code.
```

### 3. Not every update needs Instructions

Pass `&mut` down when it makes semantic sense. The return shape is case-by-case:

```
**Design guidance from the user:**
- Not every `fn update` needs to return `Instruction`. Pick the narrowest fit:
  `Action<I, M>`, `Task<Message>`, or `()`.
- Passing `&mut` references down through `fn update` is OK when the
  descendant naturally owns that concern. It's about separation of concerns.
- Don't mechanically bounce everything through Instructions.
```

This led to `push_note(&mut self)` and `set_pending_context(&mut self)` on `ai::State` instead of constructing Messages.

### 4. No manually constructed child Messages

Grep for `Message::Foo(child::Message::Bar(...))` — it's an anti-pattern:

```bash
grep -rn 'Message::.*Message::' src/workspace/screen/home/wizard.rs
```

The fix: either `.map()` from a natural source, or add a `&mut` method on the child that the parent calls directly. Example of the smell:

```rust
// BAD: manually constructing child Message + Task::done round-trip
let image_msg = ai::Message::ImageCaptured { tool_use_id, png, tool_results };
let feed_back = iced::Task::done(Message::Ai(image_msg));
```

```rust
// GOOD: dedicated method on &mut child, no Message construction
let task = ai::receive_image(ai_state, tool_use_id, png, tool_results);
action = action.chain(task.map(Message::Ai));
```

### 5. No `use foo as bar` — zero tolerance

```
No `use foo as bar` aliases anywhere. If modules collide,
re-export through the local module or use parent imports.
```

When the pre-commit hook blocked `intent::ai::Write` as a deep path, the fix was re-exporting through the local module:
```rust
// In wizard/ai.rs:
pub use ai::Write;

// In wizard.rs — now just:
ai::Write::Title(title)
```

### 6. Tests must exercise the same code path as the app

I was "guessing blatantly" when tests used cumulative blocks while the live app received incremental deltas:

```rust
// BAD: test sends cumulative text (not what the app sees)
apply_event(&mut state, event_changed(0, text_block("Let me check the current state.")));

// GOOD: test sends incremental deltas (matching the real SSE stream)
apply_event(&mut state, event_text(0, "Let me "));
apply_event(&mut state, event_text(0, "check "));
apply_event(&mut state, event_text(0, "the current state."));
```

The token must carry the delta, not the block:
```rust
fn event_text(index: usize, delta: &str) -> Event {
    Event::ReplyChanged(Update {
        timestamp: 1,
        index,
        block: text_block(delta),         // data block (ignored by our Reply::update)
        token: Token::Talking(delta.to_owned()),  // THIS is what Reply::update reads
    })
}
```

### 7. Read the existing implementation before building a parallel one

When I was patching streaming bugs incrementally, you said "sounds like we're half implementing a wrong version of the chat.rs state machine." The fix: stash, read chat.rs thoroughly, extract the architectural patterns, write a plan, THEN implement.

Key finding: the existing chat uses Token-based `push_str` accumulation in its own `Reply` type — never reads `update.block` for text. Our v1 used `data::Reply` directly and got everything wrong.

### 8. Semantic review, not tooling verification

From the dispatch-loop skill: `cargo check`/`clippy` passing is necessary but NOT sufficient. Read the diff yourself, assume 1-2 mistakes exist:

```
Check for: composite type names, wildcard `_ =>` arms in newly-added
match expressions, `unwrap()` in production code, banner comments,
train-of-thought comments, scope creep, refactoring beyond what was asked.
```

I caught several things agents missed: plan-archaeology comments ("Phase 7"), caller-referencing docs, and the `with_task` → `chain` bug in the fingerprint sweep.

### 9. Verify agent commits actually landed

Agents report "committed at SHA" but the pre-commit hook may have rejected the commit silently. Always check:

```bash
git log --oneline -1   # does it match the reported SHA?
git status --short     # is the tree actually clean?
```

I had to fix and recommit for Phases 5 and 6 because the agents didn't run `cargo fmt`.

### 10. Brief agents to `cargo fmt` before committing

Explicit instruction in every brief:
```
- Run `cargo fmt` before committing
- Pre-commit hook runs fmt + lint; if it fails, fix and create a NEW commit
```

### 11. Be proactive — don't wait to be asked

"I always want you to be proactive." When a task completes, immediately start the next one. Don't present options and wait.

### 12. The orchestrator adds independent value

Don't just relay agent reports. Contribute: catch comment archaeology, spot anti-patterns in the diff, do the fix-pass yourself for small items instead of dispatching another agent, bridge knowledge across phases.

</CRITICALLY_IMPORTANT>

## Input

$ARGUMENTS
