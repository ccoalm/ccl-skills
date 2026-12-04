#!/usr/bin/env bash
# Extraction-owned review wrapper: every call is one single-shot pass of the
# diff-first runner (code-review/scripts/review_diff.py).
#
# A non-wording extraction owes one review and one challenge, plus a delta pass
# per later change (references/dual-track-review-gate.md). The runner reads the
# candidate itself, so the packet cap and the per-client limits of the packet
# controller do not apply. This wrapper pins what the lane must not inherit
# from daily review: reviewers run on the local host (never an Orca worker, whose
# answering turn the runner cannot see), only the clients in
# CODE_REVIEW_CLIENT_ORDER run, a challenge has a focus, and no option can open a
# tracked review chain.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
RUNNER="$SCRIPT_DIR/../../code-review/scripts/review_diff.py"

fail() {
  echo "extraction_review_gate_error: $*" >&2
  exit 2
}

usage() {
  cat <<'EOF'
usage: extraction_review_gate.sh --mode review|challenge --cwd REPO --intent TEXT
                                 --implementer-family FAMILY [--focus TEXT]
                                 [--base REV] [--out FILE] [other review_diff.py options]

One single-shot review or challenge of an extraction change, run by
code-review/scripts/review_diff.py. A challenge needs a --focus that is not blank.

Fixed by this wrapper: --host local, placed after your arguments; the client
order is CODE_REVIEW_CLIENT_ORDER when set, else the runner's default order.
Refused: --host and --client-order in any spelling, and every review-chain,
challenge-budget and completion option.

Exit: 0 passed, 1 findings, 2 anything that is not a verdict (which may leave
no result file). stdout is the runner's summary line and one line per finding;
the result JSON is the --out file.

The runner's own options follow.
EOF
}

mode=""
expect=""      # the option whose value the next argument is
focus=""
focus_seen=0
help=0
for arg in "$@"; do
  # Refusals come first, so an option cannot hide in the place of a value, and
  # every argument is checked before help is shown.
  case "$arg" in
    -h|--help) help=1; continue ;;
    # Prefixes cover the runner's unambiguous abbreviations as well as the
    # full spellings, so a shortened flag cannot slip through.
    --ho*)
      fail "the extraction lane runs reviewers on the local host; do not pass $arg" ;;
    --cl*)
      fail "the extraction lane takes its client order from CODE_REVIEW_CLIENT_ORDER; do not pass $arg" ;;
    --challenge-b*|--challenge-i*)
      fail "the extraction lane fixes the challenge budget and index; do not pass $arg" ;;
    # --pri and --co abbreviate controller chain options; no runner option starts so.
    --review-c*|--review-l*|--au*|--pri*|--pre*|--co*|--fi*)
      fail "the extraction lane is single-shot; review-chain option $arg is not accepted" ;;
  esac
  case "$expect" in
    mode) mode="$arg"; expect=""; continue ;;
    focus) focus="$arg"; expect=""; continue ;;
  esac
  case "$arg" in
    --mode) expect=mode ;;
    --mode=*) mode="${arg#--mode=}" ;;
    # argparse accepts any prefix of --focus that is unambiguous; no other
    # runner option starts with --f.
    --f=*|--fo=*|--foc=*|--focu=*|--focus=*) focus="${arg#*=}"; focus_seen=1 ;;
    --f|--fo|--foc|--focu|--focus) expect=focus; focus=""; focus_seen=1 ;;
  esac
done

if [[ "$help" == 1 ]]; then
  usage
  exec python3 "$RUNNER" --help
fi

case "$mode" in
  review|challenge) ;;
  "") fail "pass --mode review or --mode challenge" ;;
  *) fail "the extraction lane runs only --mode review or --mode challenge, not $mode" ;;
esac

# Blank is judged on the text the runner will send: the argument decoded as
# UTF-8 as the runner decodes it, then Python's strip, so a focus of Unicode
# spaces (a no-break space under any locale) is blank too.
if [[ "$mode" == challenge ]]; then
  if [[ "$focus_seen" == 0 ]] || ! python3 -c '
import sys
text = sys.argv[1].encode("utf-8", "surrogateescape").decode("utf-8", "replace")
sys.exit(0 if text.strip() else 1)' "$focus"; then
    fail "a challenge needs --focus naming what to attack hardest"
  fi
fi

if [[ ! -f "$RUNNER" ]]; then
  fail "code-review/scripts/review_diff.py is unavailable"
fi

# The fixed values go last, after every caller argument, so the runner's
# last-wins parsing keeps them even for an option this wrapper did not foresee.
fixed=(--host local)
if [[ -n "${CODE_REVIEW_CLIENT_ORDER+set}" ]]; then
  fixed+=(--client-order "$CODE_REVIEW_CLIENT_ORDER")
fi

exec python3 "$RUNNER" "$@" "${fixed[@]}"
