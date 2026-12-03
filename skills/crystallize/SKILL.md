---
name: crystallize
description: Clean AI-generated or blurred pixel art with ~/projects/crystallize. Snap drifting pixels to a uniform grid, use one shared small palette with exact brand colours, and review explicit cell fixes until the sprites are clean. Use for pixel-art cleanup, de-blurring, palette quantisation, shared sprite palettes, or crisp nearest-neighbour upscales. Do not use for photos or art that is not intended to use a pixel grid.
---

# Crystallize

Use `~/projects/crystallize` to turn uneven, anti-aliased pixel art into uniform sprites.
Read its `README.md` once per task for the method and file formats.
The CLI is `python3 -m crystallize grid|tiles|fix`.
Run commands from `~/projects/crystallize`.
It requires Python 3 with Pillow and numpy in the selected interpreter.
Check those imports before starting a run.

## Inputs and source generation

Inspect each input with Codex's `view_image` tool.
Use absolute local paths when calling the tool.
Check the intended canvas size, upscale factor, palette limit, and exact brand colours against the user's request.
Use the tool's defaults for unspecified sizes.
Input filenames must have distinct stems because those stems become sprite names.
If two inputs have the same stem, make distinctly named working copies.
Never modify the user's input images.

If the user needs source art, read [the Codex imagegen skill](../.system/imagegen/SKILL.md) at `~/.codex/skills/.system/imagegen/SKILL.md`.
Follow its built-in image generation workflow.
Use its CLI fallback only when the user explicitly chooses that path.
Prompt for flat colours, a clear dark outline, chunky square pixels, and a consistent pixel size.
Request a small palette with the user's exact brand hex values.
Request a transparent background for a cutout sprite.
A single flat background is suitable when the user wants it retained.
Avoid gradients, soft shadows, blur, anti-aliasing, texture noise, and tiny subpixel details.
For related sprites, keep the character proportions, outline thickness, and palette consistent across prompts.

Adapt this prompt to the requested subject:

```text
Create pixel art of [subject and pose].
Use flat colours from a small shared palette.
Use [brand hex values] for the specified brand areas.
Use a clear dark outline in [ink hex].
Build the image from chunky square pixels of one consistent size.
Keep the whole silhouette inside the image with a small margin.
Use a genuinely transparent background.
Avoid gradients, blur, anti-aliasing, soft shadows, and texture noise.
```

Inspect the generated image before running `grid`.
Copy the selected source into the run directory from the imagegen result's actual saved path.
Do not assume a temporary output path or invent a destination argument for imagegen.
Generated pixel art still needs the grid and palette pass.
`crystallize` thresholds existing alpha but does not remove an opaque background.
If a cutout is required from a flat-background source, use imagegen's background-removal workflow on a copy first.

## Invariants and output locations

- Every sprite in a job uses one uniform square canvas of N×N logical pixels.
- Every delivered upscale uses the same positive integer factor K.
- Run all inputs for a job through one `grid` call to build one shared palette.
- Pass every required brand colour through `--pin`.
- Pass the brand outline colour as a pin too.
- Verify that required pins appear exactly in the resulting palette.
- Sprite alpha must contain only 0 and 255.
- Sprite upscales must use nearest-neighbour sampling.
- Fix only concrete defects supported by the source.
- Preserve shapes that merely differ between drawings.
- Keep every `-v1` sprite and upscale unchanged after the accepted grid pass.
- Keep `fixes.json` cumulative because `fix` always starts from `-v1`.
- Write scratch outputs to `~/projects/crystallize/target/<name>/` or an allowed user-named directory.
- Never write outputs to `/tmp`, `/private/tmp`, or another project's Cargo `target/` directory.
- These location rules also apply to generated sources, previews, crops, and imagegen CLI intermediates.

## 1. Run the grid pass

Replace the source paths and run name in this example.
Replace the example pins with the user's colours.
Omit `--pin` when no exact colours are required.

```bash
cd ~/projects/crystallize
python3 -m crystallize grid /absolute/IN1.png /absolute/IN2.png \
  --out "target/<name>" --colors 8-12 --pin '#ff2e93,#141416'
```

Pass `--canvas N` and `--scale K` when the user specifies them.
N is the logical canvas size, not the source image width.
K is the integer upscale factor, not the detected source pitch.
The default N fits the largest sprite with a margin and rounds up to a multiple of eight.
The default K is the smallest power of two that makes the upscale at least as large as the sources.
An undersized canvas fails rather than shrinking the sprite.

Use `--align height` for sprites that must share a baseline.
This option does not resize characters to equal heights.
The default `--align center` centres each sprite.
`--colors MIN-MAX` caps the palette at MAX.
A palette below MIN only produces a note.
The palette count excludes transparency.

Read the printed pitches, palette, and cleanup log.
Read `crystallize.json` for the recorded grid, placement, and palette.
The current implementation snaps a non-ink pin only when a palette colour is within its distance threshold.
A supplied pin is therefore not proof that the output contains it.
Check every required hex value in `crystallize.json` and inspect its use in the sprite.
Do not accept a run with a missing required pin.
Adjust the source or palette settings and rerun before cell review if necessary.

## 2. Inspect the first pass

Open `compare.png` and `palette.png` with `view_image`.
The tool renders its review sheets on mid-grey.
Check the silhouette, eyes, glints, and outline continuity.
Check for unnecessary near-duplicate colours and missing tones.
Check brand areas against the required pins.
Source panels may use smooth resampling for comparison.
The delivered sprite pixels must remain discrete.

