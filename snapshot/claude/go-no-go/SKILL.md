---
name: go-no-go
description: Draft or review an internal go/no-go memo for a real estate development or acquisition, written for principals deciding whether to pursue a deal. Six sections, about two pages, with separate economics for build-to-sell (condo) and build-to-hold (rental, hotel, marina, retail) components. Use when the user wants to screen a deal, decide whether to pursue a site, or produce the internal version that comes before an investor-facing OM or investment memo.
---

# Go/No-Go Memo

An internal screen for principals. It answers three questions: is this worth our time, could the numbers work, and what would kill it. It is not an investor document. Leave out anything whose only job is to persuade outsiders.

Target length is about two pages. Spend most of the effort on sections 4 and 5. Draft the rest quickly.

## Sections

### 1. The decision and the ask (about 3 lines)
- What we're deciding: pursue, pass, or spend $X to learn more.
- What "go" commits us to: pursuit budget, deposit or LOI exposure, partner time, and the date of the next decision.

### 2. Why this deal (3–5 bullets)
- The thesis in plain words: why this site, why now, and why we have an edge (relationships, an angle on entitlements, operator access).
- If three convincing bullets can't be written, say so. That alone is a no-go signal.

### 3. The project in one table
- Site, zoning and what it allows, the program by use (units, keys, slips, retail square feet), and a rough timeline.
- One map or site plan. No renderings.

### 4. Back-of-envelope economics (about half a page)

Split the project by component. Each component goes through the track that fits it. Never compute stabilized NOI for condos: they are sold, not held.

**4a. Build-to-sell (condos)**
- **Gross sellout:** net sellable square feet × average $/sf, backed by 2–3 current comps.
- **Less total cost:** land, hard costs, soft costs, financing, and sales and marketing (commissions plus marketing usually run 6–8% of sellout).
- **= Developer profit**, shown two ways:
  - **Margin on cost** (profit ÷ total cost), the main go/no-go number.
  - **Margin on sales** (profit ÷ gross sellout), the version lenders and buyers usually quote.
- **Equity multiple and IRR:** driven mostly by the timeline (entitlements → presales → construction → closings). Delays erode IRR far faster than margin.
- **Presales and deposits:** the presale level the construction lender will require, and the buyer deposit structure. Deposits that can fund construction cut the equity needed, which matters a lot for returns.

**4b. Build-to-hold (rentals, hotel, marina, retail)**
- Rough total cost (land plus cost per square foot, per unit, per key or per slip) and an assumed capital mix.
- Stabilized NOI from a few headline assumptions (rent, room rate and occupancy, slip rate), each backed by 1–2 comps.
- **Yield on cost versus the market exit cap rate.** That spread is the go/no-go number for held assets.
- Rough levered IRR and equity multiple, shown as a range rather than a point estimate.

**Mixed projects:** run each component through its own track, then add them up. When condo profit subsidizes the held components, show that openly rather than blending it into one return figure.

**Public land and ground leases:** list the rent owed to the landowner (guaranteed minimum plus percentage of gross) as its own line, because it can quietly sink the yield. Condos on ground-leased land are leasehold, which sells at a real discount and is hard to finance. Flag it if the program includes them.

### 5. What has to be true, and what kills it (the most important section)
- **The 3–4 assumptions the deal depends on**, each with its break-even ("still works if room rate drops X%", "dies if hard costs exceed $Y/sf"). For condos, include the sellout $/sf at which profit hits zero and the sales pace needed to reach the lender's presale requirement.
- **The top 3–5 risks only**, for example entitlement or approvals, construction cost, insurance and climate, demand or absorption, capital markets. One line of mitigant each.
- **Kill criteria:** facts that would end the pursuit if discovered. Examples: zoning doesn't allow the program; landowner or agency terms are worse than assumed; insurance quotes exceed a set threshold; comps don't support the $/sf needed; competing supply nearby; presale deposits can't be used for construction (check state statute and escrow terms).

### 6. Next steps if go
- The 30–60–90 day diligence plan, its cost, and who owns each item.
- The next decision point, and what we expect to know by then.

## Rules of thumb (starting points, not gospel)

Confirm current market levels before relying on these.

- Held assets: a spread between yield on cost and the exit cap rate of 150–200 bp or more is usually worth pursuing. Under about 100 bp is a pass unless something strategic justifies it.
- Condos: a margin on cost of 20% or more is the usual target (Miami). Under about 15% is usually a pass, since it leaves little room for cost overruns or slow sales.
- Miami condo construction loans typically need about 50–60% of units presold. Buyer deposits of 30–50% are common, especially with Latin American buyers.

State these as "typical" in the memo and replace them with the deal's actual lender and market terms when known.

