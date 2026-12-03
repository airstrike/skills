---
name: crystallize
description: Clean up AI-generated "pixel art" into true pixel art with ~/projects/crystallize. Detects the drifting fake pixel grid, snaps every logical pixel to one colour on a uniform N×N canvas with one integer upscale, limits all sprites to one shared small palette with brand colours pinned exactly, then runs a tile-by-tile review loop (tiles → fixes.json → fix) with before | after | final compare sheets. Use when the user wants to clean up, fix, de-blur or "make real" AI or generated pixel art, snap an image or sprite to a pixel grid, palette-limit or quantise sprites, make sprites share a palette, or produce crisp nearest-neighbour upscales.
---

# Crystallize

AI image models draw pixel art with fake pixels.
The blocks drift in size and position, the edges are anti-aliased, and colours wobble from block to block.
The tool at `~/projects/crystallize` (CLI `python3 -m crystallize`) turns that into true pixel art.
Read its `README.md` once for the method and the file formats.
It needs only Python 3, Pillow and numpy.

## When to use

- The user has one or more AI-generated or hand-blurred pixel-art images and wants real sprites.
- The user wants several images to share one palette and one grid, for example a mascot drawn in several scenes.
- The user wants brand colours kept exactly, or a palette capped at a number of colours.

Do not use it for photos or for art that is not meant to be on a pixel grid.

## Rules

- Every output uses one uniform grid: one N×N canvas for all sprites and one integer upscale factor K for every upscale.
- All sprites from one job share one palette. Run them through one `grid` call so the palette is built from all of them.
- Brand colours passed with `--pin` stay exact. Pass the brand ink (outline colour) as a pin too.
- No anti-aliasing anywhere. Upscales are nearest-neighbour only. Alpha is binary.
- Clean-up is conservative. Fix what reads wrong against the source and do not redraw shapes that merely differ.
- Keep the `-v1` sprites. Fixes always apply to `-v1`, so `fixes.json` is cumulative.
- Write outputs outside any Cargo `target/` directory of another project. Use `~/projects/crystallize/target/<name>/` for scratch, or a directory the user names. Never use `/tmp`.
- Never modify the user's input images.

## Steps

1. **Run the pipeline.**
   ```
   cd ~/projects/crystallize
   python3 -m crystallize grid IN1.png IN2.png --out target/<name> \
       [--canvas N] [--scale K] [--colors 8-12] [--pin '#rrggbb,#rrggbb'] [--align center|height]
   ```
   Defaults for N and K come from the input. Pass them when the user asked for a size.
   Use `--align height` when the same character appears in several images and must stand on one baseline.
   Read the printed pitches, palette and clean-up log. `crystallize.json` has the same facts.
2. **Inspect the sheets on mid-grey.**
   Open `compare.png` and `palette.png` with the Read tool and look at them.
   Check that the silhouette, the eyes and the outlines survived.
   Check that the palette has no near-duplicates and no missing tone.
   If the grid is clearly wrong (sprites far too small or large, smeared), adjust `--pitch` and rerun step 1.
3. **Review tile by tile.**
   ```
   python3 -m crystallize tiles target/<name> --grid 3
   ```
   Read every `tiles/<sprite>-rRcC.png` (source warped onto the grid | current sprite, with canvas coordinates).
   Use the matching `.txt` map and `tiles/legend.txt` to read exact cell values.
   For each tile compare before and after and note concrete defects: glints one row off, gaps in outlines that straddle two source rows, stray cells, asymmetric features that are symmetric in the source.
4. **Write `fixes.json`.**
   Put it in the output directory. Each fix is an explicit cell edit:
   ```json
   {"<sprite>": [{"tile": "0,1", "x": 54, "y": 24, "old": "#fcece8", "new": "#141416", "why": "glint one row too high"}]}
   ```
   `x` is the column and `y` is the row on the canvas. `old` and `new` are palette hex values or `none`.
   Only palette colours are allowed.
   Optionally preview with `tiles --fixes target/<name>/fixes.json`.
5. **Apply.**
   ```
   python3 -m crystallize fix target/<name> target/<name>/fixes.json
   ```
   It verifies every `old` value, keeps the `-v1` files and writes the final sprites and upscales.
   It writes `compare-final.png` (every tile as before | after | final with the count changed) and `compare-final-full.png` (whole sprites, same three columns).
6. **Iterate.**
   Read both compare-final sheets.
   Rerun `tiles` (it now shows the fixed sprites) and review again.
   Add fixes and rerun `fix` until a full pass finds nothing more to change.
7. **Report and keep the run.**
   Tell the user the canvas, scale, palette size, detected pitches and cells changed per sprite, and show the final compare sheet.
   Copy the outputs where the user wants them.
   Commit the run to `~/projects/crystallize/examples/<name>-<YYYY-MM-DD>/`: the final sprites, upscales, palette files, compare sheets, `crystallize.json`, `fixes.json` and a short README with the exact command lines and the judgement calls.
   Commit with the user's git identity and no co-author trailers. Do not push.

## Reference run

`~/projects/crystallize/examples/dyno-2026-10-22/` is the run the tool came from.
Its README lists the kinds of fixes that were made and the ones that were left alone on purpose.
