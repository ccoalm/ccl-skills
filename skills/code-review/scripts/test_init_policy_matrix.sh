#!/usr/bin/env bash
# Policy-matrix regression for the reviewer init gate.
#
# This is the self-audit oracle, not another example-based suite: it states the
# intended policy independently of the implementation and crosses it over the
# init-event shape space through both parse paths.
#
# Its own ability to fail is CHECKED HERE, not asserted. The walk used to live in
# init_policy_matrix.py's docstring as a set of hand-maintained mismatch counts,
# with a note saying to re-run it by hand when the policy changes -- so every
# added row silently invalidated the recorded numbers, and nothing failed when
# they went stale. Each mutation below weakens the parser in a named way in a
# disposable copy; the oracle must report at least one mismatch for every one of
# them. A mutation that flips nothing is a finding about the oracle, so a
# mutation whose pattern no longer matches is a hard failure rather than a skip.
set -euo pipefail
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
parser="$script_dir/parse_probe_result.py"
policy="$script_dir/probe_init_policy.py"
tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT

parser_digests() {
  shasum -a 256 "$parser" "$policy" "$script_dir/probe_envelope.py"
}
pristine_digest="$(parser_digests)"

copy_parser() {
  local dest="$tmp_dir/$1"
  mkdir "$dest" && cp "$parser" "$policy" "$script_dir/probe_envelope.py" "$dest/" || return 1
  printf '%s/parse_probe_result.py\n' "$dest"
}

# control: the real parser must satisfy the oracle. The case count is captured
# because every mutant must run the SAME number of cases -- a mutant that dies
# early runs fewer, and its truncated output must not read as sensitivity.
# Captured with the failure path made visible: under `set -e` a plain assignment
# from a failing substitution aborts the script with the oracle's own output
# swallowed into the variable, so a mismatching control looked like a silent
# exit 1 with no diagnosis at all.
control_output=""
control_rc=0
control_output="$(python3 "$script_dir/init_policy_matrix.py")" || control_rc=$?
printf '%s\n' "$control_output"
if [ "$control_rc" -ne 0 ]; then
  printf 'the oracle does not pass against the real parser; the mutation walk below would prove nothing\n' >&2
  exit 1
fi
# Parsed with bash's own regex rather than a pipeline. Under `pipefail` a
# producer whose consumer exits early (`grep -q`, `head -1`) takes SIGPIPE and
# the pipeline reports failure, so a check would fail nondeterministically on
# large output depending on the pipe buffer -- and under `set -e` an assignment
# from such a substitution aborts the script outright.
control_cases=""
if [[ "$control_output" =~ cases:\ ([0-9]+) ]]; then
  control_cases="${BASH_REMATCH[1]}"
fi
if [ -z "$control_cases" ] || [ "$control_cases" -le 0 ]; then
  printf 'control run did not report a case count; the walk below would prove nothing\n' >&2
  exit 1
fi

# Performance & CLI-parity contract: init_policy_matrix.py must evaluate the
# 270-case matrix in-process (spawning <= 6 child Python processes for its
# bounded CLI parity smoke, rather than 270 subprocesses per matrix run) while
# still catching divergence in parse_probe_result.py's __main__ CLI entrypoint.
spawn_log="$tmp_dir/python_spawns.log"
: > "$spawn_log"
mkdir -p "$tmp_dir/py_spy"
cat > "$tmp_dir/py_spy/sitecustomize.py" <<'PY'
import os

log = os.environ.get("INIT_MATRIX_SPAWN_LOG")
root_pid = os.environ.get("INIT_MATRIX_ROOT_PID")
if log and root_pid and str(os.getpid()) != root_pid:
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(f"{os.getpid()}\n")
PY
PYTHONPATH="$tmp_dir/py_spy${PYTHONPATH:+:$PYTHONPATH}" INIT_MATRIX_SPAWN_LOG="$spawn_log" \
  python3 - "$script_dir/init_policy_matrix.py" <<'PY' >/dev/null
import os
import runpy
import sys

target = sys.argv[1]
os.environ["INIT_MATRIX_ROOT_PID"] = str(os.getpid())
sys.argv = [target]
try:
    runpy.run_path(target, run_name="__main__")
except SystemExit as exc:
    if exc.code not in (None, 0):
        raise
PY
spawn_count="$(wc -l < "$spawn_log" | tr -d ' ')"
if [ "$spawn_count" -gt 6 ]; then
  printf 'init_policy_matrix.py spawned %s child Python processes (expected <= 6 in-process + CLI parity smoke)\n' "$spawn_count" >&2
  exit 1
fi

cli_divergent="$(copy_parser mutant_cli_divergent)"
python3 - "$parser" "$cli_divergent" <<'PY'
import sys
from pathlib import Path

