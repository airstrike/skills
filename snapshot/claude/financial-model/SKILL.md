---
name: financial-model
description: Build, calibrate and audit a financial model of any venture or asset (a development, an acquisition, a restaurant, a fund, a product line, an art portfolio) as a live-formula Excel workbook generated from Python, with every input sourced, numbered scenarios side by side, a periodic cash flow, returns (IRR, multiple, margin, payback), solves (break-even, price for a hurdle), sensitivities and variance analysis against a base or a reference case when one exists. Use when the user asks for a pro forma, a model, a business case, returns, "does it pencil", or to compare or fix cases.
---

# Financial model

A model exists to answer a decision ("does it work, at what size and price, under which structure, and what has to be
true"). Build it so it can be rebuilt in minutes when a fact changes, and so every number on a page can be traced to an
input with a source. The reader is assumed to be a finance professional: use proper terms (NOI, cap rate, yield on cost,
margin on cost, IRR, equity multiple, payback, unit economics, contribution margin), never lay analogies.

## 1. Frame it

- Write the decision, the hurdle and the horizon in three lines: what is being decided; what result clears it (an IRR, a
  margin on cost, a payback, a spread over a cap rate); over what period and in what currency convention (constant or
  nominal dollars; never escalate costs without escalating prices).
- Ask the user only what only they know, and record their answers verbatim:
  1. the pricing or revenue basis (which comparables or benchmarks they accept, and as a ceiling or a midpoint);
  2. what is fixed and not a lever (a price, a size, a fee) and what is open;
  3. structure and intent (build to sell or hold, sell the business or keep it, who funds what);
  4. the hurdle and any plausibility band (for example "no headline IRR above 22% without a huge reason");
  5. scope (what is in the subject; neighbours or adjacent ventures are diagnostics, never the case, unless raised);
  6. any reference model or template they want matched or compared against.
- Do not ask for market inputs (costs, rates, margins, multiples): research them, with source and date.

## 2. Inputs

- One source of truth (`config.py`): every input as `(key, label, value, unit, status, source/note)`, grouped in
  numbered sections. Status is **Sourced** (a document or dataset, cited), **Estimated** (derived from sourced figures,
  the derivation stated) or **Assumed** (judgement, said so).
- Quantities trace to a primary document (a survey, a plan, a menu, a term sheet), never to a press figure. When two
  sources disagree, carry the lower defensible figure and list the disagreement.
- Pull market data with the `research-pages` skill's data rules (public sources, the Internet Archive for history, raw
  files kept, `SOURCES.md`).

## 3. The workbook

Generated, not hand-built, so a full rewrite costs minutes and nothing drifts:

| Piece | Role |
| --- | --- |
| `config.py` | inputs and the scenario table (one dict of overrides per scenario) |
| `mirror.py` | pure-Python implementation of every formula: the oracle, and the engine for solves and sensitivities |
| `gen.py` | openpyxl generator writing **live formulas**, blue input cells, number formats, print setup |
| recalculation | `soffice --headless --convert-to xlsx --outdir lo model.xlsx` so cached values exist and errors surface |
| `verify.py` | loads the recalculated file `data_only=True`; zero `#REF!`/`#DIV/0!`/`#VALUE!`/`Err:` cells; every scenario output matches the mirror (max relative difference ~1e-9) |

Sheets, in this order:

1. **Cover**: the answer for the selected case in four blocks (value or revenue, investment and funding, profit and loss,
   returns and financing), live. Identities hold for every case (total funding = total investment; profit = revenue -
   cost).
2. **Summary**: one case at a time, chosen by a selector cell (`INDEX` into Scenarios). The P&L columns are
   ITEM | INPUT | TOTAL $ | per-unit columns that suit the domain ($/saleable sf and $/gross sf; per cover; per key; per
   unit sold) | % OF REVENUE. INPUT is the line's driver (a rate, a % with its base in the label, $ per unit), blank
   where there is none. Costs negative in parentheses. Then capital structure, returns, schedule, flags.
