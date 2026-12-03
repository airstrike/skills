---
name: notify-me
description: Send an SMS or place a voice call to the user via Vonage when something in the current session needs their attention while they are AFK. Use when a long-running autonomous task (/loop iteration, scheduled trigger, background bash command, multi-hour work) is blocked and cannot make progress without the user — e.g. a decision only they can make, a destructive action that needs approval, a missing credential, or a failure that will not self-resolve. Do NOT use for routine status, non-urgent questions, interactive sessions where the user is clearly watching the transcript, or anything that can wait until the user returns on their own. This wakes the user — the bar is "they genuinely need to know right now."
argument-hint: "[status | verify | message]"
---

# notify-me

A paging channel to the user via Vonage (SMS + optional voice). This skill is
invoked two different ways and must behave differently in each case:

- **Autonomously by Codex**, when a blocking condition hits during unattended
  work (see "When to page" below).
- **Directly by the user** — they typed `/notify-me`. This is usually either
  first-run setup or a smoke test.

## Step 1 — always: check status first

Before anything else, run:

```
~/.Codex/skills/notify-me/send.sh status
```

The output says `state: configured` or `state: not-configured` with the
missing pieces listed. Branch on that.

## Step 2a — if `state: not-configured`

### When the user invoked you directly (setup-and-verify flow)

The user ran `/notify-me` on a machine where it isn't configured yet. Walk
them through first-time setup, then verify it works end-to-end.

1. Tell the user what's about to happen, then run setup directly. Do NOT
   hand them a `! setup.sh` command to paste — just invoke it yourself via
   the Bash tool. When run without a TTY, setup.sh falls back to native
   macOS dialogs that you can't see but the user can; the Bash tool call
   blocks until every dialog is filled in. That's expected — it can take
   a couple of minutes.

   First, tell them:

   > notify-me isn't configured on this machine yet. I'll launch setup now —
   > it'll pop ~5 macOS dialogs on your screen for Vonage credentials and
   > phone numbers. Dialogs may appear behind other windows; check the Dock
   > for the osascript / Script Editor icon if you don't see one. Secret
   > fields (API key + secret) use hidden input so they never flow through
   > this chat.
   >
   > What you'll need on hand:
   > - A Vonage account (dashboard.nexmo.com) — free trial is fine
   > - API key + API secret from the dashboard home
   > - A Vonage sender number (buy one under Numbers)
   > - Your own phone number to receive pages
   > - (Optional) a Voice Application ID + private key for voice calls

   Then run:

   ```
   ~/.Codex/skills/notify-me/setup.sh
   ```

2. When setup.sh exits, rerun `send.sh status` to confirm. If it's still
   not-configured, ask the user what happened (dialog cancelled? wrong
   value?); don't guess.

3. Once configured, run the verification challenge (split form, because
   you can't read interactive stdin through the Bash tool):

   ```
   ~/.Codex/skills/notify-me/verify.sh send
   ```

   This sends a 6-digit code to their phone. Ask them to read it to you,
   then:

   ```
   ~/.Codex/skills/notify-me/verify.sh check <code>
   ```

   Report the result. If it verifies, say so plainly — setup is complete and
   the skill will now page them when Codex is stuck autonomously.

### When you (Codex) were trying to autonomously page the user

Don't attempt setup on their behalf — credentials are their action to take.
Instead:

- State clearly in the transcript that notify-me is not configured, so the
  user could not be paged for this blocker.
- Continue the task if you can proceed without them, or stop and log the
  blocker prominently for when they return.
- Do not keep trying to send.

## Step 2b — if `state: configured`

### When you (Codex) were autonomously paging

Craft the message per "Message guidelines" below, then send via SMS (default)
or — only for truly urgent/time-critical blockers — voice:

```
~/.Codex/skills/notify-me/send.sh sms  "short actionable message"
~/.Codex/skills/notify-me/send.sh call "message to be spoken aloud"
```

After sending, stop and wait. Do not retry the failed action or escalate.
One page per distinct blocker per session — never re-page the same issue.

### When the user invoked you directly

They probably want to confirm it still works. Report the status summary
(already in your hands from step 1) and offer to run the verification
challenge. If they say yes (or anything like "test it"), run the split
`verify.sh send` → ask for code → `verify.sh check <code>` flow from 2a.

If the user passed a specific subcommand or message after `/notify-me`
(available in `$ARGUMENTS`), do the obvious thing:
- `status` → just show the status summary
- `verify` / `test` → run the verification flow
- anything else → treat it as a test message and SMS it to them

## When to page (criteria for autonomous use)

Page only when ALL of these are true:

1. The session cannot usefully continue without the user.
2. The work is unattended — /loop, scheduled trigger, long
   `run_in_background` bash, multi-hour refactor. They are not watching the
   transcript in real time.
3. The situation will not resolve on its own within a reasonable wait.

Good reasons to page:

- A destructive action (drop, force-push, rm -rf) needs explicit approval.
- A required credential / API key is missing.
- A decision only the user can make is blocking the next step.
- An autonomous task hit a hard failure (build broken, infra down) that
  will stay broken until they look at it.

Do NOT page for:

- Normal progress or completion of work — they can read the transcript.
- Questions that can wait until they return naturally.
- Interactive sessions where the user just wrote to you moments ago.
- Any issue you've already paged about in this session.

## Message guidelines

- **SMS**: under 160 characters. Lead with what you need from them.
  - Good: `"Need approval to drop table users_old. Reply or rerun with --confirm."`
  - Good: `"Build failing on main since migration — needs your eyes. Paused."`
  - Bad: `"Hi! Just wanted to let you know I encountered an issue..."`
- **Voice**: terse. They are probably not writing it down.
- **Never** include secrets, tokens, full error stacks, or PII. The Vonage
  message log is not a secure channel.