source, target = sys.argv[1:3]
text = Path(source).read_text(encoding="utf-8")
needle = 'if __name__ == "__main__":'
if text.count(needle) != 1:
    raise SystemExit(f"expected 1 __main__ guard, saw {text.count(needle)}")
Path(target).write_text(
    text.replace(needle, 'if __name__ == "__main__":\n    raise SystemExit(0)\nif False:'),
    encoding="utf-8",
)
PY
if cli_div_out="$(python3 "$script_dir/init_policy_matrix.py" "$cli_divergent" 2>&1)"; then
  printf 'init_policy_matrix.py missed a broken __main__ CLI entrypoint:\n%s\n' "$cli_div_out" >&2
  exit 1
fi

state_probe="$(copy_parser parser_single_use_globals)"
python3 - "$parser" "$state_probe" <<'PY'
import sys
from pathlib import Path

source, target = sys.argv[1:3]
text = Path(source).read_text(encoding="utf-8")
needle = "def main() -> int:"
if text.count(needle) != 1:
    raise SystemExit(f"expected 1 main() definition, saw {text.count(needle)}")
injected = (
    "_SINGLE_USE_GUARD = []\n\n\n"
    "def main() -> int:\n"
    "    if _SINGLE_USE_GUARD:\n"
    "        raise RuntimeError('module globals leaked across in-process runs')\n"
    "    _SINGLE_USE_GUARD.append(1)"
)
Path(target).write_text(text.replace(needle, injected, 1), encoding="utf-8")
PY
if ! state_out="$(python3 "$script_dir/init_policy_matrix.py" "$state_probe" 2>&1)"; then
  printf 'init_policy_matrix.py leaked module globals across in-process cases:\n%s\n' "$state_out" >&2
  exit 1
fi

# Each entry is NAME, then the literal to replace, then its replacement. The
# literals are chosen to be load-bearing lines rather than incidental text, so a
# refactor that moves them fails loudly here instead of quietly disarming the
# check.
mutate_and_expect_mismatch() {
  local name="$1" find="$2" replace="$3" out
  local mutant
  mutant="$(copy_parser "mutant_$name")" || return 1
  if ! python3 - "$policy" "${mutant%/*}/probe_init_policy.py" "$find" "$replace" <<'PY'
import sys
from pathlib import Path

source, target, find, replace = sys.argv[1:5]
text = Path(source).read_text(encoding="utf-8")
if text.count(find) != 1:
    print(f"pattern must match exactly once, matched {text.count(find)}", file=sys.stderr)
    raise SystemExit(1)
Path(target).write_text(text.replace(find, replace), encoding="utf-8")
PY
  then
    printf 'mutation %s could not be applied; its anchor moved -- the sensitivity check is disarmed, not passing\n' "$name" >&2
    return 1
  fi
  if out="$(python3 "$script_dir/init_policy_matrix.py" "$mutant" 2>&1)"; then
    printf 'mutation %s flipped NOTHING; the oracle cannot detect it:\n%s\n' "$name" "$out" >&2
    return 1
  fi
  # A nonzero exit is NECESSARY BUT NOT SUFFICIENT. A mutant that crashes,
  # raises, or breaks the module also exits nonzero, so accepting the exit code
  # alone would bank a broken build as proof of sensitivity -- a green verdict
  # structurally incapable of being red. Require positive evidence instead: the
  # full case count, a parsed positive mismatch total, and at least one MISMATCH
  # record naming a case.
  # Pure-bash matching, for the pipefail/SIGPIPE reason recorded at the control.
  local mutant_cases="" mutant_mismatches=""
  if [[ "$out" =~ cases:\ ([0-9]+)\ +mismatches:\ ([0-9]+) ]]; then
    mutant_cases="${BASH_REMATCH[1]}"
    mutant_mismatches="${BASH_REMATCH[2]}"
  fi
  if [ "$mutant_cases" != "$control_cases" ]; then
    printf 'mutation %s exited nonzero without completing the matrix (cases=%s, control=%s); that is a broken mutant, not detected sensitivity:\n%s\n' \
      "$name" "${mutant_cases:-none}" "$control_cases" "$out" >&2
    return 1
  fi
  if [ -z "$mutant_mismatches" ] || [ "$mutant_mismatches" -le 0 ]; then
    printf 'mutation %s exited nonzero but reported no positive mismatch count; the nonzero came from something other than a detected verdict change:\n%s\n' \
      "$name" "$out" >&2
    return 1
  fi
  # A crashing mutant DOES complete the matrix and DOES report mismatches: the
  # oracle catches each parser failure per case and records it as `unparseable`.
  # So the count alone still cannot tell "the policy verdict moved" from "the
  # parser is broken". Require at least one mismatch whose observed value is a
  # real verdict class, and refuse the run outright if any case came back
  # unparseable.
  # Matched as the VERDICT token, not as a bare substring: one legitimate case is
  # named `unparseable-identifier`, so a substring test rejects a perfectly good
  # mutant on the strength of a fixture's name.
  if [[ "$out" == *"got unparseable"* ]]; then
    printf 'mutation %s produced unparseable verdicts; that is a broken parser, not a detected verdict change:\n%s\n' "$name" "$out" >&2
    return 1
  fi
  # `refused` is the parser CLI's own answer and `unsanitized` the adapter
  # reporting a CLI-supplied name that could carry a sentence (policy F): both are
  # verdicts, not crashes.
  if ! [[ "$out" =~ MISMATCH[^$'\n']*got\ (tolerated|terminal|fallback|refused|unsanitized) ]]; then
    printf 'mutation %s reported a mismatch count with no MISMATCH record naming a real verdict class:\n%s\n' "$name" "$out" >&2
    return 1
  fi
  # First line via parameter expansion, not `| head -1`: the consumer would exit
  # after one line and the producer could take SIGPIPE, so under `pipefail` the
  # SUCCESS path itself would abort the suite on a mutant with enough output.
  printf '  sensitive to %s: %s\n' "$name" "${out%%$'\n'*}"
}

