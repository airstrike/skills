#!/usr/bin/env bash
# Interactive setup for notify-me.
#
# Non-sensitive config (phone numbers, application id) → .env
# Secrets (api key, api secret, voice private key) → macOS Keychain
#   as generic passwords under the `notify-me:*` service prefix
#
# Works two ways:
#   • From a terminal (TTY) — uses `read -s` to mask secrets.
#   • From any non-TTY caller (e.g. Claude Code's Bash tool) — falls back
#     to macOS `osascript` dialogs with hidden-answer fields so secrets
#     never flow through the conversation transcript.
#
# Structured as a wizard: an intro confirmation, numbered steps, and
# incremental save (values are written to .env / Keychain the moment they
# are entered — cancelling mid-wizard preserves prior progress so a rerun
# picks up where you left off).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/.env"
KEYCHAIN_PREFIX="notify-me"
ACCOUNT="$USER"

for cmd in security openssl curl; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "error: required command '$cmd' not found — this skill is macOS-only." >&2
        exit 1
    fi
done

# Decide input mode.
MODE=""
if ( exec 3</dev/tty ) 2>/dev/null; then
    exec 3</dev/tty
    MODE=tty
elif command -v osascript >/dev/null 2>&1; then
    MODE=gui
else
    echo "error: no way to prompt for input (no TTY and no osascript available)." >&2
    echo "Open a terminal and run: $SCRIPT_DIR/setup.sh" >&2
    exit 1
fi

kc_get() {
    security find-generic-password -a "$ACCOUNT" -s "$KEYCHAIN_PREFIX:$1" -w 2>/dev/null || true
}
kc_set() {
    security add-generic-password -a "$ACCOUNT" -s "$KEYCHAIN_PREFIX:$1" -w "$2" -U
}

env_get() {
    [[ -f $ENV_FILE ]] || return 0
    local line
    line=$(grep -E "^$1=" "$ENV_FILE" | head -1) || true
    printf '%s' "${line#*=}"
}

# Writes .env from the current VONAGE_FROM / NOTIFY_TO / VONAGE_APPLICATION_ID
# values. Called after each non-secret step so partial progress is preserved.
#
# Uses `if/then/fi` rather than `[[ cond ]] && echo` because, when the last
# command in a { } block under `set -e` short-circuits to a non-zero exit
# (as happens when the tested var is empty), the redirection wrapper and
# containing function both return 1, silently killing the script.
write_env() {
    umask 077
    {
        echo "# notify-me — non-sensitive config only."
        echo "# Secrets live in macOS Keychain ($KEYCHAIN_PREFIX:*). Managed by setup.sh."
        if [[ -n "${VONAGE_FROM:-}" ]];           then echo "VONAGE_FROM=$VONAGE_FROM"; fi
        if [[ -n "${NOTIFY_TO:-}" ]];             then echo "NOTIFY_TO=$NOTIFY_TO"; fi
        if [[ -n "${VONAGE_APPLICATION_ID:-}" ]]; then echo "VONAGE_APPLICATION_ID=$VONAGE_APPLICATION_ID"; fi
    } > "$ENV_FILE"
}

# Pre-load any existing values into variables so pre-fills work and
# incremental writes don't lose unrelated fields.
VONAGE_FROM=$(env_get VONAGE_FROM)
NOTIFY_TO=$(env_get NOTIFY_TO)
VONAGE_APPLICATION_ID=$(env_get VONAGE_APPLICATION_ID)

TOTAL_STEPS=5
if [[ -n "$VONAGE_APPLICATION_ID" ]]; then TOTAL_STEPS=6; fi
STEP_NUM=0

# --- GUI primitives (osascript) -------------------------------------------

gui_prompt() {
    # label, default → value on stdout; non-zero if user cancelled
    osascript - "$1" "$2" <<'APPLESCRIPT'
on run argv
    set theResult to display dialog (item 1 of argv) default answer (item 2 of argv) with title "notify-me setup"
    return text returned of theResult
end run
APPLESCRIPT
}
gui_prompt_secret() {
    # label → value on stdout; non-zero if user cancelled
    osascript - "$1" <<'APPLESCRIPT'
on run argv
    set theResult to display dialog (item 1 of argv) default answer "" with hidden answer with title "notify-me setup"
    return text returned of theResult
end run
APPLESCRIPT
}
gui_confirm() {
    # body, ok-label, cancel-label → returns 0 if ok, 1 if cancel
    osascript - "$1" "$2" "$3" <<'APPLESCRIPT' >/dev/null 2>&1
on run argv
    set theResult to display dialog (item 1 of argv) buttons {item 3 of argv, item 2 of argv} default button (item 2 of argv) with title "notify-me setup"
    if button returned of theResult is not (item 2 of argv) then error number -128
end run
APPLESCRIPT
}

