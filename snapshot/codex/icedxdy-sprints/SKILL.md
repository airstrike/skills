---
name: icedxdy-sprints
description: Run a component-by-component shadcn fidelity campaign for icedxdy with a monitor, a configurable roster of sprinters, a durable clipboard, and evidence-backed before and after scores. Use for a requested multi-component sprint or to resume its board.
---

# icedxdy fidelity sprints

The coordinator gives the monitor an explicit list of browser component pages. For “every component,” derive it from the registered constructors in `examples/browser/src/app.rs`. Apply the user's current scope and deferrals. Read the project's `icedxdy-components` and `component-page-fidelity` skills for implementation and comparison methods.

Use medium reasoning effort for the monitor and high reasoning effort for sprinters, including resumed work.

## The monitor's clipboard

Keep one row per registered component in `plan/fidelity/clipboard.md`, with scope, status, sprinter, baseline, latest verified score, evidence link, and commit or verified source revision. Keep deferred rows visible. Record any user-selected scope, target, rubric, and starting revision above the board. Only the monitor edits the clipboard. Store each sprinter's detailed audit, reference URLs, commands, captures and measurements alongside it. Use relative links. Resume the existing board after an interruption, checking revisions and worker status before dispatching.

The monitor picks **one pending component per available sprinter**, reserves the row, tells the coordinator, then spawns or reassigns its owner. Keep the requested number of named sprinters. Use three when the campaign has no configured roster. Each owns one entire component at a time, including its API, example variants, prose, snippets, TOC, and verification. Allocate different widgets to the other slots. When the host limits concurrent workers, rotate or park a sprinter and retain its identity and reservation. Record which agents actually started.

The sprinter sends its baseline and main observed defects **before changing code**, then implements and verifies the component. The monitor updates the row and relays the component, owner, baseline and work in progress to the coordinator. When implementation is complete, the monitor takes custody of the exact candidate commit, score, report, and original owner in `control/reviews/<component>/attempt-<n>.json`. Release the sprinter for the next pending component immediately. Keep the row verifying until the monitor has the required evidence and an independent score. A rejection goes to the original sprinter as their first assignment after their current component. Each sprinter has one active implementation. Relay accepted scores and material differences to the coordinator, who updates the user. A baseline already over target can close with adequate evidence and no code change.

## Source saves

Combine related edits to watched Rust files in one patch when practical, and format only the touched files. Continue necessary product edits in the same worktree. Keep QA probes, logs and captures under ignored plan/fidelity/.

## Product commit scope

Keep QA screenshots, captured upstream pages, evidence scripts, clipboard/STATUS files, monitor receipts and logs under ignored `plan/fidelity/`. Before EVERY product commit, inspect the proposed file list and diff, including every new file and binary. Stage only explicit paths for intended source, product tests, copyable snippets and runtime artwork directly referenced by the application. Verify the staged paths and diff for your explicit path list before committing those paths. No broad git add, force-add, campaign evidence in Git, or changes to another owner’s index entries. Independent reviewers inspect the submitted commit’s actual paths and diff as part of candidate verification.

## Comparable scores

Use a 0.000–10.000 score for both measurements. A normalized target of 0.900 is 9.000 on this scale. For each dimension, inventory the concrete checks applicable to the component and assign each a result of 1 (verified match), 0.5 (observed partial match with a named difference), or 0 (missing, failed or unverified). List justified inapplicable checks separately. Preserve the same checks for before and after. When discovery adds a check, revise both scores using the original revision or original evidence.

| Dimension | Weight | Checks to inventory |
| --- | ---: | --- |
| Visual fidelity | 30% | Matched source/native geometry, text, surfaces, icons, focus, state styling and both themes. |
| Interaction | 30% | Mounted defaults, pointer and keyboard paths, state transitions, timing, repeated actions, disabled states and responsive behavior where applicable. |
| Documentation and coverage | 20% | Every source example, section, copy block, API part and navigation target, aligned with the actual Rust offering. |
| Rust API and copyable snippets | 20% | Public call sites, iced state ownership and messages, compile and behavior of the snippets and examples. |

Multiply each dimension's mean by its weight, sum, and multiply by 10. Display three decimals and compare the **unrounded** score with the target. Scores express coverage of the stated checks. Include meaningful residual differences in each report. A broken principal interaction, missing principal example, uncompilable public snippet or missing source/native comparison keeps the row open. A command exit code alone cannot verify appearance.

## Running the pass