# The walk below REGISTERS its mutants instead of running them inline, so they can
# be dispatched concurrently further down. Registration changes nothing about what
# is asserted: every registered triple is handed to the same
# mutate_and_expect_mismatch above, unmodified.
mutation_names=()
mutation_finds=()
mutation_replaces=()
register_mutation() {
  mutation_names+=("$1")
  mutation_finds+=("$2")
  mutation_replaces+=("$3")
}

# Prove the guard above can actually fail before trusting any verdict it gives.
# The first version of this walk accepted ANY nonzero exit as sensitivity, so a
# mutant that merely broke the parser would have banked as proof — an
# independent review caught it, and this is the check that would have caught it
# here. A syntactically broken mutant completes the matrix and reports a full
# set of mismatches, so only the verdict-class requirement rejects it.
# A bare "it returned nonzero" would repeat the same defect one level up: the
# helper also returns nonzero when its anchor moved or the copy could not be
# written, and then the guard was never exercised at all. So require the
# SPECIFIC rejection reason in its stderr.
self_check_stderr="$tmp_dir/guard_self_check.err"
if mutate_and_expect_mismatch guard-self-check-broken-mutant \
  'def is_authority_name(name: str) -> bool:' \
  'def is_authority_name(name: str) -> bool  # deliberately broken' \
  >/dev/null 2>"$self_check_stderr"
then
  printf 'the walk accepted a BROKEN mutant as sensitivity; its own guard does not work, so every result below is meaningless\n' >&2
  exit 1
fi
if ! grep -q 'produced unparseable verdicts' "$self_check_stderr"; then
  printf 'the guard self-check failed for the WRONG reason, so the guard itself is unproven and every result below is meaningless:\n' >&2
  cat "$self_check_stderr" >&2
  exit 1
fi
printf '  guard self-check: a broken mutant is rejected, and for the right reason\n'

register_mutation tolerate-all-unknown-containers \
  '                if isinstance(value, (list, dict)) and value:
                    unknown_fields.add(field)' \
  '                if False:
                    unknown_fields.add(field)'

register_mutation drop-authority-name-guard \
  '    segments = re.split(r"[_.\-]+|(?<=[a-z0-9])(?=[A-Z])", name)' \
  '    return False'

register_mutation drop-authority-presence-requirement \
  'REQUIRED_PRESENT_INIT_FIELDS = ("permissionMode",)' \
  'REQUIRED_PRESENT_INIT_FIELDS = ()'

register_mutation drop-field-name-sanitizer \
  '    text = name if isinstance(name, str) else repr(name)' \
  '    return name if isinstance(name, str) else repr(name)'

# The MCP list is the one customization surface still required to be empty;
# dropping that requirement must flip every declared-mcp row.
register_mutation drop-mcp-empty-requirement \
  'REQUIRED_EMPTY_INIT_FIELDS = (
    "mcp_servers",
)' \
  'REQUIRED_EMPTY_INIT_FIELDS = ()'

