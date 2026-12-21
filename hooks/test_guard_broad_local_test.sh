#!/usr/bin/env bash
# Behavior matrix for hooks/guard-broad-local-test.sh. Requires jq, because the
# hook degrades to allowing every command without it and a suite that ran that
# way would pass while proving nothing.
#
# Each row runs the hook on a command and states whether it must deny. Allowed
# rows sit beside denied rows that share their shape, so a tightening that
# over-fires turns a row red instead of shipping.
set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
HOOK="${BROAD_TEST_HOOK:-$SCRIPT_DIR/guard-broad-local-test.sh}"
[ -f "$HOOK" ] || { echo "FAIL: hook not found: $HOOK" >&2; exit 1; }
command -v jq >/dev/null 2>&1 || { echo "FAIL: jq required for this suite" >&2; exit 1; }
bash -n "$HOOK" || { echo "FAIL: hook is not syntactically valid" >&2; exit 1; }

pass=0; fail=0
ERR=$(mktemp "${TMPDIR:-/tmp}/broad-test-suite-XXXXXX") || exit 1
trap 'rm -f "$ERR"' EXIT INT TERM

check() { # check <deny|allow> <command> [tool_name]
  local want="$1" cmd="$2" tool="${3:-Bash}" out rc got
  out=$(jq -nc --arg c "$cmd" --arg t "$tool" '{tool_name:$t,tool_input:{command:$c}}' \
    | bash "$HOOK" 2>"$ERR"); rc=$?
  if [ "$rc" -ne 0 ] || [ -s "$ERR" ]; then
    fail=$((fail+1)); printf 'FAIL  [exit=%s or stderr]  %s\n' "$rc" "$cmd" >&2; return
  fi
  got=allow
  if [ -n "$out" ]; then
    if [ "$(printf '%s' "$out" | jq -r '.hookSpecificOutput.permissionDecision')" = deny ] \
       && printf '%s' "$out" | jq -e '.hookSpecificOutput.permissionDecisionReason | test("CCL_BROAD_TEST_REASON=user-request")' >/dev/null; then
      got=deny
    else
      got=malformed
    fi
  fi
  if [ "$got" = "$want" ]; then pass=$((pass+1)); else
    fail=$((fail+1)); printf 'FAIL  [want %s, got %s]  %s\n' "$want" "$got" "$cmd" >&2
  fi
}

# Whole suites, across the stacks the guard covers.
check deny 'make test-scenario'
check deny 'make test-integration'
check deny 'make test'
check deny 'make -j4 test-e2e'
check deny 'GOLANGCI_LINT=/tmp/x make test-scenario'
check deny 'npm test'
check deny 'npm run test'
check deny 'npm run test:integration'
check deny 'npm --prefix app test'
check deny 'pnpm test'
check deny 'pnpm run test:e2e'
check deny 'yarn test'
check deny 'bun test'
check deny 'pytest'
check deny 'pytest -q'
check deny 'python -m pytest'
check deny 'uv run pytest -q'
check deny 'timeout 600 pytest'
check deny 'npx playwright test'
check deny 'node --test'
check deny 'node --test test/**/*.test.ts'
check deny 'go test ./...'
check deny 'go test -race -count=1 ./...'
check deny 'go test -tags scenario ./test/scenario/...'
check deny 'cd service && make test-scenario'
check deny 'make check; make test-scenario'

# A selector, file or package narrows the same runner.
check allow 'make test-scenario RUN=TestAnswers'
check allow 'make test-scenario FULL=1'
check allow 'go test -run TestX ./...'
check allow 'go test -run=TestX ./test/scenario/...'
check allow 'go test ./internal/card/...'
check allow 'go test ./internal/card'
check allow 'pytest -k billing'
check allow 'pytest tests/unit/test_card.py'
check allow 'pytest tests/unit'
check allow 'pytest tests/test_card.py::test_one'
check allow 'npm test -- test/unit/card.test.ts'
check allow 'npm run test:integration -- --test-name-pattern card'
check allow 'node --test test/unit/card.test.ts'
check allow 'npx playwright test e2e/login.spec.ts'
check allow 'npx playwright test --grep login'
check allow 'pnpm test -t card'
check allow 'pnpm -s test src/legacyHandoff'
check allow 'npm test -- card'
check deny  'npm test > test.log 2>&1'
check deny  'pnpm test 2>&1 | tail -20'
check deny  'pnpm test && git push'
check allow 'npx playwright test login'
check allow 'pytest src/widget'
check allow 'pytest -x src/widget/test_card.py'
check allow 'node --test smoke.js'
check deny  'pytest --tb short'
check deny  'node --test --test-reporter spec'
check allow 'pytest --tb short tests/unit/test_card.py'
# Accepted residual, pinned: a Playwright option value reads as a name filter.
check allow 'npx playwright test --reporter line'
check deny  'npm test > tests/output.log'
check deny  'npm test 2>&1 >tests/out.log'
check allow 'make -C tests check'
check deny  'make -C service test-scenario'
check allow 'npm install integration'
check deny  'npm --prefix app run test:e2e'
check deny  'npm run -s test:integration > out.log 2>&1'
check deny  'pnpm run --silent test:e2e'
check deny  'npm run test:integration -- --test-reporter=tap'
check allow 'npm run -s test:integration -- test/integration/card.test.ts'

