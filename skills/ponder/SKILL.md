---
name: ponder
description: Weigh one tactical or admin decision before making it, alone and in a few minutes, by asking whether it's trivial, needed, a priority, costly or risky, by imagining the future after YES and after NO, and by checking how the same call went before. Use for operations, such as adopting a standing rule for how work runs, spending shared resources (a CI run, a deploy, an agent, an install), doing something hard to undo, or deciding whether to ask the user something; or when the user asks for /ponder. Design questions (how the product should work, a mechanism, a format, a tradeoff in the product's code) go to whatever design review the project uses (e.g. an oracle skill), not here. Not for routine steps a rule already settles.
---

# Ponder

Ponder one tactical or admin decision on your own, before acting on it. A design question goes to the project's design review instead, even when it looks small. It is a written check of a few minutes, not a panel. The output is a decision and the reason for it, short enough to put in a reply.

## Frame it

State the decision as one sentence, "Should I A?", with A concrete: who does what, when, and how often. A standing rule ("every time X, do A") is a different decision from a single case ("do A now"). Ponder the one that's really being decided.

## The questions

Answer each in one or two sentences, from evidence: logs, past runs, memory, git history. Where you're guessing, say so.

1. **Trivial?** If a wrong call costs almost nothing and is easy to undo, decide now and say so. Stop here.
2. **Costs.** What does A spend: time, CI minutes, the machine's CPU and disk (shared with the user's other work), tokens, the user's attention?
3. **Needed?** What breaks, or stays broken, without A? Who would notice, and when?
4. **Priority?** Does A move the project's current goal? If not, does it fix something users see now?
5. **Risks.** What can go wrong while doing A, and how hard is it to undo?
6. **Opportunity cost of YES.** What does doing A displace or delay?
7. **Opportunity cost of NO.** What's lost or put off by not doing A, and does that loss grow while we wait?
8. **Future after A.** Picture the state an hour, a day and a week after A, concretely.
9. **Future after not-A.** Picture the same points without A. Is there a cheaper trigger that reaches the same state, such as batching, a scheduled run or the next natural event?
10. **Done before?** Search memory, the transcript, git log and CI history for the same or a similar call. How did it go? Did the outcome match what was expected, and if not, what was different?

## Decide

- Pick the option whose future is better per unit of cost. Weigh the evidence from question 10 above intuitions.
- A standing rule may be conditional ("A when X, otherwise wait for Y"). That is often the right answer.
- If the decision belongs to the user (product intent, something destructive or external, a user-owned tradeoff), ask once. Restate the question in full.
- Otherwise decide and act. Don't ask the user to weigh in on a call within your remit.
- When the ponder changes a standing rule, update the memory that holds the rule.

## Output

Write a short table or list with the frame, an answer to each question, the decision and the reason. Then the action, or the memory change.

## Claude Code and Codex

This skill runs in both harnesses. `~/.agents/skills/workplan/references/harness.md` maps the mechanisms it names (background commands, agents, messages, resumes) onto each.