# Vocabulary must stay data. Reading a populated skill/command/plugin list as a
# breach is exactly the outage class policy G removed -- a new host built-in or
# an installed plugin took the reviewer lane down while proving nothing -- so
# the oracle must see the class come back.
register_mutation judge-vocabulary-as-capability \
  '            elif field in KNOWN_VOCABULARY_INIT_FIELDS:
                # Vocabulary, not capability: any value, any shape. Whatever a
                # CLI release or an installed plugin lists here cannot be
                # invoked past the pinned `tools` set.
                continue' \
  '            elif field in KNOWN_VOCABULARY_INIT_FIELDS:
                if isinstance(value, (list, dict)) and value:
                    nonempty.add(field)'

# ...and the softer misreading: vocabulary as schema drift. Same outage, one
# client switch cheaper, still wrong.
register_mutation drift-on-vocabulary \
  '            elif field in KNOWN_VOCABULARY_INIT_FIELDS:
                # Vocabulary, not capability: any value, any shape. Whatever a
                # CLI release or an installed plugin lists here cannot be
                # invoked past the pinned `tools` set.
                continue' \
  '            elif field in KNOWN_VOCABULARY_INIT_FIELDS:
                if isinstance(value, (list, dict)) and value:
                    unknown_fields.add(field)'

# Dispatch the registered walk with bounded concurrency. The mutants are
# independent by construction: each creates its own directory under $tmp_dir
# and runs the oracle against that copy, sharing nothing writable. Only
# the SCHEDULE changes -- every assertion in mutate_and_expect_mismatch still runs
# once per mutant. This suite was CI's slowest single entry (pure subprocess time,
# zero sleeps), so serial dispatch left the runner's other cores idle.
# Output is replayed in REGISTRATION order so a parallel run reads like the serial
# one, and any failure's stderr is replayed before the run is failed.
mutation_jobs="${INIT_POLICY_MATRIX_JOBS:-${SUITE_JOBS:-4}}"
case "$mutation_jobs" in ''|*[!0-9]*) mutation_jobs=4 ;; esac
[ "$mutation_jobs" -ge 1 ] || mutation_jobs=1

walk_total=${#mutation_names[@]}
if [ "$walk_total" -lt 1 ]; then
  printf 'the mutation walk registered nothing; the sensitivity check is disarmed\n' >&2
  exit 1
fi

walk_i=0
while [ "$walk_i" -lt "$walk_total" ]; do
  # `-p` is load-bearing: plain `jobs -r` prints multi-line command text, so a
  # line count would read one running job as several and degrade to serial.
  while [ "$(jobs -rp 2>/dev/null | wc -l)" -ge "$mutation_jobs" ]; do sleep 0.1; done
  (
    # The status is recorded by an EXIT trap, and the helper is a SIMPLE command.
    # Putting the call in an `if` condition would disable errexit for the whole
    # function body, so an unguarded failure partway through could still be
    # followed by the helper's final successful command and bank as `ok`. As a
    # simple command under `set -e`, any such failure aborts the subshell and the
    # trap records the real status.
    trap 'printf "%s\n" "$?" >"$tmp_dir/walk_status_$walk_i"' EXIT
    mutate_and_expect_mismatch \
      "${mutation_names[$walk_i]}" "${mutation_finds[$walk_i]}" "${mutation_replaces[$walk_i]}" \
      >"$tmp_dir/walk_out_$walk_i" 2>"$tmp_dir/walk_err_$walk_i"
  ) &
  walk_i=$((walk_i + 1))
done
wait

# Every registered index must have written an EXPLICIT terminal status. A worker
# killed before it could report (fatal shell error, OOM, cancellation) leaves no
# file, and treating that absence as success would bank a mutant that never ran
# as proof of sensitivity — the same absence-means-pass defect this walk's own
# guard exists to prevent one level down.
walk_failed=0
walk_i=0
while [ "$walk_i" -lt "$walk_total" ]; do
  cat "$tmp_dir/walk_out_$walk_i" 2>/dev/null
  if [ ! -f "$tmp_dir/walk_status_$walk_i" ]; then
    printf 'mutation %s never reported a terminal status; its worker died without completing\n' \
      "${mutation_names[$walk_i]}" >&2
    cat "$tmp_dir/walk_err_$walk_i" 2>/dev/null >&2
    walk_failed=1
  elif [ "$(cat "$tmp_dir/walk_status_$walk_i")" != 0 ]; then
    cat "$tmp_dir/walk_err_$walk_i" >&2
    walk_failed=1
  fi
  walk_i=$((walk_i + 1))
done
if [ "$walk_failed" -ne 0 ]; then
  printf 'the mutation walk reported at least one non-sensitive or broken mutant (see above)\n' >&2
  exit 1
fi

if [ "$(parser_digests)" != "$pristine_digest" ]; then
  printf 'the mutation walk modified the real parser; every mutation must stay in a copy\n' >&2
  exit 1
fi

printf 'init_policy_matrix_ok\n'
