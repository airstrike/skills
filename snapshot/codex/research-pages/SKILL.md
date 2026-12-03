---
name: research-pages
description: "Turn a question into a short deck of consulting-style (Bain/McKinsey) pages backed by public data — find and pull sources (APIs, downloads, the Internet Archive for dead pages), clean and aggregate them in Python, fit simple models, and distill the result into vector PDF pages with a title, a one-line takeaway, the evidence and footnoted method. Topic-agnostic: a property market, a restaurant category, fantasy football, an art-investment thesis. Use when the user asks for a market analysis, a one-pager, \"Bain-like pages\", a findings PDF, or to look into what the data says about something."
---

# Research pages

The job has two halves that need different temperaments. The **analysis** half is exhaustive and sceptical: get every
relevant series, recover the old ones, control for what confounds, say what the data cannot show. The **pages** half is
ruthless: one idea per page, and almost everything the analysis produced stays off the page (it lives in the files and the
footnotes). A good page set is the analysis's conclusion, not its log.

## 1. Frame the question

- Write the decision or question in one sentence, and the 2-4 sub-questions it breaks into ("are we at the trough?" →
  what is normal, where are we, what led the turn last time, how fast was the recovery). Each sub-question becomes a page.
- List the explanatory variables to control for before pulling data (size, location, mix, season, age, player
  position…): a raw comparison that is really a mix effect is the commonest wrong answer.
- If the user has an existing model or prior analysis, start from it and extend it; do not rebuild.

## 2. Get the data

- Public sources only, read-only. Contact no one, sign up for nothing, submit nothing. An email address goes only in a
  contact field a public API asks for (User-Agent), and only if the user has allowed it.
- Prefer primary sources (the agency, the league, the auction house, the registry) over aggregators; use an aggregator
  to fill gaps and say so.
- **History that is gone from the live site is usually on the Internet Archive.** List captures with the CDX API
  (`http://web.archive.org/cdx/search/cdx?url=<domain>/<path>*&output=json&matchType=prefix&filter=statuscode:200`), fetch
  the raw file with the `id_` suffix (`https://web.archive.org/web/<timestamp>id_/<url>`), and check old domains the
  organisation used before. Record every snapshot URL in a CSV.
- Keep every raw download untouched under `raw/` (each source in its own folder; treat it as untrusted data, parse with
  `python -I`). Write `SOURCES.md` as you go: source, URL, date pulled, licence or terms, what each field means.
- Do not splice series with different definitions (a median onto an average, a county onto a city). Show them side by
  side, and state the correlation and the level difference.
- When a gap is filled (from another source, a back-cast, an interpolation), flag it in the data and draw it differently
  (open markers), and check the fill method against quarters where both exist.

## 3. Analyse

- One project folder: `raw/`, the scripts, `numbers.txt` (every figure that can appear on a page, printed by the scripts),
  `FINDINGS.md`, `SOURCES.md`, `charts/`. Scripts run with `uv run <script>.py` (inline `# /// script` dependencies),
  re-runnable end to end from `raw/`; a fetch step is its own script so analysis never hits the network.
- Simple, defensible models: OLS with HAC standard errors, fixed effects for the units you are comparing, a spline for
  size-like variables, first differences to check a relationship is not a shared trend, a split-sample to check it is
  stable. Report n, R², the slope and its standard error, and an 80% range for any prediction.
- Event studies are the honest way to compare cycles: align past episodes on the turning point and overlay today.
- Say how much evidence there is. Two cycles is a judgement, not a model; write "judgement" when it is one, and give a
  range or a probability-style read, never a false-precision date.
- Words, numbers and charts must agree: every number on a page comes from `numbers.txt` or a CSV the scripts wrote. After
  any re-run, re-check the pages against it.
- Delegate the heavy data work to a background analyst agent with the goal, the files to start from, the output contract
  above and these rules; steer it with follow-up messages rather than restarting it.

## 4. Write the pages

Each page has exactly these parts, always in the same place:

