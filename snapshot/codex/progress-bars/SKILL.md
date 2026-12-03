---
name: progress-bars
description: Track goal and milestone completion as ASCII progress bars backed by a local JSON file. Use when asked to show, update, or keep a live progress display for a goal.
---

# Progress bars

Run the bundled `scripts/progress.py` from the project root using its absolute path. It defaults to `target/plan/progress.json` and accepts `--state PATH` before the command.

```sh
progress_script=~/.codex/skills/progress-bars/scripts/progress.py
python3 "$progress_script" set 'Overall=85' 'Signed-in reader checks=100' 'Production rollout=60'
python3 "$progress_script" show
python3 "$progress_script" watch --output target/plan/progress.txt
```

`set` updates the named rows together. `show` prints the current bars. `watch` redraws when the file changes. Start one watcher per state file when the user asks for a live display. With `--output`, the file always contains the latest snapshot.

Use verified milestones to update the estimates. For Workplan projects, read `node plan/plan.mjs status` or the relevant issue and release records before changing the bars. Keep the overall estimate explicit so it can account for release gates. Reserve 100% for verified completion. The progress JSON is local and independent of the tracked Workplan records.