# --- Wizard helpers --------------------------------------------------------

abort_wizard() {
    local at_step="${1:-}"
    echo >&2
    if [[ -n "$at_step" ]]; then
        echo "⏸ Setup cancelled at step $at_step of $TOTAL_STEPS." >&2
    else
        echo "⏸ Setup cancelled." >&2
    fi
    echo "  Any values entered before the cancel were saved. Rerun $(basename "$0") to continue." >&2
    exit 1
}

show_intro() {
    local voice_line=""
    if [[ $TOTAL_STEPS -eq 6 ]]; then voice_line=$'\n  6. Voice private key'; fi
    local body="This wizard will walk you through $TOTAL_STEPS steps to configure notify-me.

  1. Vonage sender number (your Vonage phone)
  2. Your phone number (where pages arrive)
  3. Voice Application ID (optional — blank for SMS-only)
  4. Vonage API key (hidden)
  5. Vonage API secret (hidden)$voice_line

Existing values are pre-filled — click OK on any step to keep them.
Cancel any step to stop. Previously-entered values are saved as you go."

    if [[ $MODE == gui ]]; then
        gui_confirm "$body" "Start" "Cancel" || abort_wizard
    else
        printf '\n%s\n\nPress Enter to start, or Ctrl-C to cancel: ' "$body" >&2
        IFS= read -r -u 3 _ || abort_wizard
    fi
}

# $1 = var name, $2 = field description, $3 = required (true|false)
wizard_plain() {
    STEP_NUM=$((STEP_NUM + 1))
    local name="$1" desc="$2" required="$3" current new_val
    eval "current=\${$name:-}"
    local label="Step $STEP_NUM of $TOTAL_STEPS: $desc"

    if [[ $MODE == gui ]]; then
        if new_val=$(gui_prompt "$label" "$current" 2>/dev/null); then
            eval "$name=\$new_val"
            if [[ "$required" == "true" && -z "$new_val" ]]; then
                abort_wizard "$STEP_NUM"
            fi
        else
            # Cancel
            if [[ "$required" == "true" && -z "$current" ]]; then
                abort_wizard "$STEP_NUM"
            fi
            eval "$name=\$current"
        fi
    else
        if [[ -n "$current" ]]; then
            printf '  [%d/%d] %s [%s]: ' "$STEP_NUM" "$TOTAL_STEPS" "$desc" "$current" >&2
        else
            printf '  [%d/%d] %s: ' "$STEP_NUM" "$TOTAL_STEPS" "$desc" >&2
        fi
        IFS= read -r -u 3 new_val
        if [[ -z "$new_val" ]]; then new_val="$current"; fi
        if [[ "$required" == "true" && -z "$new_val" ]]; then
            abort_wizard "$STEP_NUM"
        fi
        eval "$name=\$new_val"
    fi
    write_env
}

# $1 = keychain service suffix, $2 = field description, $3 = required (true|false)
wizard_secret() {
    STEP_NUM=$((STEP_NUM + 1))
    local service="$1" desc="$2" required="$3" existing input
    existing=$(kc_get "$service")
    local label="Step $STEP_NUM of $TOTAL_STEPS: $desc"
    if [[ -n "$existing" ]]; then
        label="$label
(already stored — click OK with a blank field, or Cancel, to keep it)"
    fi

    if [[ $MODE == gui ]]; then
        if input=$(gui_prompt_secret "$label" 2>/dev/null); then
            if [[ -n "$input" ]]; then
                kc_set "$service" "$input"
                echo "  ✓ $service saved to Keychain" >&2
            elif [[ -z "$existing" && "$required" == "true" ]]; then
                abort_wizard "$STEP_NUM"
            else
                echo "  (kept existing $service)" >&2
            fi
        else
            # Cancel
            if [[ -z "$existing" && "$required" == "true" ]]; then
                abort_wizard "$STEP_NUM"
            fi
            echo "  (kept existing $service)" >&2
        fi
    else
        if [[ -n "$existing" ]]; then
            printf '  [%d/%d] %s (stored — enter to keep): ' "$STEP_NUM" "$TOTAL_STEPS" "$desc" >&2
        else
            printf '  [%d/%d] %s: ' "$STEP_NUM" "$TOTAL_STEPS" "$desc" >&2
        fi
        IFS= read -r -s -u 3 input
        echo >&2
        if [[ -n "$input" ]]; then
            kc_set "$service" "$input"
            echo "  ✓ $service saved to Keychain" >&2
        elif [[ -z "$existing" && "$required" == "true" ]]; then
            abort_wizard "$STEP_NUM"
        fi
    fi
    # Return explicit success — otherwise the last branch's trailing test
    # could short-circuit to rc=1 under `set -e` and silently kill the script.
    return 0
}