If the detected grid is wrong, adjust `--pitch MIN-MAX` and rerun `grid`.
The default search range is 9–24 source pixels per logical pixel.
Scale that range to the visible blocks when the source is much larger or smaller than about 1000 pixels.
Changing the canvas alone does not correct grid detection.
Use a fresh run directory for a revised grid pass because `grid` overwrites the `-v1` files.
Keep the previous run for comparison.

## 3. Review every tile

```bash
python3 -m crystallize tiles "target/<name>" --grid 3
```

Open every `tiles/<sprite>-rRcC.png` with `view_image`.
Each sheet shows the source warped cell by cell onto the grid beside the current sprite.
Use the matching `.txt` map and `tiles/legend.txt` to identify exact cell values.
Use canvas coordinates from the axes rather than screen coordinates.
Tile row and column numbers start at zero.

Look for displaced glints, broken outlines, stray cells, and features that lost symmetry present in the source.
Check tile boundaries for defects that cross into the next tile.
Leave a clean half-cell interpretation alone when a change would redraw the source.
Do not infer cell values from the displayed RGB colours alone.
If a sheet is unreadable at the displayed size, request `view_image` at original detail when supported.
Use smaller tiles or a different `--zoom` if needed.
Keep the same tile grid when producing the final comparison sheets.

## 4. Record cumulative fixes

Write `fixes.json` in the run directory.
Use sprite stems as its keys.
Each entry records one explicit cell correction:

```json
{
  "<sprite>": [
    {
      "tile": "0,1",
      "x": 54,
      "y": 24,
      "old": "#fcece8",
      "new": "#141416",
      "why": "restore the ink row above the displaced glint"
    }
  ]
}
```

Replace the example values with evidence from this run.
`x` is the canvas column.
`y` is the canvas row.
Both coordinates must be between zero and N−1.
`old` and `new` must be palette hex values or `none` for transparency.
The `tile` and `why` fields are review notes.
The tool does not use those fields to locate or validate an edit.

Keep one entry per cell with its `-v1` value in `old` and its intended final value in `new`.
When revising an already edited cell, update that entry instead of appending a second edit.
Remove an entry if the final value returns to `-v1`.
Use the saved `-v1` image to recover original values after later reviews.
Do not replace `old` with a value read from the already-fixed sprite.
Use `{}` when the first full review finds no corrections.

Preview a nonempty fix file when useful:

```bash
python3 -m crystallize tiles "target/<name>" --grid 3 \
  --fixes "target/<name>/fixes.json"
```

This preview applies the fixes to `-v1` and rewrites the tile sheets.
It does not update the current sprite files.

## 5. Apply and repeat

```bash
python3 -m crystallize fix "target/<name>" "target/<name>/fixes.json" --grid 3
```

`fix` verifies every `old` value before applying that edit.
Resolve any mismatch against `-v1` rather than bypassing the check.
It preserves `-v1` and writes the final sprites and upscales.
It writes `compare-final.png` as tile rows of before | after | final.
It writes `compare-final-full.png` with the same columns for whole sprites.
Before is the source region.
After is the accepted `-v1` result.
Final is the result after the cumulative fixes.
Run `fix` even with `{}` so a run with no cell changes still has final comparison sheets.

Inspect both final comparison sheets with `view_image`.
Then rerun `tiles` without `--fixes` to review the current sprites.
Review every tile again.
Update the cumulative fix file and rerun `fix` for any remaining defects.
Finish only after a full pass finds nothing more to fix.
If image inspection is unavailable, report the unfinished visual review instead of claiming completion.

Before delivery, check the actual PNGs with Pillow or numpy.
Verify the shared N×N dimensions and indexed palette.
Verify binary alpha and exact required pins.
Verify that each upscale equals the sprite repeated K times along each axis.
Count changed cells by comparing final sprites with `-v1`.
The manifest's `used` and `clean` fields describe the grid pass and are not refreshed by `fix`.

## 6. Deliver and archive the run

Report N, K, the shared palette size, and the detected x/y pitches for each sprite.
Report the final changed-cell count for each sprite.
Show `compare-final-full.png` with Codex's image display capability.
Link the saved sprites and comparison sheets in the response.
Copy the requested deliverables to the user's destination without replacing unrelated files.

Copy the completed run to `~/projects/crystallize/examples/<name>-<YYYY-MM-DD>/`.
Use the local run date.
Choose a new name if that archive already exists.
Include these files:

- Final `*-sprite.png` files and `*-xK.png` upscales.
- The corresponding `*-sprite-v1.png` and `*-xK-v1.png` files.
- `palette.png`, `palette.gpl`, and `palette.hex`.
- `compare.png`, `compare-final.png`, and `compare-final-full.png`.
- `crystallize.json` and the cumulative `fixes.json`.
- A short `README.md` with exact command lines, source locations, and judgement calls.

Record source-generation prompts in the run README when imagegen was used.
Keep source images at the paths referenced by `crystallize.json` because `tiles` and `fix` reopen them.
If an archive must be self-contained, copy the sources into it and update only the archived manifest's source paths.
Record that path change in the README.

Commit the archive in the `~/projects/crystallize` repository with the user's configured git identity.
Inspect the repository status and configured author and committer identity first.
Do not invent an identity or change git configuration.
Stage only the new archive directory.
Use a path-scoped commit so unrelated staged changes stay out of it.
Inspect the resulting commit's file list and identity.
Do not add co-author trailers or AI attribution.
Do not push.
If permissions or a missing identity block the commit, keep the finished archive and report that the commit remains incomplete.

## Reference run

Read `~/projects/crystallize/examples/dyno-2026-10-22/README.md` for examples of conservative fixes and deliberate non-changes.
That archive includes historical one-off scripts.
Use the current `python3 -m crystallize` CLI for new runs.