# Stated exceptions pass; anything else in that slot does not.
check allow 'CCL_BROAD_TEST_REASON=user-request make test-scenario'
check allow 'CCL_BROAD_TEST_REASON=ci-failure npm test'
check allow 'CCL_BROAD_TEST_REASON=repo-wide pytest'
check allow 'CCL_BROAD_TEST_REASON=repo-required npm test'
check deny  'CCL_BROAD_TEST_REASON= make test-scenario'
check deny  'CCL_BROAD_TEST_REASON=because make test-scenario'
check deny  'FULL=0 pytest'
check deny  'make test-scenario FULL=false'

# Reading about tests is not running them.
check allow 'go test -list . ./...'
check allow 'pytest --collect-only'
check allow 'pytest --help'
check allow 'make -n test-scenario'

# Repository lanes and named subsets stay the repository's call.
check allow 'make check'
check allow 'make test-fast'
check allow 'make test-repo-gates'
check allow 'npm run verify'
check allow 'npm run test:unit'
check allow 'npm run test:contract'
check allow 'npm install'
check allow 'make build'

# Mentions are not runs.
check allow 'git commit -m "run make test-scenario and npm test"'
check allow 'git commit -m "fixed; npm test passes"'
check allow 'echo "\"; npm test; \""'
check allow 'git commit -m "summary
npm test
"'
check allow "git commit -m 'summary
make test-scenario
'"
check allow 'git commit -m "summary
pytest
"'
check allow "git commit -m 'summary
pytest
'"
check allow "git commit -F - <<'MSG'
Keep long suites off the local default

make test-integration and make test-scenario now need RUN
MSG"
# Accepted residual, pinned so it stays deliberate: nothing after a heredoc is checked.
check allow "cat > notes.txt <<'EOF'
EOF
make test-scenario"

check allow 'grep -n pytest pyproject.toml'
check allow 'cat pytest.ini'
check allow 'pip install pytest'
check allow 'which pytest'
check allow 'echo go test ./...'
check allow 'ls test/scenario'
check allow 'pytest-cov --version'