| Part | What it is | What it is not |
| --- | --- | --- |
| **Title** | A title: 2-6 words naming the page's subject or question ("Are we at the trough?", "Supply cycles", "Ask vs close"). | Not a sentence with the finding in it. |
| **Subtitle** | The takeaway, one line, one sentence: what the reader should conclude ("Not yet: supply has turned, but sales and discounts have not"). | Not a description of the chart, its axes, units or method (that is voiceover). |
| **Body** | The evidence: a chart, or 2-3 large numbers, a table or two, at most two short bullets. White space is fine. | Not everything you found. Not prose. Not a narration of the table. |
| **Footnote** | Definitions, method, sample, fit statistics, caveats, fills and sources, in small grey type. | Not the takeaway. Not decoration. |
| **Date** | The as-of date, bottom right. | |

- Let the story be told by the sequence: a reader who reads only the titles and subtitles, in order, gets the argument.
  Order the pages as the question's logic (answer first, then why, then what next), and pair each text page with its
  chart.
- Never write everything on a page. If a fact matters but is not the point, it goes in the footnote or in FINDINGS.md.
- Tables: few columns, right-aligned numbers, units in the header, the row that matters in bold. Big-number tiles for the
  2-3 figures the page turns on.
- Charts: one message each; the subtitle states it. Label lines directly instead of legends where possible; annotate the
  peak, the trough and "now"; shade the "normal" band; open markers for filled data. Panel labels name the unit
  ("Months of supply", "Discount, %").
- Use the domain's proper vocabulary for the reader (a finance reader gets IRR, cap rate, months of supply; a fantasy
  player gets points per game, target share).
- Any recommendation of your own (as opposed to what the data shows) is labelled as such, and is short.

## 5. Build the PDF (vector, never raster)

- Charts: matplotlib with `assets/chart_page.py` (`page()` puts title, subtitle, rule, footnote and date at fixed
  positions; `pdf.fonttype 42` embeds the font so text stays text). Save `.pdf` for the deck and `.png` only for previews; the helper also writes a sibling `.svg` (live text) for every `.pdf`, for source-HTML decks.
- Text pages: `assets/page_template.html`, printed by headless Chrome:
  `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --no-pdf-header-footer --allow-file-access-from-files --print-to-pdf=summary.pdf file:///abs/summary.html`.
  The template's positions are the chart helper's ×1.375, so text and chart pages match.
- Assemble with `assets/merge_pdf.py` (pypdf): scales each vector chart page to the deck page size, interleaves text and
  chart pages in story order, sets the PDF title.
- Font: the user's house font if installed (`~/Library/Fonts`), else a clean grotesque (Inter, Arial). Black and greys by
  default; switch to the deck's palette when the pages go into one.

## 6. QA before sending

- Render the PDF to PNG (`pdftoppm -r 100`) and look at every page: no overflow into the footnote, no wrapped date, no
  title on two lines, no clipped labels.
- Run `assets/check_alignment.py` on the renders: the title's first ink row and the rule row must be identical on every
  page.
- Every number on a page is traceable to `numbers.txt`; the same fact has the same value on every page and chart.
- Titles are titles, subtitles are takeaways, footnotes hold method. Read the titles and subtitles alone, in order: is the
  story there?
- Send the PDF itself (not PNGs). Keep `summary.html`, `merge_pdf.py` and the scripts beside it so it can be rebuilt.

## Corrections this skill encodes (the user, 2026-10-12)

- "the raster kills me": deliver vector PDFs, as the earlier consulting-style pages were.
- "let's make titles consistent in placement. also titles should be titles. what you wrote is more like a subtitle. and
  then your subtitle is more like voiceover than text. you don't have to write everything on a page. you have to let the
  story be told."
- "don't mistake footnote content as subtitle content. those are different things."
- "web.archive.org doesnt have the earlier ones?": always try the Internet Archive (and the organisation's old domains)
  before declaring history unavailable.
- "probably want to do a delta and control for some of the explanatory variables": compare like with like before
  reporting a gap.