wizard_voice_key() {
    STEP_NUM=$((STEP_NUM + 1))
    local existing keypath
    existing=$(kc_get vonage-private-key)
    local label="Step $STEP_NUM of $TOTAL_STEPS: Path to voice private key file (.key/.pem)"
    if [[ -n "$existing" ]]; then
        label="$label
(already stored — Cancel to keep it; enter a new path to replace)"
    else
        label="$label
(leave blank to skip — you can rerun setup to add it later)"
    fi

    if [[ $MODE == gui ]]; then
        if keypath=$(gui_prompt "$label" "" 2>/dev/null); then
            keypath="${keypath/#\~/$HOME}"
            if [[ -z "$keypath" ]]; then
                if [[ -z "$existing" ]]; then
                    echo "  (skipped — voice calls won't work until a key is added)" >&2
                fi
            elif [[ ! -f "$keypath" ]]; then
                echo "  ✗ file not found: $keypath — voice key not updated" >&2
            else
                kc_set "vonage-private-key" "$(cat "$keypath")"
                echo "  ✓ voice private key stored in Keychain" >&2
                echo "    (source file at $keypath untouched — delete it if you like)" >&2
            fi
        else
            if [[ -z "$existing" ]]; then
                echo "  (skipped — voice calls won't work until a key is added)" >&2
            fi
        fi
    else
        local hint=", enter to skip"
        if [[ -n "$existing" ]]; then hint=", enter to keep stored"; fi
        printf '  [%d/%d] Path to voice private key (.key/.pem%s): ' \
            "$STEP_NUM" "$TOTAL_STEPS" "$hint" >&2
        IFS= read -r -u 3 keypath
        keypath="${keypath/#\~/$HOME}"
        if [[ -z "$keypath" ]]; then
            if [[ -z "$existing" ]]; then echo "  (skipped)" >&2; fi
        elif [[ ! -f "$keypath" ]]; then
            echo "  ✗ file not found: $keypath — voice key not updated" >&2
        else
            kc_set "vonage-private-key" "$(cat "$keypath")"
            echo "  ✓ voice private key stored in Keychain" >&2
        fi
    fi
    return 0
}

# --- Run the wizard --------------------------------------------------------

echo
echo "notify-me setup"
echo "──────────────"
echo "  Input mode: $MODE ($([[ $MODE == gui ]] && echo 'macOS dialogs' || echo 'terminal prompts'))"
echo "  Non-secrets → $ENV_FILE"
echo "  Secrets     → macOS Keychain ($KEYCHAIN_PREFIX:*, account: $ACCOUNT)"
if [[ $MODE == gui ]]; then echo "  (Dialogs may open behind other windows — check the Dock.)"; fi
echo

show_intro

wizard_plain VONAGE_FROM           "Vonage sender number (E.164, e.g. +14155551234)" true
wizard_plain NOTIFY_TO             "Your phone number (where pages arrive, E.164)"   true
wizard_plain VONAGE_APPLICATION_ID "Voice Application ID (blank for SMS-only)"       false

# The voice-key step is conditional on having an application id. Adjust
# TOTAL_STEPS now that we know the final answer (affects subsequent labels).
if [[ -n "$VONAGE_APPLICATION_ID" ]]; then
    TOTAL_STEPS=6
else
    TOTAL_STEPS=5
fi

wizard_secret vonage-api-key    "Vonage API key"    true
wizard_secret vonage-api-secret "Vonage API secret" true

if [[ -n "$VONAGE_APPLICATION_ID" ]]; then
    wizard_voice_key
fi

# Normalize exit — belt-and-suspenders against any rogue [[ cond ]] returning 1.
true

echo
echo "✓ Setup complete."
echo
echo "Next: verify end-to-end with a challenge code to your phone:"
echo "    $SCRIPT_DIR/verify.sh"
