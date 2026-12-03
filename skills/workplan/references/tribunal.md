# Tribunal

The Tribunal is three independent, read-only judges who rule on a material conflict in the project's existing decisions. It decides the status and meaning of D entries that are in force. It does not design anything new. Use it when the user asks for it, when an audit finds contradictory or obsolete D entries, when a planned choice would contradict a D entry, or when an entry must be upheld, amended, superseded, retired or remanded. A forward-looking design question goes to the Oracle (`oracle.md`).

## Boundaries

- Judges are read-only. They never edit code, the decision log, the decision code or the docket.
- Every judge gets the identical frozen docket. Judges never see each other's votes.
- The root never applies a verdict automatically. It records the verdict and dispatches the implementation separately.

## Steps

1. Confirm jurisdiction. Name the contradiction, reform, retirement or remand question. Cite the D entries involved and the audit or evidence that exposed the conflict.
2. Read the controlling law: the relevant D entries, the decision code, and the exact source and test evidence. Don't rely on a summary when the primary evidence is available.
3. Freeze one docket. State the cases, the evidence, the authorities, the proposed dispositions, the product scope already authorized, and what the user reserved. Stop implementation in the affected area while the Tribunal sits.
4. Dispatch exactly three judges in parallel, at high effort or above, on different models where the harness offers them. Ask every judge to weigh textual and internal consistency, the consequences for the architecture and the product, and the risk to migrations and invariants.
5. Require a formal opinion from each. It cites the evidence, gives the reasoning and the conditions, states a confidence from 0 to 1, and votes exactly one of `uphold`, `amend`, `supersede`, `retire` or `remand`.
6. Wait for all three. A matching two-of-three disposition controls within authorized scope. A three-way split remands the case for a clearer docket. Never improvise a tie-breaker.
7. Send to the user any result that changes product intent, external authority, destructive scope or another user-owned tradeoff, whatever the vote.
8. Record the ruling as the next D entry. Update the Status line of each affected entry to name the ruling, and update its row in the decision code. Keep the historical reasoning. Never rewrite an old entry's body.
9. Dispatch the implementation separately. Judges never implement the ruling they reviewed.

## Output

Report the frozen docket, the three votes with their confidences, the controlling disposition or the remand, the referrals to the user, and the exact record updates required.
