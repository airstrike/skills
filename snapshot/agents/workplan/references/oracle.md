# Oracle

The Oracle is three independent, read-only experts who advise on one consequential design choice. A design choice is about how the product works: a mechanism, a format, an architecture, or a tradeoff in the product's code. Use the Oracle when the user asks for it, or when the root and its agents can't confidently choose among material options. A tactical or admin call (spending CI, installing, asking the user something) goes to the global `ponder` skill instead. A conflict with an existing D entry goes to the Tribunal (`tribunal.md`).

Skip the Oracle when the user, CLAUDE.md, AGENTS.md or a D entry already settles the question. Skip it for routine coding, mechanical failures and ordinary reviews. Don't convene it just because an agent stopped. Exhaust bounded read-only investigation and ordinary reasoning first.

## Boundaries

- The Oracle is advisory and read-only. Experts never edit files, write patches or implement a choice.
- A majority is not law. The root owns the synthesis and the decision.
- Experts never implement their own recommendation in the same turn.

## Steps

1. Freeze the question. State one decision, the exact blocker, the evidence already known, the constraints that control it, the authorized scope and what remains unknown. Include two or three viable options when there are some.
2. Give every panelist the identical question, the identical evidence and the identical required brief. Never give a panelist a lens or a focus area, because that changes the question. Vary only the wording and order of the ask, or the model that runs it. Read every prompt for lens wording before sending it.
3. Dispatch exactly three panelists, in parallel, at high effort or above. Use xhigh when the question is hard or the options are close. Put them on different models where the harness offers them, such as two subagent models and a third through another vendor's CLI (for example `codex exec -s read-only -c model_reasoning_effort=xhigh`). Set the effort explicitly on every CLI panelist: a CLI's default effort is lower than the panel needs, and a panelist that answers in a few minutes on a large codebase probably ran at it. When only one model is available, run three subagents on it with differently worded asks. Keep them apart. Never show one panelist another's answer.
4. Require a common brief from each:
   - the evidence and assumptions;
   - the issue, a table of two or three options with their tradeoffs, and a recommendation;
   - the risks or conditions that would reverse the recommendation;
   - a confidence from 0 to 1.
5. Wait for all three. Implement nothing while the Oracle sits.
6. Synthesize instead of counting votes. Compare where they converge independently, where they disagree, the quality of their evidence and their hidden assumptions. State the root's decision and why it follows or departs from the briefs.
7. Decide directly only within already-authorized scope. Ask the user when product intent, external authority, a destructive action or another user-owned tradeoff remains. Ask once, multiple-choice, with the recommended option first and the question restated in full.
8. Record the adopted choice as the next D entry before any code changes (`templates/decision.md`). Name the Oracle in the entry's context line with each panelist's recommendation and confidence. Dispatch the implementation separately.

## Output

Report each panelist's recommendation and confidence, the points of agreement and disagreement, and the root's decision or the precise question for the user. Never call Oracle advice a Tribunal ruling.