## Leave out of the internal version
- Sponsor and team: it's us.
- The detailed underwriting assumptions table: one line of headline assumptions in section 4 is enough.
- The investor profit split and the full annual pro forma: they matter only once outside capital is involved.
- Market deep-dive: reduce it to the 1–2 comps that justify the rent, rate or $/sf.
- Business plan narrative, exit strategy write-up and appendices. The exit is just the exit cap rate (held) or the sellout (condo) in section 4.

If the deal passes, the investor-facing OM is these six sections expanded, plus: market analysis, business plan, detailed underwriting assumptions, full pro forma with sensitivity tables, the investor profit split, sponsor track record, exit strategy and appendices.

## Writing it
- Use the deal's real numbers wherever they exist. Where a number is assumed, mark it as an assumption and give its source or basis.
- Show returns as ranges where inputs are uncertain.
- End with a one-line recommendation: go, no-go, or go with conditions (and name the conditions).

## A deliverable, not archaeology

The memo states the deal as it stands today. It never retells how the analysis got here. Earlier memos ran 19 and 45 pages because each revision was appended to the last: "issue 4.1 → 4.2", "was 6.5 years, now 4", "the analyst's figure versus the architect's", scenario letters (AF, AU, AX), commit hashes, file paths, model names, and how the agents reached each number. None of that is the deliverable.

- **Rewrite from scratch on every revision.** Don't add a "what changed" section. History lives in git and in the working analysis (`docs/economics.md`), not in the memo.
- **One basis, stated once** in the header line. For example: "Constant 2026 dollars, 0% escalation, nominal interest; returns are XIRR on dated equity flows, with the simple annual return alongside."
- **One recommended case, plus at most two alternatives** as columns: the sponsor's price and the comps' price, or the 4-year and the 5-year schedule. Name each case by what it is, never by a scenario code.
- **No process.** No "we ran", "the agent found", "re-based", "mirror check", "recalculated with 0 error cells" or "[U]" sprinkled through the text. Put unverified inputs in a single footnote line: "Assumed, not yet verified: ...".
- **Every sentence carries a number or a decision.** Bullets lead with the number or the verdict and stay under about 25 words. Cut any paragraph that only explains method.
- **A rejected alternative is not archaeology** when the principals need to know it was tried, for example a different product modelled first and dropped. Give it one line in the summary: what was tried, the result in numbers, and the pivot. Its study goes in an appendix.
- **Disagreement, at most one line.** If two estimates differ (a budget against a bottom-up cost), give one line with both numbers and which one the memo carries. The reconciliation goes in the working file.

## Producing the PDF

- **Layout:** two Letter pages, no title page, no contents. Page 1 holds sections 1–4; page 2 holds sections 5–6. Section 3 may hold one small site plan.
- **Appendices (optional):** when real studies were made, attach them after the two-page body, each starting on a new page (`<div style="break-before: page"></div>`). Examples: the architect's massing sheet comparing options, a zoning envelope, a cost estimate summary, a comp set. The body stays two pages. Nothing is required, and an appendix is never padding. Render with `--max-pages=<2 + appendix pages>`.
- **Shape of the Markdown:**
  - `# <Project> — go/no-go`, then a blockquote with the verdict and the 4–6 headline numbers on one line (profit, margin on cost, margin on sales, XIRR, multiple, maximum land against the ask). The stylesheet renders the first blockquote as the decision box.
  - Then `##` sections 1–6.
  - At most three tables of at most 8 rows each: economics, break-evens, and diligence. Mark numeric columns right-aligned in the Markdown (`|---:|`); text columns stay left.
- **Render:** `node ~/.claude/skills/go-no-go/assets/build-memo.mjs <memo.md> [out.pdf] --header="<Project> — Internal — Confidential — <date>"`. This runs pandoc, then `assets/memo.css`, then headless Chrome, and waits for a Chrome slot when the machine has a cap.
  - It **fails when the PDF exceeds 2 pages**. Cut words, never shrink the type: the floors are 9.5pt body and 7.5pt tables.
  - Read the PDF back and look at both pages before handing it over.
- **Numbers:** pull every figure from the project's model output (`docs/economics.json` in the prospectus repo), never retype one from an older memo. Before rendering, check that each headline number in the blockquote appears in the model output for the recommended case.
- **Names:** use codenames. Internal memos may name sites, prices and people, but never ship one with a public build.

## House conventions (Future Fund)

- **The sponsor's sheet:** hard 50% and soft about 25% of sales; land at the ask; a 15% profit target, so total uses = sales − profit. The stack is 20% equity, 30% buyer deposits and 50% loan of uses. Show the sheet's line next to the bottom-up only where they differ materially.
- **Returns:** XIRR on dated flows, with the simple annual return (profit ÷ equity ÷ years) alongside, which is Habitat's PDF convention. The horizon is a 4-year target and a 5-year cap; rezoning takes 12 months.
- **Deposits:** check FS 718.202 in section 5. The first 10% of each deposit stays in escrow, so only deposits above 10% can fund construction.
- **Parking:** plain valet at 1 space per home and 1.5 per penthouse; never robotic.
