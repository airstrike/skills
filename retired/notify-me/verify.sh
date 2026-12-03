#!/usr/bin/env bash
# First-run verification for notify-me: send a 6-digit code via SMS,
# confirm the user received it on NOTIFY_TO.
#
# Usage:
#   verify.sh                 # interactive: send + prompt + check in one go
#   verify.sh send            # non-interactive: send code, store state
#   verify.sh check <code>    # non-interactive: validate entered code

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE_FILE="$SCRIPT_DIR/.verify_state"
SEND_SH="$SCRIPT_DIR/send.sh"

TTL_SECONDS=600   # code valid for 10 minutes
MAX_ATTEMPTS=3

gen_code() {
    # 6 random digits via openssl (already a dep of send.sh for voice).
    printf '%06d' $(( 0x$(openssl rand -hex 3) % 1000000 ))
}

do_send() {
    local code expires
    code=$(gen_code)
    expires=$(( $(date +%s) + TTL_SECONDS ))

    # Store state BEFORE sending so a partial failure can still be checked.
    umask 077
    printf '%s %s %s\n' "$code" "$expires" 0 > "$STATE_FILE"

    # Reuse send.sh so we exercise the exact code path Claude would use.
    if ! "$SEND_SH" sms "notify-me verify: your code is $code (expires in 10 min)" >/dev/null; then
        rm -f "$STATE_FILE"
        echo "✗ SMS send failed — run setup.sh to (re)configure" >&2
        return 1
    fi
    # Surface the TO number (loaded by send.sh via .env) to the caller.
    # shellcheck disable=SC1091
    set -a; source "$SCRIPT_DIR/.env"; set +a
    echo "Code sent to $NOTIFY_TO. Run: $(basename "$0") check <code>"
}

do_check() {
    local input="${1:-}"
    input=$(printf '%s' "$input" | tr -cd '0-9')

    if [[ -z "$input" ]]; then
        echo "usage: $(basename "$0") check <6-digit-code>" >&2
        return 2
    fi
    if [[ ! -f "$STATE_FILE" ]]; then
        echo "✗ no pending verification — run: $(basename "$0") send" >&2
        return 1
    fi

    local code expires attempts now
    read -r code expires attempts < "$STATE_FILE"
    now=$(date +%s)

    if (( now > expires )); then
        rm -f "$STATE_FILE"
        echo "✗ code expired — run: $(basename "$0") send" >&2
        return 1
    fi

    if [[ "$input" == "$code" ]]; then
        rm -f "$STATE_FILE"
        echo "✓ verified — notify-me is wired up correctly"
        return 0
    fi

    attempts=$(( attempts + 1 ))
    if (( attempts >= MAX_ATTEMPTS )); then
        rm -f "$STATE_FILE"
        echo "✗ too many wrong attempts — run: $(basename "$0") send" >&2
        return 1
    fi
    printf '%s %s %s\n' "$code" "$expires" "$attempts" > "$STATE_FILE"
    echo "✗ wrong code ($attempts/$MAX_ATTEMPTS)" >&2
    return 1
}

do_interactive() {
    do_send
    local input
    printf 'Enter the code from your phone: '
    read -r input
    do_check "$input"
}

case "${1:-}" in
    "")         do_interactive ;;
    send)       do_send ;;
    check)      do_check "${2:-}" ;;
    -h|--help)
        sed -n '2,10p' "$0"
        ;;
    *)
        echo "unknown command: $1" >&2
        echo "usage: $(basename "$0") [send | check <code>]" >&2
        exit 2
        ;;
esac