# Only the Bash tool is in scope, and an empty payload is not a failure.
check allow 'make test-scenario' Edit
out=$(printf '{}' | bash "$HOOK" 2>"$ERR"); rc=$?
if [ "$rc" -eq 0 ] && [ -z "$out" ] && [ ! -s "$ERR" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  empty payload must stay silent' >&2; fi

# Without jq the hook allows, so a missing tool cannot block a repository's tests.
NOJQ=$(mktemp -d "${TMPDIR:-/tmp}/broad-test-nojq-XXXXXX") || exit 1
for t in bash head sed grep tr; do ln -s "$(command -v "$t")" "$NOJQ/$t"; done
out=$(printf '{"tool_input":{"command":"make test-scenario"}}' | PATH="$NOJQ" bash "$HOOK" 2>"$ERR"); rc=$?
rm -rf "$NOJQ"
if [ "$rc" -eq 0 ] && [ -z "$out" ] && [ ! -s "$ERR" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  missing jq must allow' >&2; fi

# The same holds for any other tool the scan uses: here jq works and tr is gone.
NOTR=$(mktemp -d "${TMPDIR:-/tmp}/broad-test-notr-XXXXXX") || exit 1
for t in bash head sed grep awk jq; do ln -s "$(command -v "$t")" "$NOTR/$t"; done
out=$(printf '{"tool_input":{"command":"make test-scenario"}}' | PATH="$NOTR" bash "$HOOK" 2>"$ERR"); rc=$?
rm -rf "$NOTR"
if [ "$rc" -eq 0 ] && [ -z "$out" ] && [ ! -s "$ERR" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  missing tr must allow' >&2; fi

# A tool that is present but fails mid-scan must allow too.
BADTR=$(mktemp -d "${TMPDIR:-/tmp}/broad-test-badtr-XXXXXX") || exit 1
for t in bash head sed grep awk jq; do ln -s "$(command -v "$t")" "$BADTR/$t"; done
printf '#!/bin/sh\nexit 1\n' > "$BADTR/tr"; chmod +x "$BADTR/tr"
out=$(printf '{"tool_input":{"command":"npm test"}}' | PATH="$BADTR" bash "$HOOK" 2>"$ERR"); rc=$?
rm -rf "$BADTR"
if [ "$rc" -eq 0 ] && [ -z "$out" ] && [ ! -s "$ERR" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  failing tr must allow' >&2; fi

# A failure early in the file-selector pipeline must allow, not read as "no
# selector". This grep fails only for the -Ev stage and is real grep otherwise.
BADGREP=$(mktemp -d "${TMPDIR:-/tmp}/broad-test-badgrep-XXXXXX") || exit 1
for t in bash head sed awk jq tr; do ln -s "$(command -v "$t")" "$BADGREP/$t"; done
printf '#!/bin/sh\n[ "$1" = -Ev ] && { while read -r _; do :; done; exit 2; }\nexec %s "$@"\n' "$(command -v grep)" > "$BADGREP/grep"
chmod +x "$BADGREP/grep"
out=$(jq -nc '{tool_input:{command:"npm test -- --runInBand tests/unit/card.test.js"}}' | PATH="$BADGREP" bash "$HOOK" 2>"$ERR"); rc=$?
rm -rf "$BADGREP"
if [ "$rc" -eq 0 ] && [ -z "$out" ] && [ ! -s "$ERR" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  failing grep stage must allow' >&2; fi

# Hosts and CI runners (Node, Python, .NET) can invoke hooks with SIGPIPE ignored.
# Neither a heredoc exceeding the pipe buffer nor an early-exiting tool may leak
# `write error: Broken pipe` onto stderr.
if command -v python3 >/dev/null 2>&1; then
  SIGIGN_DIR=$(mktemp -d "${TMPDIR:-/tmp}/broad-test-sigign-XXXXXX") || exit 1
  for t in bash head sed grep awk jq; do ln -s "$(command -v "$t")" "$SIGIGN_DIR/$t"; done
  printf '#!/bin/sh\nexit 1\n' > "$SIGIGN_DIR/tr"; chmod +x "$SIGIGN_DIR/tr"
  if python3 - "$HOOK" "$SIGIGN_DIR" <<'PY'
import json, os, signal, subprocess, sys

hook, badtr_dir = sys.argv[1], sys.argv[2]
big_heredoc = "git commit -F - <<'MSG'\n" + ("x" * 70000) + "\nmake test-scenario\nMSG"
p1 = subprocess.run(
    ["bash", hook],
    input=json.dumps({"tool_name": "Bash", "tool_input": {"command": big_heredoc}}).encode(),
    capture_output=True,
    restore_signals=False,
    preexec_fn=lambda: signal.signal(signal.SIGPIPE, signal.SIG_IGN),
)
env = dict(os.environ, PATH=badtr_dir)
big_npm = "npm test " + ("y" * 70000)
p2 = subprocess.run(
    ["bash", hook],
    input=json.dumps({"tool_name": "Bash", "tool_input": {"command": big_npm}}).encode(),
    env=env,
    capture_output=True,
    restore_signals=False,
    preexec_fn=lambda: signal.signal(signal.SIGPIPE, signal.SIG_IGN),
)
if p1.returncode != 0 or p1.stdout or p1.stderr:
    sys.stderr.write(f"heredoc sigign failed: rc={p1.returncode} out={p1.stdout!r} err={p1.stderr!r}\n")
    sys.exit(1)
if p2.returncode != 0 or p2.stdout or p2.stderr:
    sys.stderr.write(f"badtr sigign failed: rc={p2.returncode} out={p2.stdout!r} err={p2.stderr!r}\n")
    sys.exit(1)
PY
  then
    pass=$((pass+1))
  else
    fail=$((fail+1)); echo 'FAIL  ignored SIGPIPE must stay silent on heredoc and failing tool' >&2
  fi
  rm -rf "$SIGIGN_DIR"
fi

# Repeat check: the same unselected lane on the same working tree in one session
# is denied; any tree change, another session, a selection, or a stated
# interruption allows. Each row runs in a fresh state directory unless it says
# otherwise, so rows do not lean on each other's records.
REP=$(mktemp -d "${TMPDIR:-/tmp}/broad-test-repeat-XXXXXX") || exit 1
trap 'rm -f "$ERR"; rm -rf "$REP"' EXIT INT TERM
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.invalid GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.invalid
git init -q "$REP/repo" && git -C "$REP/repo" commit -q --allow-empty -m init
mkdir -p "$REP/repo/svc" "$REP/plain" "$REP/state"

hook_r() { # hook_r <command> [session] [cwd]: prints deny or allow
  local out
  out=$(jq -nc --arg c "$1" --arg s "${2-sess-1}" --arg d "${3-$REP/repo}" \
    '{tool_name:"Bash",tool_input:{command:$c},session_id:$s,cwd:$d}' \
    | XDG_STATE_HOME="$REP/state" bash "$HOOK" 2>"$ERR")
  if [ -s "$ERR" ]; then echo stderr; return; fi
  if [ -z "$out" ]; then echo allow
  elif printf '%s' "$out" | jq -e '.hookSpecificOutput.permissionDecision == "deny"
      and (.hookSpecificOutput.permissionDecisionReason | test("已经跑过") and test("CCL_BROAD_TEST_REASON=interrupted"))' >/dev/null; then
    echo deny
  else echo malformed; fi
}
rcheck() { # rcheck <label> <want...> -- <command> [session] [cwd]: runs the command once per want
  local label="$1" got; shift; local wants=()
  while [ "$1" != -- ]; do wants+=("$1"); shift; done; shift
  for w in "${wants[@]}"; do
    got=$(hook_r "$@")
    if [ "$got" = "$w" ]; then pass=$((pass+1)); else
      fail=$((fail+1)); printf 'FAIL  [repeat %s: want %s, got %s]  %s\n' "$label" "$w" "$got" "$1" >&2
    fi
  done
}
fresh() { rm -rf "$REP/state"; mkdir -p "$REP/state"; }

fresh; rcheck same-tree allow deny -- 'make check'
fresh; rcheck redirect-and-pipe allow deny -- 'make check > /tmp/x.log 2>&1; tail -5 /tmp/x.log'
fresh; rcheck npm-verify allow deny -- 'npm run verify'
fresh; rcheck repo-wide-does-not-clear allow deny -- 'CCL_BROAD_TEST_REASON=repo-wide go test -race ./...'
fresh; rcheck repo-required-does-not-clear allow deny -- 'CCL_BROAD_TEST_REASON=repo-required make test'
fresh; rcheck cd-prefix allow deny -- "cd $REP/repo && make check"
fresh; rcheck selected-case allow allow -- 'go test -run TestX ./...'
fresh; rcheck named-file allow allow -- 'npm test -- src/a.test.ts'
fresh; rcheck not-a-lane allow allow -- 'npm ci'
fresh; rcheck lint allow allow -- 'make lint'
fresh; rcheck no-session allow allow -- 'make check' ''
fresh; rcheck bad-session allow allow -- 'make check' '../x'
fresh; rcheck not-git allow allow -- 'make check' sess-1 "$REP/plain"
fresh; rcheck variable-cd allow allow -- 'cd $W && make check'

# A tree change between runs allows; the same tree after it denies again.
fresh; rcheck edit-between allow -- 'make check'
echo x > "$REP/repo/a.txt"
rcheck edit-between allow deny -- 'make check'
echo y > "$REP/repo/a.txt"
rcheck edit-content-between allow -- 'make check'
git -C "$REP/repo" add a.txt && git -C "$REP/repo" commit -q -m a
rcheck commit-between allow -- 'make check'
echo z >> "$REP/repo/a.txt"
rcheck tracked-edit-between allow deny -- 'make check'
git -C "$REP/repo" checkout -q -- a.txt

# Overrides, sessions and directories.
fresh; rcheck interrupted allow -- 'make check'; rcheck interrupted-stated allow -- 'CCL_BROAD_TEST_REASON=interrupted make check'
fresh; rcheck user-request allow -- 'make check'; rcheck user-request-stated allow -- 'CCL_BROAD_TEST_REASON=user-request make check'
fresh; rcheck other-session allow -- 'make check'; rcheck other-session allow -- 'make check' sess-2
fresh; rcheck other-lane allow -- 'make check'; rcheck other-lane allow -- 'make test-fast'
fresh; rcheck make-dir-off allow allow -- 'make -C svc check'
fresh; rcheck later-cd-off allow allow -- 'git status; cd svc && make check'
fresh; rcheck pushd-off allow allow -- 'pushd svc && make check'
fresh; rcheck subdir-cd allow -- 'cd svc && make check'; rcheck subdir-cd allow -- 'make check'; rcheck subdir-cd deny -- 'cd svc && make check'
fresh; rcheck set-then-cd allow deny -- "set -o pipefail; cd $REP/repo && make check 2>&1 | tail -5"
fresh; rcheck pwd-cd allow deny -- 'cd "$PWD/svc" && make check'
fresh; rcheck other-var-cd allow allow -- 'cd "$W/svc" && make check'
fresh; rcheck env-arg allow -- 'make check PLATFORM=linux'; rcheck env-arg allow -- 'make check PLATFORM=darwin'; rcheck env-arg deny -- 'make check PLATFORM=linux'
fresh; rcheck compound allow -- 'make check && npm run verify'; rcheck compound allow -- 'npm run verify'; rcheck compound deny -- 'make check && npm run verify'
fresh; rcheck full-opt-in allow deny -- 'make test-scenario FULL=1'
fresh; rcheck cargo-filter allow allow -- 'cargo test test_parse'
fresh; rcheck cargo-bare allow deny -- 'cargo test'
fresh; rcheck playwright allow deny -- 'CCL_BROAD_TEST_REASON=repo-required playwright test'
fresh; rcheck heredoc-first allow deny -- $'cat > b.txt <<\'EOF\'\nhello\nEOF\nmake check'
fresh; rcheck interrupted-scope allow -- 'CCL_BROAD_TEST_REASON=repo-required make test'; rcheck interrupted-scope allow -- 'CCL_BROAD_TEST_REASON=interrupted make test'
rm -f "$REP/repo/b.txt"

# Untracked files are never opened: a FIFO does not hang the hook and a symlink
# out of the checkout is not read. A git read failure allows.
fresh; mkfifo "$REP/repo/pipe" 2>/dev/null && { rcheck fifo allow deny -- 'make check'; rm -f "$REP/repo/pipe"; }
fresh; ln -s /etc/hostname "$REP/repo/link" && { rcheck symlink allow deny -- 'make check'; rm -f "$REP/repo/link"; }
# With the index unreadable, `git diff` fails; that must allow every time rather
# than record an empty fingerprint and deny the next run. Skipped where the
# permission change has no effect (for example when running as root).
fresh; echo t > "$REP/repo/tracked.txt"; git -C "$REP/repo" add tracked.txt && git -C "$REP/repo" commit -q -m t
chmod 000 "$REP/repo/.git/index" 2>/dev/null
if ! git -C "$REP/repo" diff HEAD >/dev/null 2>&1; then rcheck git-fails allow allow -- 'make check'; fi
chmod 600 "$REP/repo/.git/index" 2>/dev/null
# Only `git diff` failing (its HEAD blob is gone while the file is modified): the
# failure must still allow, not hash an empty diff.
git init -q "$REP/broken" && echo t > "$REP/broken/tracked.txt" && git -C "$REP/broken" add tracked.txt \
  && git -C "$REP/broken" commit -q -m t
blob=$(git -C "$REP/broken" rev-parse HEAD:tracked.txt)
rm -f "$REP/broken/.git/objects/${blob:0:2}/${blob:2}"; echo changed > "$REP/broken/tracked.txt"
if ! git -C "$REP/broken" diff HEAD >/dev/null 2>&1 && git -C "$REP/broken" ls-files -o >/dev/null 2>&1; then
  fresh; rcheck diff-fails allow allow -- 'make check' sess-1 "$REP/broken"
else fail=$((fail+1)); echo 'FAIL  repeat diff-fails fixture did not isolate a diff failure' >&2; fi

# The state file is private to the user.
fresh; hook_r 'make check' >/dev/null
mode=$(stat -c '%a' "$REP/state/ccl-skills/lane-runs" 2>/dev/null || stat -f '%Lp' "$REP/state/ccl-skills/lane-runs")
if [ "$mode" = 700 ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL  repeat state dir mode $mode" >&2; fi

printf 'guard-broad-local-test: %s passed, %s failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ] || exit 1
echo guard_broad_local_test_ok
