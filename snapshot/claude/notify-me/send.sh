#!/usr/bin/env bash
# Vonage notification sender for the notify-me skill.
#
# Usage:
#   send.sh status          # report whether the skill is configured (exit 0 if so)
#   send.sh sms  <message>  # send SMS to NOTIFY_TO
#   send.sh call <message>  # place voice call; message is read via TTS
#
# Non-sensitive config comes from .env; secrets come from macOS Keychain
# (service prefix: notify-me:*). Run setup.sh once to populate both.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/.env"
KEYCHAIN_PREFIX="notify-me"
ACCOUNT="$USER"

if [[ -f "$ENV_FILE" ]]; then
    set -a
    # shellcheck disable=SC1090
    source "$ENV_FILE"
    set +a
fi

kc_get() {
    security find-generic-password -a "$ACCOUNT" -s "$KEYCHAIN_PREFIX:$1" -w 2>/dev/null || true
}

# Keychain is authoritative for secrets: if Keychain has a value, use it even
# if the same-name env var is already set. This guards against stale shell
# exports (e.g. Claude Code's captured shell snapshot inherits VONAGE_API_SECRET
# from whenever the session started) silently overriding the user's real setup.
# Env is only used as a last-resort fallback when Keychain has nothing.
_kc_key=$(kc_get vonage-api-key)
_kc_secret=$(kc_get vonage-api-secret)
if [[ -n "$_kc_key" ]];    then VONAGE_API_KEY="$_kc_key";       fi
if [[ -n "$_kc_secret" ]]; then VONAGE_API_SECRET="$_kc_secret"; fi
VONAGE_API_KEY="${VONAGE_API_KEY:-}"
VONAGE_API_SECRET="${VONAGE_API_SECRET:-}"
VONAGE_FROM="${VONAGE_FROM:-}"
NOTIFY_TO="${NOTIFY_TO:-}"
VONAGE_APPLICATION_ID="${VONAGE_APPLICATION_ID:-}"
unset _kc_key _kc_secret

# Populates the global MISSING array with human-readable names of any
# required config that is absent. (Avoids bash-4-only nameref `local -n`
# so this skill works on macOS's default bash 3.2.)
MISSING=()
compute_missing() {
    MISSING=()
    [[ -n "$VONAGE_API_KEY" ]]    || MISSING+=("vonage-api-key (keychain: $KEYCHAIN_PREFIX:vonage-api-key)")
    [[ -n "$VONAGE_API_SECRET" ]] || MISSING+=("vonage-api-secret (keychain: $KEYCHAIN_PREFIX:vonage-api-secret)")
    [[ -n "$VONAGE_FROM" ]]       || MISSING+=("VONAGE_FROM (.env)")
    [[ -n "$NOTIFY_TO" ]]         || MISSING+=("NOTIFY_TO (.env)")
}

require_config() {
    compute_missing
    if (( ${#MISSING[@]} > 0 )); then
        {
            echo "error: notify-me is not configured. Missing:"
            for m in "${MISSING[@]}"; do echo "  - $m"; done
            echo
            echo "Run: ! $SCRIPT_DIR/setup.sh"
        } >&2
        exit 4
    fi
}

MODE="${1:-}"
MESSAGE="${2:-}"

case "$MODE" in
    status)
        compute_missing
        if (( ${#MISSING[@]} > 0 )); then
            echo "state: not-configured"
            echo "missing:"
            for m in "${MISSING[@]}"; do echo "  - $m"; done
            echo
            echo "run: ! $SCRIPT_DIR/setup.sh"
            exit 1
        fi
        if [[ -n "$VONAGE_APPLICATION_ID" ]] && [[ -n "$(kc_get vonage-private-key)" ]]; then
            voice="enabled (application $VONAGE_APPLICATION_ID)"
        else
            voice="sms-only"
        fi
        echo "state: configured"
        echo "sender:    $VONAGE_FROM"
        echo "notify-to: $NOTIFY_TO"
        echo "voice:     $voice"
        exit 0
        ;;

    sms)
        require_config
        [[ -n "$MESSAGE" ]] || { echo "usage: $(basename "$0") sms <message>" >&2; exit 2; }
        # Vonage SMS API expects E.164 without the leading + on both `to`
        # and `from` (an alphanumeric `from` passes through unchanged).
        response=$(curl -sS -X POST "https://rest.nexmo.com/sms/json" \
            --data-urlencode "api_key=$VONAGE_API_KEY" \
            --data-urlencode "api_secret=$VONAGE_API_SECRET" \
            --data-urlencode "from=${VONAGE_FROM#+}" \
            --data-urlencode "to=${NOTIFY_TO#+}" \
            --data-urlencode "text=$MESSAGE")
        echo "$response"
        if printf '%s' "$response" | grep -q '"status": *"0"'; then
            echo "✓ SMS sent to $NOTIFY_TO" >&2
            exit 0
        fi
        echo "✗ SMS send failed" >&2
        exit 1
        ;;

    call)
        require_config
        [[ -n "$MESSAGE" ]] || { echo "usage: $(basename "$0") call <message>" >&2; exit 2; }
        [[ -n "$VONAGE_APPLICATION_ID" ]] || {
            echo "error: VONAGE_APPLICATION_ID not set — voice calls require a Voice application. Rerun setup.sh." >&2
            exit 4
        }
        if [[ -z "$(kc_get vonage-private-key)" ]]; then
            echo "error: voice private key not in Keychain — rerun setup.sh." >&2
            exit 4
        fi

        now=$(date +%s)
        exp=$((now + 60))
        jti=$(uuidgen 2>/dev/null || python3 -c 'import uuid; print(uuid.uuid4())')

        b64url() { openssl base64 -A | tr -d '=' | tr '/+' '_-'; }

        header_json='{"alg":"RS256","typ":"JWT"}'
        payload_json=$(printf '{"application_id":"%s","iat":%d,"exp":%d,"jti":"%s"}' \
            "$VONAGE_APPLICATION_ID" "$now" "$exp" "$jti")

        header_b64=$(printf '%s'  "$header_json"  | b64url)
        payload_b64=$(printf '%s' "$payload_json" | b64url)
        signing_input="$header_b64.$payload_b64"

        # Feed the private key to openssl via process substitution so it
        # never lands on disk.
        signature=$(printf '%s' "$signing_input" \
            | openssl dgst -sha256 -sign <(kc_get vonage-private-key) -binary \
            | b64url)
        jwt="$signing_input.$signature"

        message_json=$(MSG="$MESSAGE" python3 -c 'import json, os; print(json.dumps(os.environ["MSG"]))')

        body=$(cat <<EOF
{
  "to": [{"type": "phone", "number": "${NOTIFY_TO#+}"}],
  "from": {"type": "phone", "number": "${VONAGE_FROM#+}"},
  "ncco": [
    {"action": "talk", "text": $message_json, "bargeIn": false, "loop": 2}
  ]
}
EOF
)

        response=$(curl -sS -X POST "https://api.nexmo.com/v1/calls" \
            -H "Authorization: Bearer $jwt" \
            -H "Content-Type: application/json" \
            -d "$body")
        echo "$response"
        if printf '%s' "$response" | grep -q '"status":"started"'; then
            echo "✓ Call initiated to $NOTIFY_TO" >&2
            exit 0
        fi
        echo "✗ Call failed" >&2
        exit 1
        ;;

    "")
        echo "usage: $(basename "$0") <status|sms|call> [message]" >&2
        exit 2
        ;;
    *)
        echo "unknown mode: $MODE (expected 'status', 'sms', or 'call')" >&2
        exit 2
        ;;
esac