- Start each visual audit in the real component browser through rawr MCP. The monitor keeps one window open across pages and shares the observations and captures with the sprinters. Scroll through the examples below the first viewport, read the labels and body text, and operate a representative control. Inspect the resulting state. For an overlay, follow focus through opening and dismissal. Revisit dark mode periodically and whenever the change involves theme colors.
- Compare with the existing rendered upstream examples for that component and inventory every example and distinct state. Use headless tests for a specific regression, timing, or geometry question. Capture another width when the behavior depends on a breakpoint or clipping. Record the window size with the observation.
- Fix the primitive that owns the observed behavior. Preserve copyable Rust and idiomatic iced semantics. Coordinate shared-file edits with the monitor and verify affected callers. Keep each component commit and its evidence attributable to one owner.
- The clipboard distinguishes pending, reserved, auditing, improving, verifying, accepted, deferred and blocked. A blockage records the attempted verification, concrete failure and next action. The monitor can assign independent work meanwhile. Keep progressing until every in-scope row is accepted, or report exactly which rows require external input.
- At the end, the coordinator verifies the integrated changes, shared-widget regressions, workspace tests and formatting. Reopen any affected row on a regression. Report the board link, accepted/remaining counts, scores and meaningful discrepancies.

## Capture and consultation tools

From the repository, run `python3 <skill>/scripts/native.py <component> --list` to enumerate actual registered preview IDs. Supply `--out`, `--width`, `--height` and optionally `--example` for native light/dark PNGs. This uses the browser's locked Cargo dependencies, default Geist font and headless wgpu. The viewport contains the preview itself; doc chrome, background, asynchronous app messages and input sequences need their own checks. Use the source measurements to choose bounds. Python needs Pillow and the default fonts installed by the browser.

Run `python3 <skill>/scripts/web.py <url> --out <directory>` to capture upstream panels and their computed CSS in light/dark Chromium (Python Playwright + Chromium). Use `--selector` for an iframe's direct document, or start from a locally mounted pinned page. Inspect the images and their geometry. Both tools write independent files so sprinters can run concurrently.

When the user requests an oracle and a material choice remains uncertain, give three independent advisers the same self-contained brief. For this campaign use Codex, headless Claude Opus, and headless Claude Fable 5.2. Write a brief under `plan/fidelity/oracles/<number>-<topic>/` and invoke `python3 <skill>/scripts/oracle.py <brief> --out <directory>`. Keep their original answers. Check CLI-reported model IDs and errors; retry an unavailable voter explicitly. The monitor appends the issue, each attributed vote, decision, rationale and evidence to the clipboard. Assess the evidence when votes differ. Continue independent work during consultation.

## Unattended continuation

A sprinter can ask the monitor to click for them. Add a **MONITOR REQUESTS** section to `plan/fidelity/<component>/STATUS.txt` with the example, desired inputs and expected visible result. Include a theme or window size if relevant. The supervisor links this note into its request; the monitor reads it before driving the real window. The monitor serves all sprinters' visual checks from one rawr MCP session. Reuse that session while the application is current. On a candidate, confirm the intended changes are loaded before verifying the fix. Record the revision, action, visible result, and before/after PNGs. Reviewers reuse the monitor's evidence and the saved upstream captures. If a native interaction fails, return it to the same owner.

Use the registered rawr MCP `screenshot` tool for native captures. The application renders its own PNG, including the title bar, at the window's backing scale. Input coordinates use window points. Use the dimensions and scale returned by rawr when mapping an image position to a click. A covered or offscreen window can still supply a capture. After a Cargo clean, keep the first startup running while it reports build progress and let sprinters work from their saved inventories in parallel.

When rawr cannot launch the locked application, record the first reproducible cause once for all affected components. Leave the affected visual reviews pending and continue independent source and regression work. Retry when the executable, project state or diagnosis changes. Retain completed evidence across the interruption.

Use `scripts/supervise.py` for a finite overnight campaign. The monitor retains the clipboard until handoff. Under `plan/fidelity/control/`, record the permitted child sandbox in `runtime.json`; choose the same or a narrower execution environment than the active workspace. Run `python3 <skill>/scripts/supervise.py --check`, then start one supervisor in the repository. The process writes its PID to `supervisor.json` and progress to `events.log`. When the user requests macOS desktop notices on independent acceptance, set `notify_accepted: true` in this campaign’s `runtime.json`. Each newly accepted disposition triggers one delivery attempt with the component and verified score.

Use the three default lanes or list the requested lane names in the project’s `control/runtime.json` under `lanes`. A scalar lane name follows `sprinter_<name>`. When expanding a running campaign, retain all existing lanes, write one `<lane>.ready` per new sprinter, run preflight, then reload only the supervisor. Existing workers and the shared native window stay live. On an initial transfer, the outgoing monitor confirms each former owner has finished or checkpointed before writing the ready files. Each ready file contains its reserved `component` and may contain a short `note` identifying the edit boundary and shared consumers, or the same slug and `"resume":true` to keep ownership of a checkpoint. After all roster reservations, write `TRANSFER` and relinquish the clipboard. A single writer lease and per-attempt leases prevent duplicate workers. A supervisor restart in the same checkout reuses the existing jobs and checkpoints. The monitor logs actual baselines, candidates, rejected cases and accepted scores, then runs integrated formatting and workspace tests after the final acceptance. `COMPLETE.json` records the tested final commit.
