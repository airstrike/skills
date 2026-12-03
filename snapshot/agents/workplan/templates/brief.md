# Agent brief

Draft the brief in chat first. Critique it for anything superfluous, overprompted, stale or wrong, and send only the revision. A brief holds the goal, the facts the agent can't cheaply find, the hard rules that apply and the report you need. Leave out step-by-step plans, design guesses, long checklists, test commands it can work out, and context it can read in the repo or the D entries. Check that each rule still applies before writing it in. Delete every line below that doesn't apply.

```text
Work on #<N> (T<N>)<, #<M> (T<M>)>: <one-sentence outcome>.

Done means: <one observable check, such as "the form round-trips with an empty last field">.

What we know: <the error, the cause if known, the file or function, the commit it started in>.

Scope: <the files or areas it may change>. Out of scope: <what it must leave alone>.

Rules:
- Work on branch <branch> in your own worktree<, with its own target directory>. Run every build and test command from your worktree, never through the main checkout's path, so you never hold main's build lock. <Seed your target with a copy-on-write clone of main's: `mkdir -p target && cp -c -R <main>/target/debug target/`.>
- Follow <guides/STYLE.md> for new and changed code only. Don't refactor old code for style.
- Run only the tests you added or changed, by name. A small fix gets one small unit test at most.
- Don't run <the heavy suite / the full build / the end-to-end run>. Runtime and heavy builds are the root's. When you need one, finish everything else, commit, and end with "needs runtime", naming what to build and the check to run.
- Fix small gaps you hit. Propose only big ones.
- Don't touch CHANGELOG.md, plan/, the TODO file or the decision log. Don't create, close or comment on issues.
- Never stash, revert or reset tracked files in a shared checkout.
- Write plain sentences, one fact per sentence, in comments, docs and user-facing text. No slogans and no commas for emphasis. Comments describe the general mechanism and name no example app or private project.
- Commit as Conventional Commits (`type: subject`) <with no trailers>.

Report: a few lines on what changed and how you checked it, then this JSON:
{
  "closes": [{ "t": "T<N>", "issue": <N>, "comment": "<what changed, measurements, what now works, what's left and the issue it went to>" }],
  "changelog": [{ "text": "<what changed for a user>", "issues": [<N>], "refs": [] }],
  "new": [{ "category": "<category>", "text": "<a gap you found that no issue covers>", "title": "<short title>" }]
}
```

Notes for the root:

- Name every issue by both numbers, T and #.
- Name the repo's style guides when the agent writes code. Skip the line when the repo has none.
- Say "don't run X, another agent is" case by case when heavy runs would overlap. Never send that as a standing protocol.
- Brief on the outcome and one observable check. The issues are leads, not the spec.

## Style guides are imperative
After planning and before writing code, read `~/inboard-ai/guides/RUST_STYLE.md` and `~/inboard-ai/guides/OPAQUE.md`, revise the plan to comply, and check the diff against both before pushing. Cite OPAQUE ids in commits and reports.