3. **Inputs**: label | value (blue) | unit | status | source.
4. **Scenarios**: one column per case, numbered 1..N with a plain label; blue override rows on top, formulas below.
5. **CashFlow**: one block per scenario, periodic (month, quarter or half-year to suit the venture): uses by line,
   inflows, debt draw and repayment, interest, equity in and out. IRR on the equity row; wrap `IRR` in nested
   `IFERROR(IRR(range, guess), ...)` with falling guesses and finally `"n/m"` (it errors when equity is lost).
6. **Sensitivity**: static values from the mirror: each key driver ±10%/+20%, timing +6/+12 months, rate ±150 bp, a
   combined downside; a two-way grid on the two drivers that matter most.
7. **Variance** (when there are two cases to compare, or a reference): see section 5.
8. **Sources**: topic | finding | URL | date.

Illustrative sheets the user will edit themselves are plain: default font, bold, borders and number formats only, live
formulas, no commentary.

## 4. Scenarios

- Number every case (1, 2, 3...) and keep a number stable once given; label in plain words, never internal codes, on
  anything the user reads.
- **The base case** is your best evidenced estimate on the user's pricing basis. If the user has a **reference case**
  (their own model, a partner's formula, a prior version), reproduce it exactly as its own scenario, verify the
  reproduction against their figures, and **never modify it**: every change is a new, named scenario beside it. If there
  is no reference, the base case plays that role for variance.
- Every revision is a new case; superseded cases stay in the workbook, labelled "superseded, do not quote".
- Always include: price or volume solved for break-even and for the hurdle (bisection on the mirror); the structure
  alternatives that could change the answer (sell vs hold, lease vs operate, phase vs single, scale up or down); the
  diagnostics that isolate one driver at a time.
- Show the marginal economics of the size lever (marginal revenue vs marginal cost per unit of size), so "bigger does
  not fix it" is demonstrated, not asserted.

## 5. Variance analysis

Comparisons are laid out as a budget-vs-actual: ITEM | CASE A | CASE B | VARIANCE | NOTE, every line of the P&L, with the
headline return (usually IRR) as the result row. The note says why each material line differs and on what evidence.
A bridge (waterfall) from one case's headline return to the other's, one step per driver, sized by the mirror.

## 6. Plausibility and audit

- Check the headline against the user's band and against the market norm for the asset class. A result outside it is a
  **broken assumption to find**, not an output to defend. Never argue for a number the user says looks wrong.
- Audit protocol, when a result is challenged:
  1. allocate cost to pools (the component, shared base, other uses) so no component carries what it does not cause;
  2. rebuild revenue bottom-up by department or driver and check every margin's denominator;
  3. benchmark each driver against a dated competitive set;
  4. test the structuring alternatives before concluding a component does not work;
  5. fix by re-rating existing lines on evidence, not by inventing new lines or touching fixed inputs (a fixed price is
     never the lever to hit a band);
  6. publish a bridge table of every correction and whose error it was.
- Cross-checks: sources = uses in every period; the debt is repaid; distributions - contributions = profit; per-unit
  rows reconcile to totals; the reproduction of a reference matches to the dollar.

## 7. Outputs

- `model/<name>-model.xlsx` (recalculated, verified), `model/<name>-model.md` (the answer first, the scenario table, the
  bridge, sensitivities, what could not be verified, how to re-run) and `model/<name>-model.json` (inputs with
  provenance, every case's outputs).
- Pages for the user or a deck go through the `research-pages` skill: title, one-line takeaway, the table or bridge,
  method and sources in the footnote. On a page: plain executive English, numbered cases, IRR (or the user's headline
  metric) as the result.
- Say plainly which figures may be shared outside and which are internal (costs, returns and terms usually are).

## 8. Working with an analyst agent

Delegate the build to one background analyst with this skill, the inputs, the user's answers verbatim and the output
contract; keep it alive and steer it with follow-up messages (rebase on new facts, re-price, audit) rather than starting
over. Expect the first build to take tens of minutes and each follow-up less. Judge the result against section 6 before
relaying it; relay the answer, the numbered case table and the biggest caveats.
