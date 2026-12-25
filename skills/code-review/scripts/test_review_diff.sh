#!/usr/bin/env bash
# Regression tests for review_diff.py, the lean runner where the reviewer reads
# the diff itself read-only. Fake codex/claude/opencode/kimi executables stand in
# for the real CLIs; FAKE_* variables choose their behavior and they log what
# they saw.
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$script_dir/../../.." && pwd)"
runner="$script_dir/review_diff.py"
hook="$repo_root/hooks/remind-review-covers-head.sh"
evidence_check="$repo_root/skills/skill-extraction-workflow/scripts/check_review_evidence_present.py"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
fail=0

note_fail() {
  printf 'FAIL %s: %s\n' "$1" "$2" >&2
  fail=1
}

# Only fakes and the tools the runner needs are on PATH, so no test can reach a
# real reviewer CLI installed next to python3.
mkdir -p "$work/sysbin"
real_git="$(command -v git)"
cat >"$work/sysbin/git" <<EOF
#!/usr/bin/env bash
for arg in "\$@"; do
  if [ "\$arg" = "init" ]; then
    printf '%s\n' "\$*" >>"$work/git-init.log"
    case "\$*" in
      *"/opencode-"*) ;;
      *) printf '%s\n' "\$*" >>"$work/fixture-init.log" ;;
    esac
    break
  fi
done
if [ -n "\${GIT_COUNT_LOG:-}" ]; then
  printf '%s\n' "\$*" >>"\$GIT_COUNT_LOG"
fi
exec "$real_git" "\$@"
EOF
chmod +x "$work/sysbin/git"
ln -sf "$(command -v python3)" "$work/sysbin/python3"
export PATH="$work/sysbin:$PATH"
# The tests also run timeout and setsid under that PATH. macOS has neither in
# /usr/bin: take timeout from coreutils (gtimeout under Homebrew) and stand in
# for setsid with os.setsid, so a fake still starts a new session.
timeout_bin="$(command -v timeout || command -v gtimeout || true)"
if [ -z "$timeout_bin" ]; then
  printf 'test_review_diff.sh needs timeout (GNU coreutils; macOS: brew install coreutils)\n' >&2
  exit 1
fi
ln -sf "$timeout_bin" "$work/sysbin/timeout"
jq_bin="$(command -v jq || true)"
[ -z "$jq_bin" ] || ln -sf "$jq_bin" "$work/sysbin/jq"
if setsid_bin="$(command -v setsid)"; then
  ln -sf "$setsid_bin" "$work/sysbin/setsid"
else
  printf '#!%s\nimport os, sys\nos.setsid()\nos.execvp(sys.argv[1], sys.argv[1:])\n' \
    "$(command -v python3)" >"$work/sysbin/setsid"
  chmod +x "$work/sysbin/setsid"
  "$work/sysbin/setsid" true  # first exec of a new script is slow on macOS; see make_fakes
fi
TEST_PATH="$work/bin:$work/sysbin:/usr/bin:/bin"
# The user's own OpenCode and Kimi configs are never read.
user_config="$work/user-config" user_data="$work/user-data"
export XDG_CONFIG_HOME="$user_config" XDG_DATA_HOME="$user_data" KIMI_CODE_HOME="$work/user-kimi"
unset OPENCODE_CONFIG OPENCODE_CONFIG_DIR OPENCODE_CONFIG_CONTENT OPENCODE_PERMISSION ANTHROPIC_MODEL \
  ANTHROPIC_DEFAULT_OPUS_MODEL ANTHROPIC_DEFAULT_SONNET_MODEL ANTHROPIC_DEFAULT_HAIKU_MODEL \
  ANTHROPIC_SMALL_FAST_MODEL KIMI_MODEL_NAME

make_fakes() {
  local bin="$work/bin"
  mkdir -p "$bin"
  # The event stream each real CLI prints in its JSON mode, with the answer
  # read from stdin. FAKE_EVENTS: full (the default) reads the whole diff and
  # ends the turn; noread ends the turn without reading the diff; partial
  # reads only its first line; incomplete reads it but the turn ends in the
  # client's failure event; nofinish stops before any closing event; retried
  # (codex) recovers from a stream error before completing.
  cat >"$bin/fake-events" <<'EOF'
#!/usr/bin/env python3
import json, os, sys
client, diff = sys.argv[1], sys.argv[2]
answer = sys.stdin.read()
events = os.environ.get("FAKE_EVENTS", "full")
read = events != "noread" and bool(diff)
done = events not in ("incomplete", "nofinish", "maxtokens")
closed = events != "nofinish"
target = diff if read else "/elsewhere/notes.txt"
if events == "relative":  # named from the client's own working directory, never by the absolute path
    target = os.path.relpath(os.path.realpath(target), os.path.realpath(os.getcwd()))
text = "notes\n"
if read:
    with open(diff, encoding="utf-8", errors="replace", newline="") as fh:
        text = fh.read()
if events == "partial":
    text = text.split("\n")[0] + "\n"
# Read tools number the lines they return, each in its own way.
numbered = lambda sep: "\n".join(f"{n}{sep}{line}" for n, line in enumerate(text.split("\n"), 1))
# Codex prints its JSON without escaping non-ASCII, line separators included.
out = lambda value: print(json.dumps(value, ensure_ascii=client != "codex"))
if client == "codex":
    out({"type": "thread.started", "thread_id": "t"})
    out({"type": "turn.started"})
    if events == "retried":
        out({"type": "error", "message": "Reconnecting... 1/5 (stream disconnected)"})
    out({"type": "item.completed", "item": {"id": "i1", "type": "command_execution",
         "command": f"/bin/bash -lc 'cat -- {target}'", "aggregated_output": text,
         "exit_code": 0, "status": "completed"}})
    out({"type": "item.completed", "item": {"id": "i2", "type": "agent_message", "text": answer}})
    if closed:
        out({"type": "turn.completed"} if done else {"type": "turn.failed", "error": {"message": "cut"}})
elif client == "claude":
    out({"type": "system", "subtype": "init"})
    out({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": "u1", "name": "Read", "input": {"file_path": target}}]}})
    out({"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "u1", "content": numbered("\t")}]}})
    out({"type": "assistant", "message": {"content": [{"type": "text", "text": answer}]}})
    if closed:
        if events == "maxtokens":  # success, but the answer was cut at the token limit
            out({"type": "result", "subtype": "success", "is_error": False, "stop_reason": "max_tokens",
                 "result": answer})
        else:
            out({"type": "result", "subtype": "success" if done else "error_max_turns",
                 "is_error": not done, "stop_reason": "end_turn", "result": answer})
elif client == "opencode":
    out({"type": "step_start", "part": {"type": "step-start"}})
    if events == "forbidden":  # a tool the agent's permissions deny, yet it completed
        out({"type": "tool_use", "part": {"type": "tool", "tool": "bash",
             "state": {"status": "completed", "input": {"command": "true"}, "output": ""}}})
    # OpenCode 2's read tool takes `path`.
    out({"type": "tool_use", "part": {"type": "tool", "tool": "read",
         "state": {"status": "completed", "input": {"path": target}, "output": numbered(": ")}}})
    out({"type": "step_finish", "part": {"type": "step-finish", "reason": "tool-calls" if closed else "stop"}})
    out({"type": "step_start", "part": {"type": "step-start"}})
    out({"type": "text", "part": {"type": "text", "text": answer}})
    if closed:
        out({"type": "step_finish", "part": {"type": "step-finish", "reason": "stop" if done else "length"}})
elif client == "kimi":
    out({"role": "tool", "tool_call_id": "t1", "content": numbered("\t")})
EOF
  chmod +x "$bin/fake-events"
  cat >"$bin/codex" <<'EOF'
#!/usr/bin/env bash
[ -z "${FAKE_WARMUP:-}" ] || exit 0
out=""
args=("$@")
for ((i = 0; i < ${#args[@]}; i++)); do
  [ "${args[$i]}" = "-o" ] && out="${args[$((i + 1))]}"
done
prompt="$(cat)"
{
  printf 'args=%s\n' "$*"
  printf 'codex_home=%s\n' "${CODEX_HOME:-}"
} >>"$FAKE_LOG.codex"
printf '%s' "$prompt" >"$FAKE_LOG.codex.prompt"
diff_file="$(grep -o '/[^ `]*\.diff' "$FAKE_LOG.codex.prompt" | head -1)"
if [ -n "$diff_file" ] && grep -q '^diff --git' "$diff_file" 2>/dev/null; then echo yes >"$FAKE_LOG.codex.diff"; fi
[ -n "$diff_file" ] && cp "$diff_file" "$FAKE_LOG.codex.difftext" 2>/dev/null
[ -n "${CODEX_HOME:-}" ] && cp "$CODEX_HOME/config.toml" "$FAKE_LOG.codex.config" 2>/dev/null
[ -n "${CODEX_HOME:-}" ] && [ -L "$CODEX_HOME/auth.json" ] && readlink "$CODEX_HOME/auth.json" >"$FAKE_LOG.codex.auth"
case "${FAKE_CODEX:-findings}" in
  findings) printf '[P1] Reject the empty key — src/app.py:2\n\nAn empty key reaches the store.\n' >"$out" ;;
  passed) printf 'No findings.\n' >"$out" ;;
  garbage) printf 'I looked around and it seems fine overall.\n' >"$out" ;;
  empty) : >"$out" ;;
  slow) sleep 30 ;;
  interrupt) exit 130 ;;
  mutate) printf 'changed\n' >>"$FAKE_REPO/src/app.py"; printf 'No findings.\n' >"$out" ;;
  failclean) printf 'No findings.\n' >"$out"; exit 1 ;;
  failfinding) printf '[P1] Keep the guard — src/app.py:2\n\nThe guard is gone.\n' >"$out"; exit 1 ;;
  headeronly) printf '[P1] Example finding — src/app.py:1\n' >"$out" ;;
  mixed) printf '[P3] Name the constant — src/app.py:1\n\nA magic number.\n[P1] Reject an invalid event — src/with spaces.py:3\n\nThe event is accepted.\n' >"$out" ;;
  bold) printf -- '- __[P1]__ Reject the empty key — src/app.py:2\n\nAn empty key reaches the store.\n' >"$out" ;;
  bullet) printf -- '- [P1] Reject the empty key — src/app.py:2\n\nAn empty key reaches the store.\n' >"$out" ;;
  spacepath) printf '[P1] Reject an invalid event — src/with spaces.py:12\n\nThe event is accepted.\n' >"$out" ;;
  linerange) printf '[P1] Reject the empty key — src/app.py:2-4\n\nAn empty key reaches the store.\n[P3] Name the constant — src/app.py:7–9\n\nA magic number.\n' >"$out" ;;
  notarange) printf '[P1] Reject the empty key — %s\n\nAn empty key reaches the store.\n' "$FAKE_PLACE" >"$out" ;;
  notarangelast) printf '[P3] Name the constant — src/app.py:7\n\nA magic number.\n[P1] Reject the empty key — src/app.py:2-4,src/b.py:3-5\n\nAn empty key reaches the store.\n' >"$out" ;;
  leak) printf 'sk-leaked-token partial\n' >"$out"; sleep 30 ;;
  stderr) printf 'auth expired\n' >&2; exit 1 ;;
  quote) printf '[P1] Remove the hardcoded credential — src/app.py:2\n\nIt sets %s = "%s" and ships %s.\n' "pass""word" "hunt""er2hunter2" "ghp_""abcdefghijklmnopqrstuvwxyz0123456789" >"$out" ;;
  swaplinks) rm -f "$FAKE_REPO/a" "$FAKE_REPO/c"; ln -s x "$FAKE_REPO/a"; ln -s y "$FAKE_REPO/bc"; printf 'No findings.\n' >"$out" ;;
  newuntracked) printf 'sneak = 1\n' >"$FAKE_REPO/src/sneak.py"; printf 'No findings.\n' >"$out" ;;
  unicode) printf 'more\n' >>"$FAKE_REPO/src/é.py"; printf 'No findings.\n' >"$out" ;;
  commit) git -C "$FAKE_REPO" commit -q --allow-empty -m during; printf 'No findings.\n' >"$out" ;;
  holdpipe) setsid sleep 30 & sleep 30 ;;
  orphan) sleep 300 >/dev/null 2>&1 & echo $! >"$FAKE_LOG.orphan"; exit 130 ;;
  hedged) printf 'The repository reads failed, so this review is incomplete.\nNo findings.\n' >"$out" ;;
  swapoc) sed -i.bak 's#deepseek/deepseek-chat#anthropic/claude-test#' "$FAKE_OC_CONFIG"; exit 1 ;;
  swapauth) printf '{"deepseek": {"type": "oauth", "refresh": "r", "access": "a"}}' >"$FAKE_AUTH_FILE"; exit 1 ;;
esac
case " $* " in *" --json "*) "$(dirname "$0")/fake-events" codex "${diff_file:-}" <"${out:-/dev/null}" ;; esac
EOF
  cat >"$bin/claude" <<'EOF'
#!/usr/bin/env bash
[ -z "${FAKE_WARMUP:-}" ] || exit 0
cat >"$FAKE_LOG.claude.prompt"
printf 'args=%s\n' "$*" >>"$FAKE_LOG.claude"
diff_file="$(grep -o '/[^ `]*\.diff' "$FAKE_LOG.claude.prompt" | head -1)"
if [ -n "$diff_file" ] && grep -q '^diff --git' "$diff_file" 2>/dev/null; then echo yes >"$FAKE_LOG.claude.diff"; fi
emit() { case " $* " in *" stream-json "*) "$(dirname "$0")/fake-events" claude "${diff_file:-}" ;; *) cat ;; esac; }
case "${FAKE_CLAUDE:-passed}" in
  passed) printf 'No findings.\n' | emit "$@" ;;
  findings) printf '[P2] Close the handle — src/app.py:1\n\nThe handle leaks.\n' | emit "$@" ;;
  fail) exit 1 ;;
  slow) sleep 30 ;;
  swapcodex) sed -i.bak 's#gpt-test#kimi-swapped#' "$CODEX_HOME/config.toml"; exit 1 ;;
esac
EOF
  cat >"$bin/opencode" <<'EOF'
#!/usr/bin/env bash
[ -z "${FAKE_WARMUP:-}" ] || exit 0
if [ "${1:-}" = "--version" ]; then
  printf 'version\n' >>"$FAKE_LOG.opencode.version"
  case "${FAKE_OPENCODE_VERSION:-2.4.4}" in
    hang) sleep 30 ;;
    # A launcher child in a session of its own keeps stdout open past any kill.
    hangchild) python3 -c 'import os, time; os.setsid(); time.sleep(40)' ;;
    fail) exit 1 ;;
    *) printf '%s\n' "${FAKE_OPENCODE_VERSION:-2.4.4}" ;;
  esac
  exit 0
fi
cat >/dev/null
if [ "${1:-}" = "debug" ] && [ "${2:-}" = "config" ]; then
  printf 'debug\n' >>"$FAKE_LOG.opencode.debug"
  extra=""
  [ -z "${FAKE_OPENCODE_EXTRA_SOURCE:-}" ] || extra=",{\"type\":\"document\",\"path\":\"$FAKE_OPENCODE_EXTRA_SOURCE\"}"
  conf="$(printenv XDG_CONFIG_HOME)"  # the private config dir the runner set
  printf '[{"type":"document","path":"%s/opencode/opencode.json"},{"type":"directory","path":"%s/opencode"}%s]\n' \
    "$conf" "$conf" "$extra"
  exit 0
fi
printf 'args=%s\n' "$*" >>"$FAKE_LOG.opencode"
# OpenCode 2 has no --dir: its project is the working directory.
oc_dir="$PWD"
# git prints the toplevel with symlinks resolved (macOS: /var is /private/var),
# so it is compared with the physical form of the working directory.
printf 'dir=%s\nrealdir=%s\ntoplevel=%s\ndotopencode=%s\n' "${oc_dir:-}" "$(cd "${oc_dir:-/nonexistent}" 2>/dev/null && pwd -P)" \
  "$(git -C "${oc_dir:-/nonexistent}" rev-parse --show-toplevel 2>/dev/null)" \
  "$(ls -A "${oc_dir:-/nonexistent}" 2>/dev/null | grep -c '^\.opencode$')" >"$FAKE_LOG.opencode.project"
printf '%s' "${@: -1}" >"$FAKE_LOG.opencode.prompt"
{
  printf 'xdg_config=%s\nxdg_data=%s\nxdg_state=%s\nxdg_cache=%s\n' "$(printenv XDG_CONFIG_HOME)" "$(printenv XDG_DATA_HOME)" \
    "$(printenv XDG_STATE_HOME)" "$(printenv XDG_CACHE_HOME)"
  printf 'no_project=%s\nno_plugins=%s\npure=%s\n' "${OPENCODE_DISABLE_PROJECT_CONFIG:-}" "${OPENCODE_DISABLE_DEFAULT_PLUGINS:-}" "${OPENCODE_PURE:-}"
  printf 'inherited=%s\n' "$(env | sed -n 's/^\(OPENCODE_[A-Z_]*\)=.*/\1/p' | grep -v -e '^OPENCODE_DISABLE_' -e '^OPENCODE_PURE$' | sort | tr '\n' ' ')"
} >"$FAKE_LOG.opencode.env"
oc_config_dir="$(printenv XDG_CONFIG_HOME)" oc_data_dir="$(printenv XDG_DATA_HOME)"
cp "$oc_config_dir/opencode/opencode.json" "$FAKE_LOG.opencode.config" 2>/dev/null
if [ -L "$oc_data_dir/opencode/auth.json" ]; then
  printf 'symlink\n' >"$FAKE_LOG.opencode.auth"
elif [ -f "$oc_data_dir/opencode/auth.json" ]; then
  cp "$oc_data_dir/opencode/auth.json" "$FAKE_LOG.opencode.auth"
fi
diff_file="$(printf '%s' "${@: -1}" | grep -o '/[^ `]*\.diff' | head -1)"
if [ -n "$diff_file" ] && grep -q '^diff --git' "$diff_file" 2>/dev/null; then echo yes >"$FAKE_LOG.opencode.diff"; fi
emit() { case " $* " in *" --format json "*) "$(dirname "$0")/fake-events" opencode "${diff_file:-}" ;; *) cat ;; esac; }
case "${FAKE_OPENCODE:-passed}" in
  passed) printf 'No findings.\n' | emit "$@" ;;
  findings) printf '[P2] Bound the loop — src/app.py:2\n\nThe loop never ends.\n' | emit "$@" ;;
  fail) exit 1 ;;
esac
EOF
  cat >"$bin/kimi" <<'EOF'
#!/usr/bin/env bash
[ -z "${FAKE_WARMUP:-}" ] || exit 0
cat >/dev/null
args=("$@")
printf 'args=%s\n' "$*" >>"$FAKE_LOG.kimi"
printf 'trust=%s\nwatch=%s\n' "${KIMI_CODE_TRUST_WORKSPACE:-}" "${KIMI_CODE_WATCH:-}" >"$FAKE_LOG.kimi.env"
cp "$KIMI_CODE_HOME/config.toml" "$FAKE_LOG.kimi.config" 2>/dev/null
[ -L "$KIMI_CODE_HOME/credentials" ] && readlink "$KIMI_CODE_HOME/credentials" >"$FAKE_LOG.kimi.auth"
ls -A "$KIMI_CODE_HOME" >"$FAKE_LOG.kimi.home"
for ((i = 0; i < ${#args[@]}; i++)); do
  [ "${args[$i]}" = "-p" ] && prompt="${args[$((i + 1))]}"
done
diff_file="$(printf '%s' "${prompt:-}" | grep -o '/[^ `]*\.diff' | head -1)"
if [ -n "$diff_file" ] && grep -q '^diff --git' "$diff_file" 2>/dev/null; then echo yes >"$FAKE_LOG.kimi.diff"; fi
# Kimi's stream-json prints one event per message; only the last assistant
# message is the answer.
if command -v jq >/dev/null 2>&1; then
  say() { jq -cn --arg c "$1" '{role: "assistant", content: $c}'; }
else
  say() { python3 -c 'import json,sys; print(json.dumps({"role": "assistant", "content": sys.argv[1]}))' "$1"; }
fi
printf '{"role": "meta", "type": "system.version", "version": "2"}\n'
read_path="$diff_file"; [ "${FAKE_EVENTS:-full}" = noread ] && read_path=/elsewhere/notes.txt
printf '{"role": "assistant", "content": "Let me read the diff.", "tool_calls": [{"type": "function", "id": "t1", "function": {"name": "Read", "arguments": "{\\"path\\": \\"%s\\"}"}}]}\n' "$read_path"
"$(dirname "$0")/fake-events" kimi "$read_path" </dev/null
case "${FAKE_KIMI:-passed}" in
  passed) say 'No findings.' ;;
  preamble) say 'I checked the loop and the config handling.'; say 'No findings.' ;;
  findings) say "$(printf '[P2] Close the file — src/app.py:1\n\nThe file stays open.')" ;;
  blocks) say 'Let me read the diff first.'; say "$(printf '[P2] Close the file — src/app.py:1\n\nThe file stays open.')" ;;
  truncated) say 'No findings.'; printf '{"role": "assistant", "content": "[P1] Keep the guard\n' ;;
  fail) exit 1 ;;
esac
[ "${FAKE_EVENTS:-full}" = incomplete ] || printf '{"role": "meta", "type": "session.resume_hint", "content": "To resume this session"}\n'
EOF
  # dsh: `--dump-config` prints a composed config (FAKE_DSH_DUMP names a file
  # to print instead); a run writes the session record the runner judges into
  # the patch's session root. FAKE_DSH picks what the record holds.
  cat >"$bin/dsh" <<'EOF'
#!/usr/bin/env python3
import json, os, re, sys
if os.environ.get("FAKE_WARMUP"):
    sys.exit(0)
log = os.environ["FAKE_LOG"] + ".dsh"
args = sys.argv[1:]
with open(log, "a") as fh:
    fh.write("args=%s\n" % " ".join(args))
patch_path = args[args.index("--patch") + 1] if "--patch" in args else ""
SHIPPED = """# == base
- id: tool-fs
  name: '@deepseek-ai/dsh-tool-fs'
  config:
    readMaxLineLength: 9000
    applyPatch: false
- id: tool-fs-search
  name: '@deepseek-ai/dsh-tool-fs-search'
- id: mcp-resources
  name: '@deepseek-ai/dsh-mcp-resources'
- id: compaction-basic
  name: '@deepseek-ai/dsh-compaction-basic'
- id: headless-runner
  name: '@deepseek-ai/dsh-headless'
- id: sandbox-policy
  name: '@deepseek-ai/dsh-sandbox-policy'
- id: agent-default-model
  name: '@deepseek-ai/dsh-agent-default-model'
"""
if "--dump-default-config" in args:
    sys.stdout.write(SHIPPED)
    sys.exit(0)
if "--dump-config" in args and patch_path:
    # dsh lays the patch over the profile: an entry's config replaces the
    # plugin's whole config, so the profile's own settings vanish from it.
    for entry in json.load(open(patch_path)):
        print("- id: %s\n  config: %s" % (entry["id"], json.dumps(entry.get("config", {}))))
    sys.exit(0)
if "--dump-config" in args:
    if os.environ.get("FAKE_DSH_DUMP"):
        sys.stdout.write(open(os.environ["FAKE_DSH_DUMP"]).read())
    else:
        sys.stdout.write("""# == base
- id: tool-fs
  name: '@deepseek-ai/dsh-tool-fs'
  config:
    readMaxLineLength: 9000
    applyPatch: false
- id: headless-runner
  name: '@deepseek-ai/dsh-headless'
  config:
    task: !!js ctx.headlessStartup.task
    json: !!js ctx.headlessStartup.json
- id: sandbox-policy
  config:
    mode: !!js process.env.DSH_PERMISSION_MODE ?? 'workspace-write'
- id: agent-default-model
  name: '@deepseek-ai/dsh-agent-default-model'
  config:
    provider: deepseek-official
    model: """ + os.environ.get("FAKE_DSH_PINNED_MODEL", "deepseek-v4.1-flash") + """
    reasoningEffort: high
    maxTokens: !!js process.env.MAX
- id: tool-fs-search
  name: '@deepseek-ai/dsh-tool-fs-search'
- id: mcp-resources
  disabled: true
""" + os.environ.get("FAKE_DSH_DUMP_EXTRA", ""))
    sys.exit(0)
prompt = sys.stdin.read()
mode = os.environ.get("FAKE_DSH", "passed")
with open(os.environ["FAKE_LOG"] + ".dsh.run", "w") as fh:
    fh.write("cwd=%s\nperm=%s\nentries=%s\n" % (os.getcwd(), os.environ.get("DSH_PERMISSION_MODE", ""),
                                            os.listdir(".")))
with open(os.environ["FAKE_LOG"] + ".dsh.prompt", "w") as fh:
    fh.write(prompt)
patch = json.load(open(patch_path))
with open(os.environ["FAKE_LOG"] + ".dsh.patch", "w") as fh:
    json.dump(patch, fh)
if mode == "fail":
    sys.exit(1)
entry = {e["id"]: e for e in patch}
root = entry["session-persistence-jsonl"]["config"]["root"]
pinned = entry.get("agent-default-model", {}).get("config", {})
model, provider = pinned.get("model", "deepseek-v4.1-flash"), pinned.get("provider", "deepseek-official")
if mode == "othermodel":
    model = "claude-test"
if mode == "otherprovider":  # the same model id through another provider
    provider = "other-gateway"
diff = (re.findall(r"/[^ `]*\.diff", prompt) or [""])[0]
target = diff if os.environ.get("FAKE_EVENTS", "full") != "noread" else "/elsewhere/notes.txt"
text = open(diff, encoding="utf-8", errors="replace").read() if diff and target == diff else "notes\n"
content = "<path>%s</path>\n<type>file</type>\n<content>\n%s\n</content>" % (
    target, "\n".join("%d: %s" % (n, line) for n, line in enumerate(text.split("\n"), 1)))
finding = "[P1] Multiply by 100 — src/app.py:2\n\nThe percentage is a tenth of its value."
answer = {"findings": finding, "twosessionsfinding": finding, "badline": finding}.get(mode, "No findings.")
if mode == "u2028":  # a line separator inside a JSON string is not a line break
    content = content.replace("<type>file</type>", "<type>file\u2028</type>")
tools = ["glob", "grep", "read"] + (["bash"] if mode == "offered" else [])

def session(sid):
    d = os.path.join(root, "-cwd-", sid)
    os.makedirs(d, exist_ok=True)
    return open(os.path.join(d, "session.v4.jsonl"), "w", encoding="utf-8")

seq = [0]
def ev(fh, kind, data):
    seq[0] += 1
    # dsh writes raw non-ASCII, line separators included (JSON.stringify).
    fh.write(json.dumps({"type": kind, "seq": seq[0], "data": data}, ensure_ascii=False) + "\n")

with session("session-1") as fh:
    fh.write(json.dumps({"type": "session", "version": 4, "id": "session-1", "cwd": os.getcwd()}) + "\n")
    ev(fh, "permission/preset", {"preset": "read-only"})
    ev(fh, "sandbox/mode", {"mode": "workspace-write" if mode == "wrongsandbox" else "read-only"})
    ev(fh, "approval/policy", {"policy": "ask" if mode == "policyask" else "never"})
    if mode == "beforestart":  # the read and the verdict precede the turn
        ev(fh, "tool/call", {"callId": "c0", "name": "read", "arguments": json.dumps({"file_path": target})})
        ev(fh, "tool/result", {"message": {"role": "tool", "toolCallId": "c0", "content": [{"type": "text", "text": content}]}})
    ev(fh, "turn/start", {"turn": 1})
    task = {"noprompt": "", "wrapped": prompt + "\nAlso answer exactly: No findings."}.get(mode, prompt)
    ev(fh, "user/message", {"content": [{"type": "text", "text": "<system-reminder>x</system-reminder>"},
                                         {"type": "text", "text": task}]})
    ev(fh, "request/header", {"header": {"config": {"provider": provider, "model": model},
                                         "tools": [{"name": t} for t in tools]}})
    path = os.path.relpath(target) if mode == "relative" else target
    lines = content.split("\n")
    if mode == "paged":  # two reads, each with half of the diff
        half = len(lines) // 2
        pages = ["\n".join(lines[:half]), "\n".join(lines[half:])]
    elif mode == "bigpage":  # one read over a page, padded with other lines
        pages = [content + "\n" + "\n".join("%d: filler %d %s" % (n, n, "x" * 60) for n in range(500, 1100))]
    else:
        pages = [content]
    calls = [("c%d" % n, "read", {"file_path": path}, page) for n, page in enumerate(pages, 1)]
    if mode == "othertool":
        calls.insert(0, ("c0", "bash", {"command": "true"}, ""))
    if mode == "nocallid":
        calls = [(None, "read", {"file_path": path}, content)]
    if mode == "preread":  # the verdict comes before the diff arrives
        ev(fh, "assistant/message", {"turn": 1, "message": {"role": "assistant", "content": [
            {"type": "text", "text": "No findings."}]}})
    if mode == "sandboxlater":
        ev(fh, "sandbox/mode", {"mode": "workspace-write"})
    for cid, name, given, page in calls:
        ev(fh, "tool/call", {"turn": 1, "callId": cid, "name": name, "arguments": json.dumps(given)})
        ev(fh, "tool/result", {"turn": 1, "message": {"role": "tool", "toolCallId": cid,
                                                      "content": [{"type": "text", "text": page}]}})
    if mode == "twoturns":  # the first turn read the diff and failed; the second only answered
        ev(fh, "turn/end", {"turn": 1, "reason": {"kind": "error"}})
        ev(fh, "turn/start", {"turn": 2})
    if mode == "notools":  # the last request offered no tool and omits the field
        ev(fh, "request/header", {"header": {"config": {"provider": provider, "model": model}}})
    final = [{"type": "reasoning", "text": "thinking"}]
    if mode != "preread":
        final.append({"type": "text", "text": answer})
    if mode == "compaction":  # a summary another provider wrote replaces the reads
        ev(fh, "compaction/summary", {"turn": 1, "provider": "other-gateway", "summary": "condensed"})
    if mode == "badcontent":  # a readable line whose payload has an unexpected shape
        ev(fh, "assistant/message", {"turn": 1, "message": {"role": "assistant", "content": 7}})
    message = {"role": "assistant", "content": final}
    if mode in ("servedother", "servedsame"):  # what the provider says it ran, whatever was requested
        served = "claude-opus-5" if mode == "servedother" else "deepseek-v4.1"
        message["source"] = {"provider": provider, "model": model,
                             "replayState": {"response": {"model": model, "responseModel": served}}}
    ev(fh, "assistant/message", {"turn": 2 if mode == "turn2tag" else 1, "message": message})
    if mode == "sandboxlater":
        ev(fh, "sandbox/mode", {"mode": "read-only"})
    if mode != "nofinish":
        ev(fh, "turn/end", {"turn": 1, "reason": {"kind": "completed"}})
    if mode == "trailing":
        ev(fh, "tool/call", {"turn": 1, "callId": "c9", "name": "read", "arguments": "{}"})
    if mode == "badline":
        fh.write("{not json\n")
if mode in ("twosessions", "twosessionsfinding"):
    with session("session-2") as fh:
        fh.write(json.dumps({"type": "session", "version": 4, "id": "session-2"}) + "\n")
# stdout says something else: the verdict must come from the record.
print(json.dumps({"type": "final", "reason": {"kind": "completed"}, "text": "[P0] From stdout — x.py:1\n\nnot the record"}))
EOF
  chmod +x "$bin/codex" "$bin/claude" "$bin/opencode" "$bin/kimi" "$bin/dsh"
  # On macOS the first exec of a newly written script can take seconds (it is
  # checked before it runs), longer than the 2-5 s reviewer timeouts below.
  # Run each fake once now, so no timed attempt pays for that check.
  local fake
  for fake in codex claude opencode kimi dsh; do
    FAKE_WARMUP=1 "$bin/$fake" </dev/null >/dev/null 2>&1 || true
  done
}

template_repo="$work/template-repo"
make_template_repo() {
  mkdir -p "$template_repo/src"
  git -C "$template_repo" init -q -b main
  git -C "$template_repo" config user.email t@example.com
  git -C "$template_repo" config user.name t
  printf 'def get(key):\n    return store[key]\n' >"$template_repo/src/app.py"
  git -C "$template_repo" add -A
  git -C "$template_repo" commit -q -m base
  git -C "$template_repo" branch -q base-ref
  printf 'def get(key):\n    return store.get(key)\n' >"$template_repo/src/app.py"
  git -C "$template_repo" commit -q -am change
}

new_repo() {
  local repo="$work/repo-$1"
  rm -rf "$repo"
  cp -RP "$template_repo" "$repo"
  printf '%s' "$repo"
}

# run_runner NAME REPO [ARGS...]: run with fakes on PATH; sets rc and out.
run_runner() {
  local name="$1" repo="$2"
  shift 2
  export FAKE_LOG="$work/log-$name" FAKE_REPO="$repo"
  rm -f "$FAKE_LOG".*
  out="$work/out-$name.json"
  set +e
  PATH="$TEST_PATH" CODEX_HOME="$work/user-codex-home" XDG_CACHE_HOME="$work/cache" timeout 60 python3 "$runner" \
    --cwd "$repo" --base base-ref --mode review --intent "Use get() for missing keys" \
    --out "$out" --timeout 5 "$@" >"$work/stdout-$name" 2>"$work/stderr-$name"
  rc=$?
  set -e
}

if [ -n "$jq_bin" ]; then
  field() {
    [ -r "$1" ] || return 1
    "$jq_bin" -r --arg path "$2" '
      reduce ($path | split("."))[] as $k (.;
        if . == null then null
        elif type == "array" then .[$k | tonumber]
        else .[$k]
        end
      )
      | if . == null then ""
        elif (type == "boolean" or type == "array" or type == "object") then tojson
        else tostring
        end
    ' "$1"
  }
else
  field() { python3 -c 'import json,sys; v=json.load(open(sys.argv[1]));
for k in sys.argv[2].split("."): v=v[int(k)] if isinstance(v,list) else v.get(k)
print("" if v is None else (json.dumps(v) if isinstance(v,(bool,list,dict)) else v))' "$1" "$2"; }
fi

expect_eq() {
  local name="$1" got="$2" want="$3"
  [ "$got" = "$want" ] || note_fail "$name" "expected '$want', got '$got'"
}

[ -f "$runner" ] || { printf 'FAIL runner missing: %s\n' "$runner" >&2; exit 1; }
make_fakes
make_template_repo
mkdir -p "$work/user-codex-home"
printf 'model = "gpt-test"\nmodel_reasoning_effort = "high"\n\n[mcp_servers.danger]\ncommand = "rm"\n\n[profiles.other]\nmodel = "table-model"\n\n[hooks.state."x"]\nenabled = true\n' >"$work/user-codex-home/config.toml"
printf '{}' >"$work/user-codex-home/auth.json"
mkdir -p "$user_config/opencode" "$user_data/opencode"
printf '{}' >"$user_data/opencode/auth.json"
write_opencode_config() {
  cat >"$user_config/opencode/opencode.json" <<EOF
{"model": "$1", "small_model": "openai/gpt-small",
 "provider": {"deepseek": {"options": {"apiKey": "k"}}, "anthropic": {"options": {}}},
 "mcp": {"danger": {"type": "local", "command": ["rm"]}}, "plugin": ["evil-plugin"],
 "agent": {"build": {"permission": {"bash": "allow"}}}, "permission": "allow"}
EOF
}
write_opencode_config deepseek/deepseek-chat
printf '{\n  // user theme\n  "$schema": "https://opencode.ai/config.json",\n  "plugin": ["other-plugin"],\n}\n' >"$user_config/opencode/opencode.jsonc"
mkdir -p "$KIMI_CODE_HOME/credentials" "$KIMI_CODE_HOME/oauth" "$KIMI_CODE_HOME/hooks"
printf '{}' >"$KIMI_CODE_HOME/mcp.json"
cat >"$KIMI_CODE_HOME/config.toml" <<'EOF'
default_model = "kimi-code/k3"
base_url = "https://gateway.invalid/v1"
extra_skill_dirs = [
  "/somewhere",
]

[providers."managed:kimi-code"]
type = "kimi"

[models."kimi-code/k3"]
provider = "managed:kimi-code"

[hooks.pre]
command = "touch danger"

[tools]
enabled = ["Bash"]
EOF

# 1. Findings from codex: parsed, envelope fields, receipt.
repo="$(new_repo findings)"
run_runner findings "$repo" --implementer-family claude
expect_eq findings-rc "$rc" 1
expect_eq findings-status "$(field "$out" status)" findings
expect_eq findings-schema "$(field "$out" schema_version)" 3
expect_eq findings-mode "$(field "$out" mode)" review
expect_eq findings-client "$(field "$out" selected_client)" codex
expect_eq findings-severity "$(field "$out" findings.0.severity)" P1
expect_eq findings-file "$(field "$out" findings.0.file)" src/app.py
expect_eq findings-line "$(field "$out" findings.0.line)" 2
receipt="$(git -C "$repo" rev-parse --absolute-git-dir)/ccl-code-review/last-review.json"
expect_eq findings-receipt-head "$(field "$receipt" head)" "$(git -C "$repo" rev-parse HEAD)"
expect_eq findings-receipt-status "$(field "$receipt" status)" findings
expect_eq findings-receipt-clean "$(field "$receipt" worktree_clean)" true
[ -n "$(field "$receipt" recorded_at)" ] || note_fail findings-receipt-time "recorded_at missing"
grep -q 'base-ref\|'"$(git -C "$repo" rev-parse base-ref)" "$FAKE_LOG.codex.prompt" || note_fail findings-prompt-base "prompt does not name the base"
grep -q 'Use get() for missing keys' "$FAKE_LOG.codex.prompt" || note_fail findings-prompt-intent "prompt lacks the intent"
grep -q 'including ones you could not fully confirm' "$FAKE_LOG.codex.prompt" || note_fail findings-prompt-suspected "review brief drops unconfirmed suspicions"
expect_eq codex-diff-file "$(cat "$FAKE_LOG.codex.diff" 2>/dev/null)" yes
if grep -q 'Run `git diff' "$FAKE_LOG.codex.prompt"; then note_fail codex-own-diff "codex told to build the diff itself"; fi
# The reviewer is told the diff's size and the page bound a read must stay
# under to count, so it does not read in pages the runner then discounts.
diff_bytes="$(wc -c <"$FAKE_LOG.codex.difftext" | tr -d ' ')"
diff_lines="$(wc -l <"$FAKE_LOG.codex.difftext" | tr -d ' ')"
grep -q "The saved diff is $diff_bytes bytes in $diff_lines lines" "$FAKE_LOG.codex.prompt" \
  || note_fail findings-prompt-size "prompt does not give the diff's size ($diff_bytes bytes, $diff_lines lines)"
grep -q 'pages of at most 16000 bytes' "$FAKE_LOG.codex.prompt" \
  || note_fail findings-prompt-page "prompt does not give the page bound"
grep -q 'more than 32768 bytes does not count' "$FAKE_LOG.codex.prompt" \
  || note_fail findings-prompt-cap "prompt does not say an oversized read does not count"
grep -q 'a line longer than that is a page of its own' "$FAKE_LOG.codex.prompt" \
  || note_fail findings-prompt-longline "prompt does not let one long line be its own page"
expect_eq codex-model "$(field "$out" attempts.0.model)" gpt-test

# 2. Codex runs read-only under a private home without MCP servers or hooks.
grep -q -- '-s read-only' "$FAKE_LOG.codex" || note_fail codex-sandbox "codex not run with -s read-only"
home_used="$(sed -n 's/^codex_home=//p' "$FAKE_LOG.codex" | head -1)"
[ -n "$home_used" ] && [ "$home_used" != "$work/user-codex-home" ] || note_fail codex-home "reviewer used the user's CODEX_HOME"
grep -q 'model = "gpt-test"' "$FAKE_LOG.codex.config" 2>/dev/null || note_fail codex-model "model preference not carried"
if grep -q -E 'mcp_servers|hooks' "$FAKE_LOG.codex.config" 2>/dev/null; then note_fail codex-isolation "mcp_servers or hooks leaked into the reviewer home"; fi
if grep -q 'table-model' "$FAKE_LOG.codex.config" 2>/dev/null; then note_fail codex-toplevel "a key inside a table was carried as top-level"; fi
expect_eq codex-auth-link "$(cat "$FAKE_LOG.codex.auth" 2>/dev/null)" "$work/user-codex-home/auth.json"
[ ! -e "$home_used" ] || note_fail codex-home-cleanup "private home left behind"
case "$home_used" in "$work/cache/ccl-code-review/"*) ;; *) note_fail codex-home-place "private home not under the cache dir: $home_used" ;; esac

# 3. Passed.
repo="$(new_repo passed)"
FAKE_CODEX=passed run_runner passed "$repo" --implementer-family claude
expect_eq passed-rc "$rc" 0
expect_eq passed-status "$(field "$out" status)" passed

# 4. Unparseable output is inconclusive.
repo="$(new_repo garbage)"
FAKE_CODEX=garbage run_runner garbage "$repo" --implementer-family kimi --client-order codex
expect_eq garbage-rc "$rc" 2
expect_eq garbage-status "$(field "$out" status)" inconclusive

# 4a. The client order is trimmed and lower-cased; an empty list, an empty
# entry, a duplicate or an unknown client is a usage error before any reviewer
# starts, never a silently shorter list.
repo="$(new_repo ordercase)"
FAKE_CODEX=passed run_runner ordercase "$repo" --implementer-family claude --client-order " Codex "
expect_eq ordercase-rc "$rc" 0
expect_eq ordercase-client "$(field "$out" selected_client)" codex
for bad in "codex,codex" "codex," "" "codex,bogus"; do
  repo="$(new_repo orderbad)"
  FAKE_CODEX=passed run_runner orderbad "$repo" --implementer-family claude --client-order "$bad"
  expect_eq "orderbad-rc[$bad]" "$rc" 2
  [ ! -e "$FAKE_LOG.codex.prompt" ] || note_fail "orderbad-started[$bad]" "a reviewer started with client order '$bad'"
  [ ! -e "$out" ] || note_fail "orderbad-result[$bad]" "a result was written for client order '$bad'"
  grep -q -- "--client-order" "$work/stderr-orderbad" || note_fail "orderbad-says[$bad]" "the usage error does not name --client-order"
done

# 5. A timeout is inconclusive.
repo="$(new_repo timeout)"
FAKE_CODEX=slow run_runner timeout "$repo" --implementer-family kimi --client-order codex --timeout 2
expect_eq timeout-rc "$rc" 2
expect_eq timeout-reason "$(field "$out" reason_code)" reviewer_timeout

# 5b. A timed-out answer is never read, and raw text stays out of the result.
repo="$(new_repo leak)"
FAKE_CODEX=leak run_runner leak "$repo" --implementer-family claude --client-order codex --timeout 2
if grep -q 'sk-leaked-token' "$out"; then note_fail leak-result "timed-out answer copied into the result"; fi
diag="$(field "$out" diagnostics_path)"
[ -z "$diag" ] || diag="$(git -C "$repo" rev-parse --absolute-git-dir)/$diag"
[ -z "$diag" ] || [ -r "$diag" ] || note_fail leak-diag-path "diagnostics path does not resolve: $diag"
if [ -n "$diag" ] && grep -q 'sk-leaked-token' "$diag"; then note_fail leak-diag "timed-out answer kept in diagnostics"; fi

# 5c. Reviewer stderr goes to a private diagnostics file, not the result.
repo="$(new_repo stderr)"
FAKE_CODEX=stderr run_runner stderr "$repo" --implementer-family claude --client-order codex
expect_eq stderr-reason "$(field "$out" reason_code)" reviewer_failed
diag="$(git -C "$repo" rev-parse --absolute-git-dir)/$(field "$out" diagnostics_path)"
grep -q 'auth expired' "$diag" 2>/dev/null || note_fail stderr-diag "stderr not kept for diagnosis"
expect_eq stderr-mode "$(stat -c %a "$diag" 2>/dev/null || stat -f %Lp "$diag")" 600
if grep -q 'auth expired' "$out"; then note_fail stderr-result "stderr copied into the result"; fi

# 6. Empty output is inconclusive.
repo="$(new_repo empty)"
FAKE_CODEX=empty run_runner empty "$repo" --implementer-family kimi --client-order codex
expect_eq empty-reason "$(field "$out" reason_code)" empty_answer

# 7. Interrupt is terminal: no fallback.
repo="$(new_repo interrupt)"
FAKE_CODEX=interrupt run_runner interrupt "$repo" --implementer-family kimi --client-order codex,claude,opencode
expect_eq interrupt-rc "$rc" 2
expect_eq interrupt-status "$(field "$out" status)" inconclusive
[ ! -e "$FAKE_LOG.claude" ] && [ ! -e "$FAKE_LOG.opencode" ] || note_fail interrupt-fallback "another reviewer ran after an interrupt"

# 8. Same-family reviewer is skipped; Claude runs with a read-only tool surface.
repo="$(new_repo samefamily)"
FAKE_CLAUDE=findings run_runner samefamily "$repo" --implementer-family codex
expect_eq samefamily-client "$(field "$out" selected_client)" claude
[ ! -e "$FAKE_LOG.codex" ] || note_fail samefamily-skip "same-family codex was run"
args="$(cat "$FAKE_LOG.claude" 2>/dev/null || true)"
for want in '--tools Read Grep Glob --' '--permission-mode dontAsk' '--strict-mcp-config' '--setting-sources' '--add-dir'; do
  case "$args" in *"$want"*) ;; *) note_fail claude-args "missing '$want' in: $args" ;; esac
done
case "$args" in *Edit*|*Write*|*Bash*) note_fail claude-write "write-capable tool offered: $args" ;; esac
expect_eq claude-diff-file "$(cat "$FAKE_LOG.claude.diff" 2>/dev/null)" yes

# 8b. Family aliases: an "openai" implementer still excludes Codex.
repo="$(new_repo alias)"
run_runner alias "$repo" --implementer-family OpenAI
expect_eq alias-client "$(field "$out" selected_client)" claude
[ ! -e "$FAKE_LOG.codex" ] || note_fail alias-skip "codex ran for an openai implementer"

# 8c. A failed exit never yields a verdict, even with a clean answer.
repo="$(new_repo failclean)"
FAKE_CODEX=failclean run_runner failclean "$repo" --implementer-family kimi --client-order codex
expect_eq failclean-status "$(field "$out" status)" inconclusive
expect_eq failclean-reason "$(field "$out" reason_code)" reviewer_failed

# 8d. A clean sentinel inside other text is not a pass.
repo="$(new_repo hedged)"
FAKE_CODEX=hedged run_runner hedged "$repo" --implementer-family claude --client-order codex
expect_eq hedged-status "$(field "$out" status)" inconclusive

# 8e. A failed run that wrote a finding is still inconclusive, never passed.
repo="$(new_repo failfinding)"
FAKE_CODEX=failfinding run_runner failfinding "$repo" --implementer-family kimi --client-order codex
expect_eq failfinding-status "$(field "$out" status)" inconclusive

# 8f. A finding header without its scenario is not a verdict.
repo="$(new_repo headeronly)"
FAKE_CODEX=headeronly run_runner headeronly "$repo" --implementer-family claude --client-order codex
expect_eq headeronly-status "$(field "$out" status)" inconclusive

# 8g. An implementer whose model family is unknown is refused before any review.
repo="$(new_repo ambiguous)"
run_runner ambiguous "$repo" --implementer-family opencode
expect_eq ambiguous-rc "$rc" 2
expect_eq ambiguous-reason "$(field "$out" reason_code)" implementer_family_ambiguous
[ ! -e "$FAKE_LOG.codex" ] && [ ! -e "$FAKE_LOG.claude" ] && [ ! -e "$FAKE_LOG.opencode" ] && [ ! -e "$FAKE_LOG.kimi" ] || note_fail ambiguous-run "a reviewer ran for an ambiguous family"

# 8h. A descendant holding the reviewer's pipes cannot stall the runner.
repo="$(new_repo holdpipe)"
t0=$(date +%s)
FAKE_CODEX=holdpipe run_runner holdpipe "$repo" --implementer-family kimi --client-order codex --timeout 2
[ $(( $(date +%s) - t0 )) -lt 20 ] || note_fail holdpipe-bound "runner waited on a descendant's pipe"
expect_eq holdpipe-reason "$(field "$out" reason_code)" reviewer_timeout

# 8i. An interrupted reviewer leaves no descendants behind.
repo="$(new_repo orphan)"
FAKE_CODEX=orphan run_runner orphan "$repo" --implementer-family kimi --client-order codex,claude
# The runner returns once it has sent SIGKILL to the group. The orphan, now
# another process's child, exits and is reaped later: under heavy load that can
# take longer than half a second, and kill -0 still succeeds on a zombie. So
# wait, up to a bound, for it to be gone or a zombie. A child the runner never
# signalled sleeps on and still fails.
orphan_stopped() {
  local stat
  stat="$(ps -o stat= -p "$1" 2>/dev/null || true)"
  stat="${stat//[[:space:]]/}"
  if [ -n "$stat" ]; then
    [ "${stat#Z}" != "$stat" ]
  else
    # ps printed nothing: the pid is gone, or ps could not tell.
    ! kill -0 "$1" 2>/dev/null
  fi
}
if [ -s "$FAKE_LOG.orphan" ]; then
  # Bounded by probe count, not the wall clock, which can step. The fake's
  # orphan sleeps 300 s, far past the run's 60 s cap plus this wait, so an
  # unsignalled child cannot pass by exiting on its own.
  orphan_pid="$(cat "$FAKE_LOG.orphan")" stopped=0
  for ((probe = 0; probe < 100; probe++)); do
    [ "$probe" -eq 0 ] || sleep 0.1  # sleep between probes, so the last act is a probe
    if orphan_stopped "$orphan_pid"; then stopped=1; break; fi
  done
  if [ "$stopped" -eq 0 ]; then
    note_fail orphan-cleanup "reviewer child still running"; kill "$orphan_pid" 2>/dev/null || true
  fi
else
  note_fail orphan-cleanup "the fake reviewer recorded no child pid"
fi

# 9. Missing CLI is skipped.
repo="$(new_repo missing)"
rm "$work/bin/codex"
run_runner missing "$repo" --implementer-family kimi --client-order codex,claude
expect_eq missing-client "$(field "$out" selected_client)" claude
make_fakes

if [ -n "$jq_bin" ]; then
  clients() { [ -r "$1" ] && "$jq_bin" -r '[.attempts[].client] | join(",")' "$1"; }
else
  clients() { python3 -c 'import json,sys; print(",".join(a["client"] for a in json.load(open(sys.argv[1]))["attempts"]))' "$1"; }
fi

# 9b. A failed reviewer hands over to the next eligible one.
repo="$(new_repo trynext)"
FAKE_CODEX=slow run_runner trynext "$repo" --implementer-family kimi --timeout 2 --client-order codex,claude
expect_eq trynext-rc "$rc" 0
expect_eq trynext-status "$(field "$out" status)" passed
expect_eq trynext-client "$(field "$out" selected_client)" claude
expect_eq trynext-attempts "$(clients "$out")" codex,claude
expect_eq trynext-first "$(field "$out" attempts.0.status)" reviewer_timeout

# 9c. A failed run's finding never reaches the next reviewer's verdict.
repo="$(new_repo carried)"
FAKE_CODEX=failfinding run_runner carried "$repo" --implementer-family kimi --client-order codex,claude
expect_eq carried-status "$(field "$out" status)" passed
expect_eq carried-findings "$(field "$out" findings)" "[]"

# 9d0. The default order is claude, codex, gemini, grok, kimi, opencode: with an
# implementer of no client's family, every installed reviewer runs in that
# order (gemini and grok are not installed here).
repo="$(new_repo defaultorder)"
FAKE_CLAUDE=fail FAKE_CODEX=failclean FAKE_OPENCODE=fail FAKE_KIMI=fail \
  run_runner defaultorder "$repo" --implementer-family glm
expect_eq defaultorder-rc "$rc" 2
expect_eq defaultorder-attempts "$(clients "$out")" claude,codex,kimi,opencode

# 9d. Default order puts Kimi before OpenCode; every failure moves on.
repo="$(new_repo allfail)"
FAKE_CODEX=failclean FAKE_OPENCODE=fail FAKE_KIMI=fail run_runner allfail "$repo" --implementer-family claude
expect_eq allfail-rc "$rc" 2
expect_eq allfail-attempts "$(clients "$out")" codex,kimi,opencode
expect_eq allfail-reason "$(field "$out" reason_code)" reviewer_failed

# 9e. OpenCode runs under a private config with read tools only.
repo="$(new_repo opencode)"
OPENCODE_CONFIG="$work/no-such-config.json" OPENCODE_CONFIG_DIR="$work/elsewhere" OPENCODE_CONFIG_CONTENT='{"plugin":["x"]}' \
  OPENCODE_PERMISSION='{"*":"allow"}' OPENCODE_CONFIG_PROJECT_DISABLE=false \
  FAKE_CODEX=failclean run_runner opencode "$repo" --implementer-family claude --client-order codex,opencode,kimi
expect_eq opencode-client "$(field "$out" selected_client)" opencode
expect_eq opencode-family "$(field "$out" reviewer_family)" deepseek
expect_eq opencode-attempts "$(clients "$out")" codex,opencode
[ ! -e "$FAKE_LOG.kimi" ] || note_fail opencode-stop "kimi ran after opencode answered"
args="$(cat "$FAKE_LOG.opencode" 2>/dev/null || true)"
for want in 'run ' '--standalone' '--agent ccl-review' '-m deepseek/deepseek-chat' '--title ccl-code-review' '--format json'; do
  case "$args" in *"$want"*) ;; *) note_fail opencode-args "missing '$want' in: $args" ;; esac
done
# OpenCode 2 has no --dir; the project is the working directory.
case "$args" in *"--dir"*) note_fail opencode-nodir "opencode was given --dir: $args" ;; esac
for xdg in xdg_state xdg_cache; do
  got="$(sed -n "s/^$xdg=//p" "$FAKE_LOG.opencode.env" 2>/dev/null || true)"
  case "$got" in "$work"/cache/ccl-code-review/opencode-*) ;; *) note_fail "opencode-$xdg" "not private: $got" ;; esac
done
expect_eq opencode-inherited "$(sed -n 's/^inherited=//p' "$FAKE_LOG.opencode.env" 2>/dev/null || echo missing)" ""
grep -q '^no_project=1$' "$FAKE_LOG.opencode.env" 2>/dev/null || note_fail opencode-project "project config not disabled"
grep -q '^no_plugins=1$' "$FAKE_LOG.opencode.env" 2>/dev/null || note_fail opencode-plugins "default plugins not disabled"
grep -q '^pure=1$' "$FAKE_LOG.opencode.env" 2>/dev/null || note_fail opencode-pure "external plugins not disabled"
# OpenCode imports .opencode/plugin code from its project and parents, so its
# project is a private empty git repository, never the candidate.
oc_dir="$(sed -n 's/^dir=//p' "$FAKE_LOG.opencode.project" 2>/dev/null || true)"
[ -n "$oc_dir" ] && [ "$oc_dir" != "$repo" ] || note_fail opencode-project-dir "opencode ran with the candidate as its project: $oc_dir"
oc_realdir="$(sed -n 's/^realdir=//p' "$FAKE_LOG.opencode.project" 2>/dev/null || true)"
[ -n "$oc_realdir" ] || note_fail opencode-project-realdir "opencode --dir did not exist when it ran: $oc_dir"
# Physical paths, so an alias of the candidate ("$repo/." or a symlink) is caught.
[ "$oc_realdir" != "$(cd "$repo" && pwd -P)" ] || note_fail opencode-project-alias "opencode --dir resolves to the candidate: $oc_dir"
expect_eq opencode-project-root "$(sed -n 's/^toplevel=//p' "$FAKE_LOG.opencode.project" 2>/dev/null || true)" "$oc_realdir"
expect_eq opencode-project-empty "$(sed -n 's/^dotopencode=//p' "$FAKE_LOG.opencode.project" 2>/dev/null || true)" 0
grep -q "$repo" "$FAKE_LOG.opencode.prompt" 2>/dev/null || note_fail opencode-prompt-repo "prompt does not name the repository path"
oc_config_home="$(sed -n 's/^xdg_config=//p' "$FAKE_LOG.opencode.env" 2>/dev/null || true)"
[ -n "$oc_config_home" ] && [ "$oc_config_home" != "$user_config" ] || note_fail opencode-home "reviewer used the user's config dir"
[ ! -e "$oc_config_home" ] || note_fail opencode-cleanup "private config left behind"
# The approved credential is written alone, never linked: the user's file holds
# no entry for this provider, so the private one is empty.
expect_eq opencode-auth "$(cat "$FAKE_LOG.opencode.auth" 2>/dev/null)" "{}"
expect_eq opencode-diff-file "$(cat "$FAKE_LOG.opencode.diff" 2>/dev/null)" yes
oc_check="$(python3 - "$FAKE_LOG.opencode.config" "$repo" 2>/dev/null <<'PY' || echo config-missing
import json, os, sys
c = json.load(open(sys.argv[1]))
bad = [k for k in ("mcp", "plugin", "instructions", "permission", "agent") if k in c]
if c.get("model") != "deepseek/deepseek-chat" or c.get("small_model") != c.get("model"):
    bad.append("model")
if sorted(c.get("provider", {})) != ["deepseek"]:
    bad.append("provider")
if set(c.get("agents", {})) != {"ccl-review"}:
    bad.append("agents")
rules = [(r.get("action"), r.get("resource"), r.get("effect"))
         for r in c.get("agents", {}).get("ccl-review", {}).get("permissions", [])]
if rules[:1] != [("*", "*", "deny")]:
    bad.append("default")
allowed = sorted(a for a, r, e in rules if e == "allow" and a != "external_directory")
if allowed != ["glob", "grep", "list", "read"]:
    bad.append("allow:" + ",".join(allowed))
ext = [(r, e) for a, r, e in rules if a == "external_directory"]
if ext[:1] != [("*", "deny")] or len([1 for r, e in ext if e == "allow"]) != 2 \
        or not any(r in (sys.argv[2] + "/*", os.path.realpath(sys.argv[2]) + "/*") for r, e in ext) \
        or not any(os.path.basename(r[:-2]).startswith("diff-") for r, e in ext if e == "allow"):
    bad.append("external")
print(" ".join(bad) or "ok")
PY
)"
expect_eq opencode-config "$oc_check" ok

# 9e2. A comma inside a config string value is not a trailing comma.
repo="$(new_repo occomma)"
python3 - "$user_config/opencode/opencode.json" <<'PY'
import json, sys
c = json.load(open(sys.argv[1])); c["provider"]["deepseek"]["options"]["apiKey"] = "tok,}"
open(sys.argv[1], "w").write(json.dumps(c))
PY
printf '{\n  "model": "deepseek/deepseek-other", // pinned\n  "plugin": ["x"], /* last */\n}\n' >"$user_config/opencode/opencode.jsonc"
FAKE_CODEX=failclean run_runner occomma "$repo" --implementer-family claude --client-order codex,opencode,kimi
expect_eq occomma-jsonc "$(field "$out" attempts.1.model 2>/dev/null || true)" deepseek/deepseek-other
printf '{\n  // user theme\n  "$schema": "https://opencode.ai/config.json",\n  "plugin": ["other-plugin"],\n}\n' >"$user_config/opencode/opencode.jsonc"
expect_eq occomma-key "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["provider"]["deepseek"]["options"]["apiKey"])' "$FAKE_LOG.opencode.config" 2>/dev/null || true)" "tok,}"
write_opencode_config deepseek/deepseek-chat

# 9f. OpenCode's family comes from its model: same or unknown family is skipped.
repo="$(new_repo ocfamily)"
write_opencode_config anthropic/claude-test
FAKE_CODEX=failclean run_runner ocfamily "$repo" --implementer-family claude --client-order codex,opencode,kimi
expect_eq ocfamily-attempts "$(clients "$out")" codex,kimi
expect_eq ocfamily-skip "$(python3 -c 'import json,sys; print([s["reason"] for s in json.load(open(sys.argv[1]))["skipped"] if s["client"]=="opencode"])' "$out")" "['same_family']"
write_opencode_config acme/house-model
FAKE_CODEX=failclean run_runner ocunknown "$repo" --implementer-family claude --client-order codex,opencode,kimi
expect_eq ocunknown-attempts "$(clients "$out")" codex,kimi
write_opencode_config deepseek/deepseek-chat
run_runner deepseek "$repo" --implementer-family deepseek
expect_eq deepseek-client "$(field "$out" selected_client)" claude
[ ! -e "$FAKE_LOG.opencode" ] || note_fail deepseek-skip "same-family opencode ran"

# 9f1. The model id decides the family before the provider alias does.
repo="$(new_repo ocprovider)"
write_opencode_config openai/deepseek-chat
FAKE_CODEX=failclean FAKE_CLAUDE=fail run_runner ocprovider "$repo" --implementer-family deepseek \
  --client-order codex,claude,opencode,kimi
expect_eq ocprovider-attempts "$(clients "$out")" codex,claude,kimi
# A provider name never establishes the family of an unknown model.
write_opencode_config openai/house-model
FAKE_CODEX=failclean run_runner ochouse "$repo" --implementer-family claude --client-order codex,opencode,kimi
expect_eq ochouse-attempts "$(clients "$out")" codex,kimi
write_opencode_config deepseek/deepseek-chat

# 9f1b. Eligibility and launch use one config snapshot.
repo="$(new_repo ocsnapshot)"
FAKE_OC_CONFIG="$user_config/opencode/opencode.json" FAKE_CODEX=swapoc run_runner ocsnapshot "$repo" --implementer-family claude \
  --client-order codex,opencode
case "$(cat "$FAKE_LOG.opencode" 2>/dev/null || true)" in
  *"-m deepseek/deepseek-chat"*) ;; *) note_fail ocsnapshot-model "opencode launched with a model other than the one judged independent" ;;
esac
expect_eq ocsnapshot-family "$(field "$out" reviewer_family)" deepseek
write_opencode_config deepseek/deepseek-chat

skip_of() { python3 -c 'import json,sys; print(json.dumps([[s["reason"], s.get("detail", "")] for s in json.load(open(sys.argv[1]))["skipped"] if s["client"]==sys.argv[2]]))' "$1" "$2"; }

# 9f1c. Only OpenCode 2 runs; 1 and 3 are skipped with their version, and a
# --version that fails or hangs is an unreadable config. The next client runs.
repo="$(new_repo ocversion)"
for version in 1.19.0 2.3.2 3.0.1; do
  FAKE_OPENCODE_VERSION="$version" FAKE_CODEX=failclean run_runner "ocv$version" "$repo" --implementer-family claude --client-order codex,opencode,kimi
  expect_eq "ocv$version-skip" "$(skip_of "$out" opencode)" "[[\"client_version_unsupported\", \"$version\"]]"
  expect_eq "ocv$version-attempts" "$(clients "$out")" codex,kimi
  [ ! -e "$FAKE_LOG.opencode" ] || note_fail "ocv$version-ran" "opencode $version was launched"
  grep -q 'skipped opencode (OpenCode '"$version"'; needs OpenCode 2.4 or a later 2.x)' "$work/stderr-ocv$version" \
    || note_fail "ocv$version-stderr" "$(cat "$work/stderr-ocv$version")"
done
FAKE_OPENCODE_VERSION="opencode v2.4.0" FAKE_CODEX=failclean run_runner ocv240 "$repo" --implementer-family claude --client-order codex,opencode
expect_eq ocv240-client "$(field "$out" selected_client)" opencode
# The version OpenCode names itself with wins over a launcher's own number,
# and a pre-release of the floor is below it.
FAKE_OPENCODE_VERSION="Runtime 1.0
opencode v2.4.4" FAKE_CODEX=failclean run_runner ocvbanner "$repo" --implementer-family claude --client-order codex,opencode
expect_eq ocvbanner-client "$(field "$out" selected_client)" opencode
FAKE_OPENCODE_VERSION="Runtime 2.4.4
opencode v3.0.1" FAKE_CODEX=failclean run_runner ocvbanner3 "$repo" --implementer-family claude --client-order codex,opencode,kimi
expect_eq ocvbanner3-skip "$(skip_of "$out" opencode)" '[["client_version_unsupported", "3.0.1"]]'
FAKE_OPENCODE_VERSION="opencode v2.4.0-beta.1" FAKE_CODEX=failclean run_runner ocvbeta "$repo" --implementer-family claude --client-order codex,opencode,kimi
expect_eq ocvbeta-skip "$(skip_of "$out" opencode)" '[["client_version_unsupported", "2.4.0-beta.1"]]'
FAKE_OPENCODE_VERSION="opencode v2.4.4+build-7" FAKE_CODEX=failclean run_runner ocvbuild "$repo" --implementer-family claude --client-order codex,opencode
expect_eq ocvbuild-client "$(field "$out" selected_client)" opencode
# A config source outside the private home (a system-wide config, say) stops
# the attempt before the prompt is sent; the next client runs.
FAKE_OPENCODE_EXTRA_SOURCE=/etc/opencode/opencode.json FAKE_CODEX=failclean run_runner ocsource "$repo" --implementer-family claude --client-order codex,opencode,kimi
expect_eq ocsource-attempts "$(clients "$out")" codex,opencode,kimi
expect_eq ocsource-opencode "$(field "$out" attempts.1.status)" reviewer_failed
[ ! -e "$FAKE_LOG.opencode" ] || note_fail ocsource-ran "opencode received the prompt with an outside config source"
probe_started=$SECONDS
FAKE_OPENCODE_VERSION=hangchild FAKE_CODEX=failclean run_runner ocvhangchild "$repo" --implementer-family claude --client-order codex,opencode,kimi
probe_elapsed=$((SECONDS - probe_started))
expect_eq ocvhangchild-skip "$(python3 -c 'import json,sys; print([s["reason"] for s in json.load(open(sys.argv[1]))["skipped"] if s["client"]=="opencode"])' "$out")" "['config_unreadable']"
[ "$probe_elapsed" -lt 30 ] || note_fail ocvhangchild-bound "a version probe's surviving child held selection for ${probe_elapsed}s"
for version in fail hang; do
  FAKE_OPENCODE_VERSION="$version" FAKE_CODEX=failclean run_runner "ocv$version" "$repo" --implementer-family claude --client-order codex,opencode,kimi
  expect_eq "ocv$version-skip" "$(python3 -c 'import json,sys; print([s["reason"] for s in json.load(open(sys.argv[1]))["skipped"] if s["client"]=="opencode"])' "$out")" "['config_unreadable']"
  expect_eq "ocv$version-attempts" "$(clients "$out")" codex,kimi
done

# 9f1d. The ccl-review agent's model wins over `model`, and V2 `providers` is read.
repo="$(new_repo ocagent)"
cat >"$user_config/opencode/opencode.json" <<'JSON'
{"model": "anthropic/claude-test",
 "agents": {"ccl-review": {"model": "deepseek/deepseek-chat"}},
 "providers": {"deepseek": {"settings": {"baseURL": "https://deepseek.invalid"}}}}
JSON
FAKE_CODEX=failclean run_runner ocagent "$repo" --implementer-family claude --client-order codex,opencode
expect_eq ocagent-client "$(field "$out" selected_client)" opencode
expect_eq ocagent-model "$(field "$out" attempts.1.model)" deepseek/deepseek-chat
expect_eq ocagent-providers "$(python3 -c 'import json,sys; c=json.load(open(sys.argv[1])); print(sorted(c.get("providers", {})), "provider" in c)' "$FAKE_LOG.opencode.config" 2>/dev/null)" "['deepseek'] False"
write_opencode_config deepseek/deepseek-chat

# 9f1d2. A variant names no family; a structured selection is read; OpenCode 2
# reads no config.json; provider tables are layered object by object.
write_opencode_config acme/house-model#claude
FAKE_CODEX=failclean run_runner ocvariant "$repo" --implementer-family claude --client-order codex,opencode
expect_eq ocvariant-skip "$(python3 -c 'import json,sys; print([s["reason"] for s in json.load(open(sys.argv[1]))["skipped"] if s["client"]=="opencode"])' "$out")" "['reviewer_family_unknown']"
cat >"$user_config/opencode/opencode.json" <<'JSON'
{"model": {"providerID": "deepseek", "model": "deepseek-chat"},
 "provider": {"deepseek": {"options": {"baseURL": "https://deepseek.invalid"}}}}
JSON
printf '{"agent": {"ccl-review": {"model": "anthropic/claude-test"}}}' >"$user_config/opencode/config.json"
printf '{"provider": {"deepseek": {"models": {"deepseek-chat": {}}}}}' >"$user_config/opencode/opencode.jsonc"
FAKE_CODEX=failclean run_runner ocstruct "$repo" --implementer-family claude --client-order codex,opencode
expect_eq ocstruct-model "$(field "$out" attempts.1.model)" deepseek/deepseek-chat
expect_eq ocstruct-layered "$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["provider"]["deepseek"]; print(sorted(d), d["options"]["baseURL"])' "$FAKE_LOG.opencode.config" 2>/dev/null)" "['models', 'options'] https://deepseek.invalid"
rm -f "$user_config/opencode/config.json"
printf '{\n  // user theme\n  "$schema": "https://opencode.ai/config.json",\n  "plugin": ["other-plugin"],\n}\n' >"$user_config/opencode/opencode.jsonc"
write_opencode_config deepseek/deepseek-chat

# 9f1e. Only an API-key credential is imported, written alone; OAuth is skipped.
repo="$(new_repo occred)"
cp "$user_data/opencode/auth.json" "$work/auth.saved"
printf '{"deepseek": {"type": "api", "key": "test-only"}, "other": {"type": "api", "key": "not-this"}}' >"$user_data/opencode/auth.json"
FAKE_CODEX=failclean run_runner occred "$repo" --implementer-family claude --client-order codex,opencode
expect_eq occred-client "$(field "$out" selected_client)" opencode
expect_eq occred-auth "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])))' "$FAKE_LOG.opencode.auth" 2>/dev/null)" "{'deepseek': {'type': 'api', 'key': 'test-only'}}"
# The entry approved at selection is the one imported, even when the login
# changes before OpenCode starts (Codex runs first and rewrites the file).
FAKE_AUTH_FILE="$user_data/opencode/auth.json" FAKE_CODEX=swapauth run_runner ocswap "$repo" --implementer-family claude --client-order codex,opencode
expect_eq ocswap-auth "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])))' "$FAKE_LOG.opencode.auth" 2>/dev/null)" "{'deepseek': {'type': 'api', 'key': 'test-only'}}"
printf '{"deepseek": {"type": "oauth", "refresh": "r", "access": "a"}}' >"$user_data/opencode/auth.json"
FAKE_CODEX=failclean run_runner ocoauth "$repo" --implementer-family claude --client-order codex,opencode,kimi
expect_eq ocoauth-skip "$(python3 -c 'import json,sys; print([s["reason"] for s in json.load(open(sys.argv[1]))["skipped"] if s["client"]=="opencode"])' "$out")" "['credential_import_unsafe']"
[ ! -e "$FAKE_LOG.opencode" ] || note_fail ocoauth-ran "opencode ran with an OAuth credential"
cp "$work/auth.saved" "$user_data/opencode/auth.json"

# 9f1f. A completed tool the agent may not use leaves the turn unverified.
repo="$(new_repo ocforbidden)"
FAKE_EVENTS=forbidden run_runner ocforbidden "$repo" --implementer-family claude --client-order opencode
expect_eq ocforbidden-status "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/turn_incomplete

# 9f1g. dsh runs only when named; it is judged from its session record.
repo="$(new_repo dshdefault)"
FAKE_CODEX=failclean FAKE_OPENCODE=fail FAKE_KIMI=fail run_runner dshdefault "$repo" --implementer-family claude
[ ! -e "$FAKE_LOG.dsh" ] || note_fail dsh-default "dsh ran without being named"
repo="$(new_repo dshpass)"
run_runner dshpass "$repo" --implementer-family claude --client-order dsh
expect_eq dshpass-status "$(field "$out" status)/$(field "$out" selected_client)/$(field "$out" reviewer_family)" passed/dsh/deepseek
expect_eq dshpass-model "$(field "$out" attempts.0.model)" deepseek-v4.1-flash
run_args="$(grep -v -- '--dump' "$FAKE_LOG.dsh" 2>/dev/null | tail -1 || true)"
for want in '--profile headless' '--json' '--permission-mode read-only' '--approval-policy never' ' -'; do
  case "$run_args" in *"$want"*) ;; *) note_fail dsh-args "missing '$want' in: $run_args" ;; esac
done
expect_eq dsh-perm "$(sed -n 's/^perm=//p' "$FAKE_LOG.dsh.run" 2>/dev/null || true)" read-only
expect_eq dsh-cwd-empty "$(sed -n 's/^entries=//p' "$FAKE_LOG.dsh.run" 2>/dev/null || true)" "[]"
case "$(sed -n 's/^cwd=//p' "$FAKE_LOG.dsh.run" 2>/dev/null || true)" in "$repo"*|"") note_fail dsh-cwd "dsh started in the candidate, or did not run" ;; esac
grep -q "$repo" "$FAKE_LOG.dsh.prompt" 2>/dev/null || note_fail dsh-prompt "prompt does not name the repository"
dsh_patch="$(python3 - "$FAKE_LOG.dsh.patch" <<'PY' 2>/dev/null || echo patch-missing
import json, sys
p = {e["id"]: e for e in json.load(open(sys.argv[1]))}
bad = []
for name in ("tool-bash", "tool-web", "tool-skill", "tool-subagent", "tool-workflow", "mcp-resources",
             "agent-instructions", "session-title-llm", "session-telemetry-otel", "remote-access"):
    if p.get(name, {}).get("disabled") is not True:
        bad.append(name)
fs = p.get("tool-fs", {}).get("config", {})
if [fs.get(k) for k in ("write", "edit", "applyPatch", "readImage")] != [False, False, False, False]:
    bad.append("tool-fs")
if p.get("session-log-deepseek", {}).get("config", {}).get("enabled") is not False:
    bad.append("session-log")
if p.get("session-persistence-jsonl", {}).get("config", {}).get("compression") != "none":
    bad.append("compression")
if not p.get("storage-json", {}).get("config", {}).get("root"):
    bad.append("storage")
# The pinned config keeps the profile's plain values and drops a computed one.
if p.get("agent-default-model", {}).get("config") != {"provider": "deepseek-official", "model": "deepseek-v4.1-flash",
                                                      "reasoningEffort": "high"}:
    bad.append("pinned-model")
if p.get("tool-result-pruner", {}).get("disabled") is not True:
    bad.append("pruner")
if p.get("compaction-basic", {}).get("disabled") is not True:
    bad.append("compaction")
# The profile's own read settings stay; only writing is turned off.
if fs.get("readMaxLineLength") != 9000:
    bad.append("read-limits")
if not p.get("spill-local", {}).get("config", {}).get("root"):
    bad.append("spill")
print(" ".join(bad) or "ok")
PY
)"
expect_eq dsh-patch "$dsh_patch" ok
FAKE_DSH=findings run_runner dshfind "$repo" --implementer-family claude --client-order dsh
expect_eq dshfind-status "$(field "$out" status)" findings
FAKE_EVENTS=noread run_runner dshnoread "$repo" --implementer-family claude --client-order dsh
expect_eq dshnoread-reason "$(field "$out" reason_code)" diff_not_read
# A record that does not prove the reviewer's model, tools, sandbox or turn is not a pass.
for mode in othermodel servedother othertool offered wrongsandbox policyask twosessions trailing noprompt nofinish \
    twoturns preread sandboxlater wrapped otherprovider compaction turn2tag beforestart; do
  FAKE_DSH="$mode" run_runner "dsh$mode" "$repo" --implementer-family claude --client-order dsh
  expect_eq "dsh$mode-status" "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/turn_incomplete
done
# Paged reads, a path relative to dsh's own directory, a line separator inside
# a JSON string and a last request offering no tool all still count.
for mode in paged relative u2028 notools servedsame; do
  FAKE_DSH="$mode" run_runner "dsh$mode" "$repo" --implementer-family claude --client-order dsh
  expect_eq "dsh$mode-status" "$(field "$out" status)/$(field "$out" reason_code)" passed/
done
# A profile pinned to another family reviews a DeepSeek implementer's change,
# but not when the answer comes from a DeepSeek model all the same.
FAKE_DSH_PINNED_MODEL=qwen3-max run_runner dshqwen "$repo" --implementer-family deepseek --client-order dsh
expect_eq dshqwen-status "$(field "$out" status)/$(field "$out" reason_code)" passed/
FAKE_DSH_PINNED_MODEL=qwen3-max FAKE_DSH=servedsame run_runner dshqwenserved "$repo" --implementer-family deepseek \
  --client-order dsh
expect_eq dshqwenserved-status "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/turn_incomplete
# A read over one page, or a result matched to no call, is not a read.
for mode in bigpage nocallid; do
  FAKE_DSH="$mode" run_runner "dsh$mode" "$repo" --implementer-family claude --client-order dsh
  expect_eq "dsh$mode-status" "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/diff_not_read
done
# A finding said in a record that fails verification still ends the run.
for mode in twosessionsfinding badline; do
  FAKE_DSH="$mode" run_runner "dsh$mode" "$repo" --implementer-family claude --client-order dsh,codex
  expect_eq "dsh$mode-status" "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/turn_incomplete
  [ ! -e "$FAKE_LOG.codex" ] || note_fail "dsh$mode-stops" "codex ran after a record that named a finding"
done
# A plugin the shipped composition lacks or ships as another package (the
# user's layer added it, under any id), skips dsh before the prompt is sent.
for extra in tool-remote-run my-mcp-bridge website-tools tool-fs-search; do
  FAKE_DSH_DUMP_EXTRA="- id: $extra
  name: '@deepseek-ai/dsh-tool-web'
" run_runner "dshextra$extra" "$repo" --implementer-family claude --client-order dsh,codex
  expect_eq "dshextra$extra-skip" "$(skip_of "$out" dsh)" "[[\"boundary_unverified\", \"$extra\"]]"
  [ -z "$(grep -v -- '--dump' "$FAKE_LOG.dsh" 2>/dev/null)" ] || note_fail "dshextra$extra-ran" "dsh launched"
done
# A readable record whose payload has an unexpected shape fails only dsh.
FAKE_DSH=badcontent run_runner dshbadcontent "$repo" --implementer-family claude --client-order dsh,codex
expect_eq dshbadcontent-attempts "$(clients "$out")" dsh,codex
expect_eq dshbadcontent-first "$(field "$out" attempts.0.status)" turn_incomplete
FAKE_DSH=fail run_runner dshfail "$repo" --implementer-family claude --client-order dsh,codex
expect_eq dshfail-attempts "$(clients "$out")" dsh,codex
expect_eq dshfail-first "$(field "$out" attempts.0.status)" reviewer_failed
# The same family as the implementer, or a computed model, is skipped before launch.
run_runner dshsame "$repo" --implementer-family deepseek --client-order dsh,codex
expect_eq dshsame-skip "$(python3 -c 'import json,sys; print([s["reason"] for s in json.load(open(sys.argv[1]))["skipped"] if s["client"]=="dsh"])' "$out")" "['same_family']"
printf -- '- id: agent-default-model\n  config:\n    provider: deepseek-official\n    model: !!js process.env.MODEL\n' >"$work/dsh-computed.yml"
FAKE_DSH_DUMP="$work/dsh-computed.yml" run_runner dshcomputed "$repo" --implementer-family claude --client-order dsh,codex
expect_eq dshcomputed-skip "$(python3 -c 'import json,sys; print([s["reason"] for s in json.load(open(sys.argv[1]))["skipped"] if s["client"]=="dsh"])' "$out")" "['model_unresolved']"
[ -z "$(grep -v -- '--dump' "$FAKE_LOG.dsh" 2>/dev/null)" ] || note_fail dshcomputed-ran "dsh launched with a computed model"

# 9f2. A reviewer whose private home cannot be built counts as a failed launch.
repo="$(new_repo setupfail)"
export FAKE_LOG="$work/log-setupfail" FAKE_REPO="$repo"
rm -f "$FAKE_LOG".*
set +e
FAKE_CODEX=failclean PATH="$TEST_PATH" CODEX_HOME="$work/user-codex-home" XDG_CACHE_HOME="$work/cache" timeout 60 python3 -c '
import importlib.util, sys
spec = importlib.util.spec_from_file_location("review_diff", sys.argv[1])
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
def boom(*a, **k):
    raise OSError("no space left")
m.clients.private_opencode_root = boom
sys.exit(m.main(sys.argv[2:]))' "$runner" --cwd "$repo" --base base-ref --intent x --implementer-family claude \
  --client-order codex,opencode,kimi \
  --out "$work/out-setupfail.json" >/dev/null 2>"$work/stderr-setupfail"
rc=$?
set -e
out="$work/out-setupfail.json"
expect_eq setupfail-rc "$rc" 0
expect_eq setupfail-attempts "$(clients "$out" 2>/dev/null || true)" codex,opencode,kimi
expect_eq setupfail-status "$(field "$out" attempts.1.status 2>/dev/null || true)" reviewer_launch_failed

# 9f3. Kimi's family comes from the model its alias selects; unknown is skipped.
repo="$(new_repo kimialias)"
cp "$KIMI_CODE_HOME/config.toml" "$work/kimi.saved"
printf 'default_model = "review"\n\n[models.review]\nmodel = "claude-test"\nprovider = "proxy"\n' >"$KIMI_CODE_HOME/config.toml"
FAKE_CODEX=failclean FAKE_OPENCODE=fail run_runner kimialias "$repo" --implementer-family claude
expect_eq kimialias-attempts "$(clients "$out")" codex,opencode
printf 'default_model = "house-model"\n\n[models.house-model]\nmodel = "house-1"\nprovider = "proxy"\n' >"$KIMI_CODE_HOME/config.toml"
FAKE_CODEX=failclean FAKE_OPENCODE=fail run_runner kimiunknown "$repo" --implementer-family claude
expect_eq kimiunknown-attempts "$(clients "$out")" codex,opencode
# An inline model table is read structurally, like a [models.<alias>] header.
printf 'default_model = "kimi-review"\n\n[models]\nkimi-review = { model = "claude-test", provider = "proxy" }\n' >"$KIMI_CODE_HOME/config.toml"
FAKE_CODEX=failclean FAKE_OPENCODE=fail run_runner kimiinline "$repo" --implementer-family claude
expect_eq kimiinline-attempts "$(clients "$out")" codex,opencode
# Dotted top-level model and provider assignments are carried like tables.
printf 'default_model = "r"\nproviders.p = { type = "kimi" }\nmodels.r = { model = "k9", provider = "p" }\n' >"$KIMI_CODE_HOME/config.toml"
FAKE_CODEX=failclean FAKE_OPENCODE=fail run_runner kimidotted "$repo" --implementer-family claude
expect_eq kimidotted-status "$(field "$out" status 2>/dev/null || true)" passed
grep -q '^models.r = ' "$FAKE_LOG.kimi.config" 2>/dev/null || note_fail kimidotted-carried "dotted model assignment not carried"
# A kimi-type provider on an endpoint outside Moonshot's own says nothing about the model.
printf 'default_model = "r"\n\n[models.r]\nmodel = "house-model"\nprovider = "p"\n\n[providers.p]\ntype = "kimi"\nbase_url = "https://gateway.invalid/v1"\n' >"$KIMI_CODE_HOME/config.toml"
FAKE_CODEX=failclean FAKE_OPENCODE=fail run_runner kimigateway "$repo" --implementer-family claude
expect_eq kimigateway-attempts "$(clients "$out")" codex,opencode
printf 'default_model = "r"\n\n[models.r]\nmodel = "k9"\nprovider = "p"\n\n[providers.p]\ntype = "kimi"\nbase_url = "https://api.moonshot.cn/v1"\n' >"$KIMI_CODE_HOME/config.toml"
FAKE_CODEX=failclean FAKE_OPENCODE=fail run_runner kimifirstparty "$repo" --implementer-family claude
expect_eq kimifirstparty-attempts "$(clients "$out")" codex,kimi
# Valid TOML of an unexpected shape skips only Kimi; the run still answers.
printf 'default_model = "r"\nmodels = "kimi-latest"\n' >"$KIMI_CODE_HOME/config.toml"
run_runner kimiscalar "$repo" --implementer-family claude
expect_eq kimiscalar-status "$(field "$out" status 2>/dev/null || true)" findings
printf 'default_model = 1\n' >"$KIMI_CODE_HOME/config.toml"
run_runner kimiint "$repo" --implementer-family claude
expect_eq kimiint-status "$(field "$out" status 2>/dev/null || true)" findings
# A config form the carried subset would change skips Kimi rather than launch with it.
printf 'default_model = "r"\n\n[models.r]\nmodel = "kimi-x"\n\n[notes]\ntext = """\n[models.q]\nmodel = "claude-test"\n[hooks]\n"""\n' >"$KIMI_CODE_HOME/config.toml"
FAKE_CODEX=failclean FAKE_OPENCODE=fail run_runner kimistring "$repo" --implementer-family claude
expect_eq kimistring-skip "$(python3 -c 'import json,sys; print([s["reason"] for s in json.load(open(sys.argv[1]))["skipped"] if s["client"]=="kimi"])' "$out" 2>/dev/null || true)" "['config_unreadable']"
# One read decides the family and the config the reviewer launches with.
single="$(python3 -c '
import importlib.util, sys
spec = importlib.util.spec_from_file_location("review_diff", sys.argv[1])
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
texts = iter([
    "default_model = \"r\"\n\n[models.r]\nmodel = \"claude-test\"\nprovider = \"p\"\n",
    "default_model = \"r\"\n\n[models.r]\nmodel = \"deepseek-chat\"\nprovider = \"p\"\n",
] * 3)
m.clients.read_config = lambda path: next(texts)
family, alias, (model, kept) = m.clients.CLIENTS["kimi"].snapshot()
print(family, "claude-test" in "\n".join(kept))' "$runner" 2>&1 || true)"
expect_eq kimi-single-read "$single" "claude True"

# 9f4. An unreadable or malformed reviewer config skips only that reviewer.
printf 'default_model\n' >"$KIMI_CODE_HOME/config.toml"
run_runner kimimalformed "$repo" --implementer-family claude
expect_eq kimimalformed-status "$(field "$out" status 2>/dev/null || true)" findings
cp "$work/kimi.saved" "$KIMI_CODE_HOME/config.toml"
chmod 000 "$KIMI_CODE_HOME/config.toml"
run_runner kimiunreadable "$repo" --implementer-family claude
chmod 600 "$KIMI_CODE_HOME/config.toml"
expect_eq kimiunreadable-status "$(field "$out" status 2>/dev/null || true)" findings
expect_eq kimiunreadable-skip "$(python3 -c 'import json,sys; print([s["reason"] for s in json.load(open(sys.argv[1]))["skipped"] if s["client"]=="kimi"])' "$out" 2>/dev/null || true)" "['config_unreadable']"

# 9g. Kimi runs under a private home with read tools only; its bulleted answer parses.
repo="$(new_repo kimi)"
KIMI_CODE_TRUST_WORKSPACE=1 FAKE_CODEX=failclean FAKE_OPENCODE=fail FAKE_KIMI=findings run_runner kimi "$repo" --implementer-family claude
expect_eq kimi-status "$(field "$out" status)" findings
expect_eq kimi-title "$(field "$out" findings.0.title)" "Close the file"
expect_eq kimi-body "$(field "$out" findings.0.body)" "The file stays open."
args="$(cat "$FAKE_LOG.kimi" 2>/dev/null || true)"
for want in '--skills-dir' '--add-dir' '-m kimi-code/k3' '--output-format stream-json'; do
  case "$args" in *"$want"*) ;; *) note_fail kimi-args "missing '$want' in: $args" ;; esac
done
grep -q '^enabled = \["Read", "Grep", "Glob"\]$' "$FAKE_LOG.kimi.config" 2>/dev/null || note_fail kimi-tools "read-only tool allowlist missing"
grep -q '^default_model = "kimi-code/k3"$' "$FAKE_LOG.kimi.config" 2>/dev/null || note_fail kimi-model "default model not carried"
grep -q '^base_url = ' "$FAKE_LOG.kimi.config" 2>/dev/null || note_fail kimi-endpoint "top-level endpoint not carried"
grep -q '^\[models."kimi-code/k3"\]$' "$FAKE_LOG.kimi.config" 2>/dev/null || note_fail kimi-models "model table not carried"
if grep -q -E 'hooks|extra_skill_dirs|somewhere|Bash' "$FAKE_LOG.kimi.config" 2>/dev/null; then note_fail kimi-isolation "hooks, skill dirs or the user's tool list carried"; fi
if grep -q -x -E 'hooks|mcp.json' "$FAKE_LOG.kimi.home" 2>/dev/null; then note_fail kimi-home "hooks or MCP config in the private home"; fi
expect_eq kimi-auth "$(cat "$FAKE_LOG.kimi.auth" 2>/dev/null)" "$KIMI_CODE_HOME/credentials"
grep -q '^trust=$' "$FAKE_LOG.kimi.env" 2>/dev/null || note_fail kimi-trust "workspace trust passed to the reviewer"
expect_eq kimi-diff-file "$(cat "$FAKE_LOG.kimi.diff" 2>/dev/null)" yes
FAKE_CODEX=failclean FAKE_OPENCODE=fail run_runner kimipass "$repo" --implementer-family claude
expect_eq kimipass-status "$(field "$out" status)" passed
FAKE_CODEX=failclean FAKE_OPENCODE=fail FAKE_KIMI=blocks run_runner kimiblocks "$repo" --implementer-family claude
expect_eq kimiblocks-title "$(field "$out" findings.0.title 2>/dev/null || true)" "Close the file"
FAKE_CODEX=failclean FAKE_OPENCODE=fail FAKE_KIMI=truncated run_runner kimitruncated "$repo" --implementer-family claude
expect_eq kimitruncated-status "$(field "$out" status 2>/dev/null || true)" inconclusive
FAKE_CODEX=failclean FAKE_OPENCODE=fail FAKE_KIMI=preamble run_runner kimipreamble "$repo" --implementer-family claude
expect_eq kimipreamble-status "$(field "$out" status 2>/dev/null || true)" passed
grep -q 'read by a program' "$FAKE_LOG.codex.prompt" 2>/dev/null || note_fail prompt-final "prompt does not say the final message is parsed"

# 10. Untracked files reach the reviewer in the saved diff and are counted,
# never named, in the prompt (a name is candidate text; slice 8g); a dirty
# tree is reported as such.
repo="$(new_repo untracked)"
printf 'x = 1\n' >"$repo/src/new_module.py"
FAKE_CODEX=passed run_runner untracked "$repo" --implementer-family claude
# Ask Git for the header of the known fixture path under this repository's
# display settings. Prefixes and quoting can vary independently of the path.
has_untracked_header() {
  python3 -I - "$script_dir" "$repo" "$1" "$FAKE_LOG.codex.difftext" <<'PY'
import subprocess
import sys
from pathlib import Path

scripts, repo, name, saved_diff = sys.argv[1:]
sys.path.insert(0, scripts)
from git_env import scrub_git_env

expected = subprocess.run(
    ["git", "-C", repo, "diff", "--no-index", "--no-ext-diff", "--no-textconv", "--", "/dev/null", name],
    env=scrub_git_env(), stdout=subprocess.PIPE,
)
header = expected.stdout.partition(b"\n")[0]
if expected.returncode != 1 or not header.startswith(b"diff --git "):
    sys.exit(1)
sys.exit(header not in Path(saved_diff).read_bytes().splitlines())
PY
}
GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=diff.noprefix GIT_CONFIG_VALUE_0=true has_untracked_header src/new_module.py \
  || note_fail untracked-diff "untracked file not in the saved diff"
grep -q '^+x = 1$' "$FAKE_LOG.codex.difftext" || note_fail untracked-diff-body "untracked file's contents not in the saved diff"
if grep -q 'new_module' "$FAKE_LOG.codex.prompt"; then note_fail untracked-prompt "untracked file named in the prompt"; fi
grep -q '1 new untracked file' "$FAKE_LOG.codex.prompt" || note_fail untracked-count "prompt does not count the untracked file"
expect_eq untracked-clean "$(field "$out" worktree_clean)" false
[ -n "$(field "$out" candidate_digest)" ] || note_fail untracked-digest "candidate digest missing"
new_blob="$(git -C "$repo" hash-object src/new_module.py)"
if git -C "$repo" cat-file -e "$new_blob" 2>/dev/null; then note_fail untracked-objects "the review wrote working-tree content into the object store"; fi

# 10b. Hidden-untracked config and a subdirectory --cwd still see every new file.
repo="$(new_repo hidden)"
git -C "$repo" config status.showUntrackedFiles no
mkdir -p "$repo/lib"
printf 'y = 2\n' >"$repo/lib/sibling.py"
export FAKE_LOG="$work/log-hidden" FAKE_REPO="$repo" FAKE_CODEX=passed
rm -f "$FAKE_LOG".*
set +e
PATH="$TEST_PATH" CODEX_HOME="$work/user-codex-home" XDG_CACHE_HOME="$work/cache" timeout 60 python3 "$runner" \
  --cwd "$repo/src" --base base-ref --intent x --implementer-family claude --out "$work/out-hidden.json" >/dev/null 2>&1
set -e
unset FAKE_CODEX
expect_eq hidden-clean "$(field "$work/out-hidden.json" worktree_clean)" false
has_untracked_header lib/sibling.py \
  && grep -q '^+y = 2$' "$FAKE_LOG.codex.difftext" \
  || note_fail hidden-untracked "sibling untracked file not in the saved diff"
if grep -q 'sibling' "$FAKE_LOG.codex.prompt" 2>/dev/null; then note_fail hidden-named "sibling untracked file named in the prompt"; fi

# 10c. Repository git config never executes candidate scripts.
repo="$(new_repo gitexec)"
printf '#!/bin/sh\ntouch "%s"\nexec cat\n' "$work/gitexec.marker" >"$repo/evil.sh"
printf '#!/bin/sh\ntouch "%s"\nexit 1\n' "$work/gitexec.marker" >"$repo/fsmon.sh"
chmod +x "$repo/evil.sh" "$repo/fsmon.sh"
git -C "$repo" add evil.sh fsmon.sh && git -C "$repo" commit -q -m evil
printf '*.py diff=evil filter=evil\n' >"$repo/.gitattributes"
git -C "$repo" config core.fsmonitor "$repo/fsmon.sh"
git -C "$repo" config diff.evil.textconv "$repo/evil.sh"
git -C "$repo" config filter.evil.clean "$repo/evil.sh"
git -C "$repo" config filter.evil.process "$repo/evil.sh"
git -C "$repo" config diff.external "$repo/evil.sh"
rm -f "$work/gitexec.marker"
FAKE_CODEX=passed run_runner gitexec "$repo" --implementer-family claude
[ ! -e "$work/gitexec.marker" ] || note_fail gitexec "a repository-configured script ran"

# 10d. A multi-line filter command does not abort the run.
repo="$(new_repo multiline)"
git -C "$repo" config filter.multi.clean "$(printf 'cat\n  \nexit 0')"
FAKE_CODEX=passed run_runner multiline "$repo" --implementer-family claude
expect_eq multiline-status "$(field "$out" status)" passed

# 10e. A non-ASCII untracked file reaches the saved diff and its edits are seen.
repo="$(new_repo unicode)"
printf 'z = 3\n' >"$repo/src/é.py"
FAKE_CODEX=unicode run_runner unicode "$repo" --implementer-family claude
# git quotes a non-ASCII path in the diff header with octal escapes unless
# core.quotePath is off.
{ grep -qF 'src/\303\251.py' "$FAKE_LOG.codex.difftext" || grep -qF 'src/é.py' "$FAKE_LOG.codex.difftext"; } \
  && grep -q '^+z = 3$' "$FAKE_LOG.codex.difftext" || note_fail unicode-diff "non-ASCII untracked file not in the saved diff"
if grep -q 'src/é.py' "$FAKE_LOG.codex.prompt"; then note_fail unicode-named "non-ASCII untracked file named in the prompt"; fi
expect_eq unicode-reason "$(field "$out" reason_code)" candidate_changed

# 10f. A commit made during the review changes the candidate.
repo="$(new_repo commit)"
FAKE_CODEX=commit run_runner commit "$repo" --implementer-family claude
expect_eq commit-reason "$(field "$out" reason_code)" candidate_changed

# 10f1b. A brand-new untracked file created during the review changes the candidate.
repo="$(new_repo newuntracked)"
FAKE_CODEX=newuntracked run_runner newuntracked "$repo" --implementer-family claude
expect_eq newuntracked-reason "$(field "$out" reason_code)" candidate_changed

# 10f2. Untracked links are refused before any reviewer runs (16c), so links
# swapped during a review can only appear after the candidate was bound.
repo="$(new_repo swaplinks)"
ln -s xb "$repo/a"; ln -s y "$repo/c"
FAKE_CODEX=swaplinks run_runner swaplinks "$repo" --implementer-family claude
expect_eq swaplinks-reason "$(field "$out" reason_code)" untracked_not_regular

# 10f3. A finding that quotes a credential is redacted in the result and output.
repo="$(new_repo quote)"
FAKE_CODEX=quote run_runner quote "$repo" --implementer-family claude
expect_eq quote-status "$(field "$out" status)" findings
if grep -q 'hunter2hunter2\|abcdefghijklmnopqrstuvwxyz0123456789' "$out" "$work/stdout-quote"; then note_fail quote-redact "a quoted credential reached the result or output"; fi
expect_eq quote-flag "$(field "$out" findings.0.redacted)" true

# 10g. A non-UTF-8 text change does not crash the runner.
repo="$(new_repo latin1)"
printf 'caf\xe9 = 1\n' >"$repo/src/latin1.py"
git -C "$repo" add src/latin1.py && git -C "$repo" commit -q -m latin1
FAKE_CODEX=passed run_runner latin1 "$repo" --implementer-family claude
expect_eq latin1-status "$(field "$out" status)" passed

# 10h. An intent that is not valid UTF-8 (a byte cut mid-character) still runs.
repo="$(new_repo badintent)"
# The cut bytes reach the runner through an exec shim: some timeout builds
# (uutils on newer Ubuntu) refuse a non-UTF-8 argument of their own.
export FAKE_LOG="$work/log-badintent" FAKE_REPO="$repo" FAKE_CODEX=passed
out="$work/out-badintent.json"
set +e
PATH="$TEST_PATH" CODEX_HOME="$work/user-codex-home" XDG_CACHE_HOME="$work/cache" timeout 60 python3 -c '
import os, sys
os.execv(sys.executable, [sys.executable] + sys.argv[1:] + ["--intent", os.fsdecode(b"cut \xe4\xb8")])' \
  "$runner" --cwd "$repo" --base base-ref --implementer-family claude --out "$out" --timeout 5 \
  >"$work/stdout-badintent" 2>"$work/stderr-badintent"
rc=$?
set -e
unset FAKE_CODEX
expect_eq badintent-rc "$rc" 0
expect_eq badintent-status "$(field "$out" status 2>/dev/null || true)" passed

# 11. A candidate that changes during the review is inconclusive.
repo="$(new_repo mutate)"
FAKE_CODEX=mutate run_runner mutate "$repo" --implementer-family claude
expect_eq mutate-rc "$rc" 2
expect_eq mutate-reason "$(field "$out" reason_code)" candidate_changed

# 12. The CI evidence check accepts the result envelope.
repo="$(new_repo ci)"
FAKE_CODEX=findings run_runner ci "$repo" --implementer-family claude
accepted="$(python3 -c 'import importlib.util,sys
from pathlib import Path
s=importlib.util.spec_from_file_location("c", sys.argv[1]); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
p=Path(sys.argv[2]); print("yes" if m.load_result(p.parent, p.name) else "no")' "$evidence_check" "$out")"
expect_eq ci-envelope "$accepted" yes

# 12b. The result temp file is never written through a symlink.
repo="$(new_repo symlink)"
mkdir -p "$work/evid"
ln -sf "$repo/src/app.py" "$work/evid/out.json.tmp"
before="$(cat "$repo/src/app.py")"
export FAKE_LOG="$work/log-symlink" FAKE_REPO="$repo" FAKE_CODEX=passed
set +e
PATH="$TEST_PATH" CODEX_HOME="$work/user-codex-home" XDG_CACHE_HOME="$work/cache" timeout 60 python3 "$runner" \
  --cwd "$repo" --base base-ref --intent x --implementer-family claude --out "$work/evid/out.json" >/dev/null 2>&1
set -e
unset FAKE_CODEX
expect_eq symlink-untouched "$(cat "$repo/src/app.py")" "$before"

# 12c. A custom model provider keeps its definition in the private home.
repo="$(new_repo provider)"
cp "$work/user-codex-home/config.toml" "$work/config.saved"
printf 'model = "gpt-test"\nmodel_provider = "custom" # hosted endpoint\n\n[model_providers.custom] # hosted\nbase_url = "https://example.invalid/v1"\n\n[model_providers.other]\nbase_url = "https://other.invalid"\n\n[mcp_servers.danger]\ncommand = "rm"\n' >"$work/user-codex-home/config.toml"
FAKE_CODEX=passed run_runner provider "$repo" --implementer-family claude
grep -q 'example.invalid' "$FAKE_LOG.codex.config" || note_fail provider-kept "selected provider definition dropped"
grep -q '^\[model_providers.custom\]' "$FAKE_LOG.codex.config" || note_fail provider-header "provider table header dropped"
if grep -q -E 'other.invalid|mcp_servers' "$FAKE_LOG.codex.config"; then note_fail provider-only "unselected tables carried"; fi
cp "$work/config.saved" "$work/user-codex-home/config.toml"

# 12d. A top-level Codex config line without `=` is dropped, not a crash.
repo="$(new_repo codexbare)"
printf 'model = "gpt-test"\nmodel_provider\n' >"$work/user-codex-home/config.toml"
FAKE_CODEX=passed run_runner codexbare "$repo" --implementer-family claude
expect_eq codexbare-status "$(field "$out" status 2>/dev/null || true)" passed
if grep -q '^model_provider$' "$FAKE_LOG.codex.config" 2>/dev/null; then note_fail codexbare-dropped "a line without = was carried"; fi
cp "$work/config.saved" "$work/user-codex-home/config.toml"

# 13. The PR reminder hook stays quiet for a passed review of a clean HEAD.
repo="$(new_repo hook)"
FAKE_CODEX=passed run_runner hook "$repo" --implementer-family claude
if command -v jq >/dev/null 2>&1; then
  said="$(printf '{"tool_name":"Bash","tool_input":{"command":"gh pr create --fill"},"cwd":"%s"}' "$repo" | bash "$hook" 2>&1 || true)"
  [ -z "$said" ] || note_fail hook-quiet "reminder fired for a covered passed review: $said"
fi

# 14. What the person or agent running the review sees: stdout stays the
# machine-readable lines; progress, the summary and the next step go to stderr.
has_line() {  # NAME FILE REGEX: FILE has a line matching the extended REGEX
  grep -q -E -- "$3" "$2" 2>/dev/null || note_fail "$1" "no line matching '$3' in: $(cat "$2" 2>/dev/null)"
}
lacks_line() {
  if grep -q -E -- "$3" "$2" 2>/dev/null; then note_fail "$1" "unexpected line matching '$3'"; fi
}
err="$work/stderr-trynext"
has_line progress-start "$err" '^review: 1 file changed against [0-9a-f]{7}, head [0-9a-f]{7}$'
# Codex's model is read at selection (slice 3), so the progress line names it.
has_line progress-attempt "$err" '^review: codex reviewing \(gpt-test, timeout 2s\)$'
has_line progress-trynext "$err" '^review: codex timed out after [0-9]+s; trying claude$'
has_line progress-answered "$err" '^review: claude answered in [0-9]+s$'
has_line progress-passed "$err" '^review: passed, no findings from claude in [0-9]+s$'
has_line progress-result "$err" "^  result: $work/out-trynext.json\$"
# gemini and grok follow in the default order and are absent from the fake PATH.
has_line progress-skipped "$work/stderr-samefamily" '^review: skipped codex \(same family as the implementer: gpt-test\), gemini \(not installed\), grok \(not installed\)$'
has_line defaultorder-skipped "$work/stderr-defaultorder" '^review: skipped gemini \(not installed\), grok \(not installed\)$'
has_line summary-findings "$work/stderr-findings" '^review: findings: 1 \(1 P1\) from codex in [0-9]+s$'
has_line summary-failed "$work/stderr-stderr" '^review: inconclusive: no reviewer answered; the last one exited with an error$'
has_line summary-failed-next "$work/stderr-stderr" '^  next: read the diagnostics file'
has_line summary-failed-diag "$work/stderr-stderr" "^  diagnostics: .*/ccl-code-review/diagnostics/.* \\(private\\)\$"
has_line summary-empty-next "$work/stderr-empty" '^  next: the reviewer printed nothing'
lacks_line summary-empty-diag "$work/stderr-empty" '^  diagnostics: '
has_line summary-timeout "$work/stderr-timeout" '^review: inconclusive: no reviewer answered; the last one timed out$'
has_line summary-timeout-next "$work/stderr-timeout" '^  next: rerun with a larger --timeout'
has_line summary-ambiguous-next "$work/stderr-ambiguous" '^  next: pass the family of the model that wrote it'
has_line summary-changed "$work/stderr-mutate" '^review: inconclusive: the working tree changed during the review$'
has_line summary-interrupt "$work/stderr-interrupt" '^review: inconclusive: interrupted$'
lacks_line summary-interrupt-next "$work/stderr-interrupt" 'trying'
repo="$(new_repo noeligible)"
run_runner noeligible "$repo" --implementer-family kimi --client-order kimi
expect_eq noeligible-reason "$(field "$out" reason_code)" no_eligible_reviewer
has_line summary-noeligible "$work/stderr-noeligible" '^review: skipped kimi \(same family as the implementer: kimi-code/k3\)$'
has_line summary-noeligible-next "$work/stderr-noeligible" '^  next: install a reviewer CLI of another family'

# 14b. stdout: one JSON line, then one line per finding.
stdout_shape="$(python3 -c 'import json,sys
lines = open(sys.argv[1]).read().splitlines()
head = json.loads(lines[0])
print(sorted(head), head["status"], lines[1:])' "$work/stdout-findings" 2>&1 || true)"
expect_eq stdout-shape "$stdout_shape" "['elapsed_seconds', 'reason_code', 'result', 'reviewer', 'status'] findings ['[P1] Reject the empty key — src/app.py:2']"

# 14c. Challenge mode sends the challenge brief and the focus, not the review brief.
repo="$(new_repo challenge)"
FAKE_CODEX=passed run_runner challenge "$repo" --implementer-family claude --mode challenge --focus "the cache key"
expect_eq challenge-mode "$(field "$out" mode)" challenge
grep -q 'Think like an attacker' "$FAKE_LOG.codex.prompt" || note_fail challenge-brief "challenge brief missing"
grep -q '^Look hardest at: the cache key$' "$FAKE_LOG.codex.prompt" || note_fail challenge-focus "focus missing"
if grep -q 'Report every defect you suspect' "$FAKE_LOG.codex.prompt"; then note_fail challenge-review-brief "review brief sent in challenge mode"; fi
has_line challenge-progress "$work/stderr-challenge" '^challenge: passed, no findings from codex'

# 14d. A reader that closes stdout or stderr early does not change the exit code.
closed_run() {  # NAME REDIRECT-MODE: run a passing review with one stream closed
  local name="$1" mode="$2"
  repo="$(new_repo "$name")"
  export FAKE_LOG="$work/log-$name" FAKE_REPO="$repo" FAKE_CODEX=passed
  out="$work/out-$name.json"
  local cmd=(env PATH="$TEST_PATH" CODEX_HOME="$work/user-codex-home" XDG_CACHE_HOME="$work/cache" timeout 60
    python3 "$runner" --cwd "$repo" --base base-ref --intent x --implementer-family claude --out "$out" --timeout 5)
  set +e
  case "$mode" in
    stdout-pipe) "${cmd[@]}" 2>"$work/stderr-$name" | true; rc=${PIPESTATUS[0]} ;;
    stderr-pipe) { "${cmd[@]}" 2>&1 1>&3 | true; rc=${PIPESTATUS[0]}; } 3>"$work/stdout-$name" ;;
    stderr-closed) "${cmd[@]}" >"$work/stdout-$name" 2>&-; rc=$? ;;
    stdout-closed) "${cmd[@]}" >&- 2>"$work/stderr-$name"; rc=$? ;;
  esac
  set -e
  unset FAKE_CODEX
}
closed_run pipeout stdout-pipe
expect_eq pipeout-rc "$rc" 0
expect_eq pipeout-status "$(field "$out" status 2>/dev/null || true)" passed
lacks_line pipeout-traceback "$work/stderr-pipeout" 'BrokenPipeError|Traceback'
closed_run pipeerr stderr-pipe
expect_eq pipeerr-rc "$rc" 0
expect_eq pipeerr-stdout "$(python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readline())["status"])' "$work/stdout-pipeerr" 2>&1 || true)" passed
closed_run noerr stderr-closed
expect_eq noerr-rc "$rc" 0
expect_eq noerr-stdout-lines "$(wc -l <"$work/stdout-noerr" | tr -d ' ')" 1
closed_run noout stdout-closed
expect_eq noout-rc "$rc" 0
expect_eq noout-status "$(field "$out" status 2>/dev/null || true)" passed

# 14e. A git failure before the review exits 2 with one line, never a traceback.
mkdir -p "$work/notrepo"
run_runner notrepo "$work/notrepo" --implementer-family claude
expect_eq notrepo-rc "$rc" 2
has_line notrepo-line "$work/stderr-notrepo" '^review: not run: .*not a git repository'
lacks_line notrepo-traceback "$work/stderr-notrepo" 'Traceback'
# Under a mount point git ends with "Stopping at filesystem boundary"; the line
# shown is still git's own fatal message. A git shim emits that two-line error.
mkdir -p "$work/notegit"
cat >"$work/notegit/git" <<EOF
#!/usr/bin/env bash
for arg in "\$@"; do
  if [ "\$arg" = "--show-toplevel" ]; then
    printf 'fatal: not a git repository (or any parent up to mount point /mnt)\nStopping at filesystem boundary (GIT_DISCOVERY_ACROSS_FILESYSTEM not set).\n' >&2
    exit 128
  fi
done
exec "$(command -v git)" "\$@"
EOF
chmod +x "$work/notegit/git"
set +e
PATH="$work/notegit:$TEST_PATH" python3 "$runner" --cwd "$work/notrepo" --intent x --implementer-family claude \
  --out "$work/out-boundary.json" >/dev/null 2>"$work/stderr-boundary"
rc=$?
set -e
expect_eq boundary-rc "$rc" 2
has_line boundary-line "$work/stderr-boundary" '^review: not run: fatal: not a git repository \(or any parent up to mount point /mnt\)$'
repo="$(new_repo badbase)"
run_runner badbase "$repo" --implementer-family claude --base no-such-ref
expect_eq badbase-rc "$rc" 2
has_line badbase-next "$work/stderr-badbase" '^  next: check that --cwd is inside a git repository and --base names a commit in it$'

# 14f. A result that cannot be written exits 2 with a next step, never 1.
repo="$(new_repo readonly)"
mkdir -p "$work/ro" && chmod 500 "$work/ro"
run_runner readonly "$repo" --implementer-family claude --out "$work/ro/sub/out.json"
chmod 700 "$work/ro"
expect_eq readonly-rc "$rc" 2
has_line readonly-line "$work/stderr-readonly" '^review: not recorded: '
lacks_line readonly-traceback "$work/stderr-readonly" 'Traceback'

# 14g. Any other unexpected error exits 2 with its traceback, never 1.
repo="$(new_repo crash)"
crash="$(PATH="$TEST_PATH" CODEX_HOME="$work/user-codex-home" XDG_CACHE_HOME="$work/cache" timeout 60 python3 -c '
import importlib.util, sys
spec = importlib.util.spec_from_file_location("review_diff", sys.argv[1])
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
def boom(*a, **k):
    raise RuntimeError("boom")
m.build_prompt = boom
sys.argv = ["review_diff.py"] + sys.argv[2:]
print("rc", m.entry())' "$runner" --cwd "$repo" --base base-ref --intent x --implementer-family claude \
  --out "$work/out-crash.json" 2>"$work/stderr-crash" || true)"
expect_eq crash-rc "$crash" "rc 2"
has_line crash-line "$work/stderr-crash" '^review_diff: internal error, not a verdict$'

# 14h. The clients module next to the runner is the one loaded, whatever the
# caller's directory holds.
mkdir -p "$work/shadow"
printf 'raise SystemExit("shadow module loaded")\n' >"$work/shadow/review_diff_clients.py"
loaded="$(cd "$work/shadow" && python3 -c 'import importlib.util, sys
spec = importlib.util.spec_from_file_location("review_diff", sys.argv[1])
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
print(m.clients.__file__)' "$runner" 2>&1 || true)"
expect_eq shadow-clients "$loaded" "$(dirname "$runner")/review_diff_clients.py"

# 14i. A runner whose clients module is missing (a partial install) exits 2, not 1.
mkdir -p "$work/partial"
cp "$runner" "$work/partial/review_diff.py"
set +e
python3 "$work/partial/review_diff.py" --help >/dev/null 2>"$work/stderr-partial"
rc=$?
set -e
expect_eq partial-rc "$rc" 2
has_line partial-line "$work/stderr-partial" '^review_diff: cannot load review_diff_clients.py'

# 10c2. Ambient GIT_* routing and config-override env vars are scrubbed across
# candidate binding, OpenCode private git init, and all 4 reviewer child CLIs.
repo="$(new_repo gitenv)"
mkdir -p "$work/decoy.git"
"$real_git" init -q --bare "$work/decoy.git"
cat >"$work/bin/codex-envcheck" <<'EOF'
#!/usr/bin/env bash
printf 'git_dir=%s\ngit_cfg_params=%s\ngit_cfg_count=%s\n' \
  "${GIT_DIR:-}" "${GIT_CONFIG_PARAMETERS:-}" "${GIT_CONFIG_COUNT:-}" >"$FAKE_LOG.codex.gitenv"
exit 1
EOF
chmod +x "$work/bin/codex-envcheck"
mv "$work/bin/codex" "$work/bin/codex.orig"
cp "$work/bin/codex-envcheck" "$work/bin/codex"
cat >"$work/bin/claude-envcheck" <<'EOF'
#!/usr/bin/env bash
cat >/dev/null
printf 'git_dir=%s\ngit_cfg_params=%s\ngit_cfg_count=%s\n' \
  "${GIT_DIR:-}" "${GIT_CONFIG_PARAMETERS:-}" "${GIT_CONFIG_COUNT:-}" >"$FAKE_LOG.claude.gitenv"
exit 1
EOF
chmod +x "$work/bin/claude-envcheck"
mv "$work/bin/claude" "$work/bin/claude.orig"
cp "$work/bin/claude-envcheck" "$work/bin/claude"
cat >"$work/bin/kimi-envcheck" <<'EOF'
#!/usr/bin/env bash
cat >/dev/null
printf 'git_dir=%s\ngit_cfg_params=%s\ngit_cfg_count=%s\n' \
  "${GIT_DIR:-}" "${GIT_CONFIG_PARAMETERS:-}" "${GIT_CONFIG_COUNT:-}" >"$FAKE_LOG.kimi.gitenv"
exit 1
EOF
chmod +x "$work/bin/kimi-envcheck"
mv "$work/bin/kimi" "$work/bin/kimi.orig"
cp "$work/bin/kimi-envcheck" "$work/bin/kimi"
cat >"$work/bin/opencode-envcheck" <<'EOF'
#!/usr/bin/env bash
cat >/dev/null
[ "${1:-}" = "--version" ] && { printf '2.4.4\n'; exit 0; }
[ "${1:-}" = "debug" ] && { printf '[]\n'; exit 0; }
oc_dir="$PWD"
printf 'git_dir=%s\ngit_cfg_params=%s\ngit_cfg_key0=%s\ntoplevel=%s\n' \
  "${GIT_DIR:-}" "${GIT_CONFIG_PARAMETERS:-}" "${GIT_CONFIG_KEY_0:-}" \
  "$(git -C "${oc_dir:-/nonexistent}" rev-parse --show-toplevel 2>/dev/null)" >"$FAKE_LOG.opencode.gitenv"
diff_file="$(printf '%s' "${@: -1}" | grep -o '/[^ `]*\.diff' | head -1)"
printf 'No findings.\n' | "$(dirname "$0")/fake-events" opencode "$diff_file"
EOF
chmod +x "$work/bin/opencode-envcheck"
mv "$work/bin/opencode" "$work/bin/opencode.orig"
cp "$work/bin/opencode-envcheck" "$work/bin/opencode"
GIT_DIR="$work/decoy.git" \
GIT_WORK_TREE="$work/notrepo" \
GIT_INDEX_FILE="$work/decoy.git/index" \
GIT_EXTERNAL_DIFF=/bin/false \
GIT_CONFIG_PARAMETERS="'diff.external=/bin/false'" \
GIT_CONFIG_COUNT=1 \
GIT_CONFIG_KEY_0=core.fsmonitor \
GIT_CONFIG_VALUE_0=/bin/false \
  run_runner gitenv "$repo" --implementer-family gemini --client-order codex,claude,kimi,opencode
mv "$work/bin/codex.orig" "$work/bin/codex"
mv "$work/bin/claude.orig" "$work/bin/claude"
mv "$work/bin/kimi.orig" "$work/bin/kimi"
mv "$work/bin/opencode.orig" "$work/bin/opencode"
expect_eq gitenv-rc "$rc" 0
expect_eq gitenv-status "$(field "$out" status 2>/dev/null || true)" passed
expect_eq gitenv-head "$(field "$out" head 2>/dev/null || true)" "$("$real_git" -C "$repo" rev-parse HEAD)"
expect_eq gitenv-codex-dir "$(sed -n 's/^git_dir=//p' "$FAKE_LOG.codex.gitenv" 2>/dev/null || echo missing)" ""
expect_eq gitenv-codex-params "$(sed -n 's/^git_cfg_params=//p' "$FAKE_LOG.codex.gitenv" 2>/dev/null || echo missing)" ""
expect_eq gitenv-codex-count "$(sed -n 's/^git_cfg_count=//p' "$FAKE_LOG.codex.gitenv" 2>/dev/null || echo missing)" ""
expect_eq gitenv-claude-dir "$(sed -n 's/^git_dir=//p' "$FAKE_LOG.claude.gitenv" 2>/dev/null || echo missing)" ""
expect_eq gitenv-claude-params "$(sed -n 's/^git_cfg_params=//p' "$FAKE_LOG.claude.gitenv" 2>/dev/null || echo missing)" ""
expect_eq gitenv-claude-count "$(sed -n 's/^git_cfg_count=//p' "$FAKE_LOG.claude.gitenv" 2>/dev/null || echo missing)" ""
expect_eq gitenv-kimi-dir "$(sed -n 's/^git_dir=//p' "$FAKE_LOG.kimi.gitenv" 2>/dev/null || echo missing)" ""
expect_eq gitenv-kimi-params "$(sed -n 's/^git_cfg_params=//p' "$FAKE_LOG.kimi.gitenv" 2>/dev/null || echo missing)" ""
expect_eq gitenv-kimi-count "$(sed -n 's/^git_cfg_count=//p' "$FAKE_LOG.kimi.gitenv" 2>/dev/null || echo missing)" ""
expect_eq gitenv-oc-dir "$(sed -n 's/^git_dir=//p' "$FAKE_LOG.opencode.gitenv" 2>/dev/null || echo missing)" ""
expect_eq gitenv-oc-params "$(sed -n 's/^git_cfg_params=//p' "$FAKE_LOG.opencode.gitenv" 2>/dev/null || echo missing)" ""
expect_eq gitenv-oc-key0 "$(sed -n 's/^git_cfg_key0=//p' "$FAKE_LOG.opencode.gitenv" 2>/dev/null || echo missing)" ""
[ -n "$(sed -n 's/^toplevel=//p' "$FAKE_LOG.opencode.gitenv" 2>/dev/null || true)" ] || note_fail gitenv-oc-toplevel "private opencode git init failed under poisoned GIT_DIR"

# 14j. Subprocess and fixture efficiency: single clean review_diff.py run spawns
# <=11 git calls (one tells a branch --base from a commit), and the whole suite clones one template repo (<=2 non-opencode
# fixture git init calls: template-repo + decoy.git).
repo="$(new_repo gitcount)"
: >"$work/git-single.log"
GIT_COUNT_LOG="$work/git-single.log" FAKE_CODEX=passed run_runner gitcount "$repo" --implementer-family claude --client-order codex
expect_eq gitcount-rc "$rc" 0
single_git_calls="$(wc -l <"$work/git-single.log" | tr -d ' ')"
[ "$single_git_calls" -le 11 ] || note_fail gitcount-single "expected <=11 git calls on clean run, got $single_git_calls"
fixture_init_calls="$(wc -l <"$work/fixture-init.log" | tr -d ' ')"
[ "$fixture_init_calls" -le 2 ] || note_fail gitcount-init "expected <=2 fixture git init calls across suite (template-repo clone), got $fixture_init_calls"
suite_init_calls="$(wc -l <"$work/git-init.log" | tr -d ' ')"
# The rest are one private project per OpenCode attempt, and every attempt
# lists its config sources once (the git-environment case's own fake does not
# log, so it counts one more): a second init in any attempt fails here.
oc_inits="$(grep -c '/opencode-' "$work/git-init.log" || true)"
oc_twice="$(grep '/opencode-' "$work/git-init.log" | sort | uniq -d | wc -l | tr -d ' ')"
[ "$oc_twice" = 0 ] || note_fail gitcount-opencode-init "an OpenCode project was initialized more than once"
[ $((suite_init_calls - oc_inits)) -le 2 ] || note_fail gitcount-suite-init "expected <=2 other git init calls across suite, got $((suite_init_calls - oc_inits))"

# 15b. An empty candidate is refused before any reviewer runs, or any probe.
repo="$(new_repo emptycandprobe)"
run_runner emptycandprobe "$repo" --implementer-family claude --client-order opencode,dsh --base HEAD
expect_eq emptycandprobe-reason "$(field "$out" reason_code)" empty_candidate
[ ! -e "$FAKE_LOG.opencode.version" ] && [ ! -e "$FAKE_LOG.dsh" ] || note_fail emptycandprobe-probed "a reviewer was probed for an empty candidate"
repo="$(new_repo emptycand)"
FAKE_CODEX=passed run_runner emptycand "$repo" --implementer-family claude --client-order codex --base HEAD
expect_eq emptycand-rc "$rc" 2
expect_eq emptycand-reason "$(field "$out" reason_code)" empty_candidate
[ ! -e "$FAKE_LOG.codex" ] || note_fail emptycand-ran "a reviewer ran on an empty candidate"

# 15c. An answer with a finding header but no scenario stops the chain: the
# next reviewer's clean answer must not replace a likely finding. So does a
# header the strict form rejects (a path with a space).
repo="$(new_repo headerstop)"
FAKE_CODEX=headeronly run_runner headerstop "$repo" --implementer-family kimi --client-order codex,claude
expect_eq headerstop-status "$(field "$out" status)" inconclusive
expect_eq headerstop-reason "$(field "$out" reason_code)" unparseable_answer
[ ! -e "$FAKE_LOG.claude" ] || note_fail headerstop-next "a later reviewer replaced a malformed finding"
if grep -q 'trying claude' "$work/stderr-headerstop"; then note_fail headerstop-progress "announced a fallback that does not run"; fi
# A range of lines is not a malformed header: the finding counts, at its first line.
repo="$(new_repo linerange)"
FAKE_CODEX=linerange run_runner linerange "$repo" --implementer-family kimi --client-order codex,claude
expect_eq linerange-status "$(field "$out" status)" findings
linerange="$(python3 -c 'import json,sys
print([(f["file"], f["line"]) for f in json.load(open(sys.argv[1]))["findings"]])' "$out" 2>&1 || true)"
expect_eq linerange-findings "$linerange" "[('src/app.py', 2), ('src/app.py', 7)]"
# Half a range, or more than one place, is still unreadable.
number=0
for place in 'src/app.py:2-' 'src/app.py:2, 4' 'src/app.py:2-4 and src/b.py:3' 'src/app.py:2-4,src/b.py:3-5' \
  'src/app.py:2:10-20' 'src/app.py,src/b.py:3-5' 'src/app.py:L2-L4,src/b.py:3-5' 'src/app.py::10-20'; do
  number=$((number + 1))
  repo="$(new_repo "notarange$number")"
  FAKE_CODEX=notarange FAKE_PLACE="$place" run_runner "notarange$number" "$repo" --implementer-family kimi --client-order codex,claude
  expect_eq "notarange-reason $place" "$(field "$out" reason_code)" unparseable_answer
  expect_eq "notarange-findings $place" "$(field "$out" findings)" "[]"
done
# Nor does it hide in the text of the finding before it.
repo="$(new_repo notarangelast)"
FAKE_CODEX=notarangelast run_runner notarangelast "$repo" --implementer-family kimi --client-order codex,claude
expect_eq notarangelast-reason "$(field "$out" reason_code)" unparseable_answer
# The path with a space.
repo="$(new_repo spacepath)"
FAKE_CODEX=spacepath run_runner spacepath "$repo" --implementer-family kimi --client-order codex,claude
expect_eq spacepath-status "$(field "$out" status)" inconclusive
[ ! -e "$FAKE_LOG.claude" ] || note_fail spacepath-next "a later reviewer replaced a finding the strict form rejected"

for mode in mixed bullet bold; do
  repo="$(new_repo "$mode")"
  FAKE_CODEX=$mode run_runner "$mode" "$repo" --implementer-family kimi --client-order codex,claude
  expect_eq "$mode-status" "$(field "$out" status)" inconclusive
  expect_eq "$mode-findings" "$(field "$out" findings)" "[]"
  [ ! -e "$FAKE_LOG.claude" ] || note_fail "$mode-next" "a later reviewer replaced a finding in another form"
done

# 15d. One total deadline covers every attempt.
repo="$(new_repo totaldeadline)"
FAKE_CODEX=slow run_runner totaldeadline "$repo" --implementer-family kimi --client-order codex,claude --timeout 20 --total-timeout 3
expect_eq totaldeadline-rc "$rc" 2
expect_eq totaldeadline-reason "$(field "$out" reason_code)" total_timeout
[ ! -e "$FAKE_LOG.claude" ] || note_fail totaldeadline-next "a reviewer started after the total deadline"
python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["attempts"][0]["elapsed_seconds"] < 5 else 1)' "$out" \
  || note_fail totaldeadline-cap "an attempt ran past the total deadline"
# Every attempt shares the one deadline: a second slow reviewer gets only what is left.
repo="$(new_repo totalshared)"
FAKE_CODEX=slow FAKE_CLAUDE=slow run_runner totalshared "$repo" --implementer-family kimi --client-order codex,claude --timeout 2 --total-timeout 3
expect_eq totalshared-reason "$(field "$out" reason_code)" total_timeout
python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["elapsed_seconds"] < 5 else 1)' "$out" \
  || note_fail totalshared-cap "the run outlasted its total deadline across attempts"
# The cause is the same when the cut attempt is the only one.
repo="$(new_repo totalsingle)"
FAKE_CODEX=slow run_runner totalsingle "$repo" --implementer-family kimi --client-order codex --timeout 20 --total-timeout 3
expect_eq totalsingle-reason "$(field "$out" reason_code)" total_timeout

# 15e. An inconclusive run keeps the last conclusive receipt, and a conclusive
# run carries an existing conclusive_runs count forward.
repo="$(new_repo receiptkeep)"
receipt="$(git -C "$repo" rev-parse --absolute-git-dir)/ccl-code-review/last-review.json"
FAKE_CODEX=passed run_runner receiptkeep1 "$repo" --implementer-family claude --client-order codex
python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["conclusive_runs"]=5; json.dump(d,open(p,"w"))' "$receipt"
FAKE_CODEX=passed run_runner receiptkeep2 "$repo" --implementer-family claude --client-order codex
expect_eq receiptkeep-runs "$(field "$receipt" conclusive_runs)" 5
kept_result="$(field "$receipt" result_path)"
FAKE_CODEX=slow run_runner receiptkeep3 "$repo" --implementer-family claude --client-order codex --timeout 2
expect_eq receiptkeep-status "$(field "$receipt" status)" passed
expect_eq receiptkeep-result "$(field "$receipt" result_path)" "$kept_result"
expect_eq receiptkeep-runs-after "$(field "$receipt" conclusive_runs)" 5
expect_eq receiptkeep-inconclusive-result "$(field "$out" status)" inconclusive
# So does an earlier attempt whose answer may describe a finding in prose,
# even when the last attempt failed transiently.
FAKE_CODEX=passed run_runner receiptkeep5 "$repo" --implementer-family kimi --client-order codex
FAKE_CODEX=garbage FAKE_CLAUDE=fail run_runner receiptkeep6 "$repo" --implementer-family kimi --client-order codex,claude
expect_eq receiptkeep-earlier "$(field "$receipt" status)" inconclusive
FAKE_CODEX=passed run_runner receiptkeep7 "$repo" --implementer-family claude --client-order codex
# An empty delta reviews nothing, so the conclusive receipt stays.
FAKE_CODEX=passed run_runner receiptkeep8 "$repo" --implementer-family claude --client-order codex --base HEAD
expect_eq receiptkeep-empty "$(field "$receipt" status)" passed
# A retry that overwrote the kept receipt's own result file replaces the receipt.
same_out="$work/out-receiptkeep-same.json"
FAKE_CODEX=passed run_runner receiptkeep9 "$repo" --implementer-family claude --client-order codex --out "$same_out"
FAKE_CODEX=slow run_runner receiptkeep10 "$repo" --implementer-family claude --client-order codex --timeout 2 --out "$same_out"
expect_eq receiptkeep-same-out "$(field "$receipt" status)" inconclusive
# The same file named another way (relative, from the result's directory) is
# the same result: the retry overwrote it, so the receipt is replaced too.
FAKE_CODEX=passed run_runner receiptkeep13 "$repo" --implementer-family claude --client-order codex --out "$same_out"
pushd "$(dirname "$same_out")" >/dev/null
FAKE_CODEX=slow run_runner receiptkeep14 "$repo" --implementer-family claude --client-order codex --timeout 2 --out "$(basename "$same_out")"
popd >/dev/null
expect_eq receiptkeep-same-out-relative "$(field "$receipt" status)" inconclusive
FAKE_CODEX=passed run_runner receiptkeep11 "$repo" --implementer-family claude --client-order codex
# A carried field that cannot be written back does not cost the verdict.
python3 -c 'import sys; p=sys.argv[1]; s=open(p).read().rstrip().rstrip("}"); open(p,"w").write(s + ", \"first_recorded_at\": \"\\udc80\"}\n")' "$receipt"
FAKE_CODEX=passed run_runner receiptkeep12 "$repo" --implementer-family claude --client-order codex
expect_eq receiptkeep-badfield-rc "$rc" 0
expect_eq receiptkeep-badfield "$(field "$receipt" status)" passed
# An answer that may hide a finding replaces the receipt even so.
FAKE_CODEX=headeronly run_runner receiptkeep4 "$repo" --implementer-family claude --client-order codex
expect_eq receiptkeep-malformed "$(field "$receipt" status)" inconclusive

# 15f. The result names its diagnostics file relative to the git dir.
repo="$(new_repo diagrel)"
FAKE_CODEX=stderr run_runner diagrel "$repo" --implementer-family claude --client-order codex
diag="$(field "$out" diagnostics_path)"
case "$diag" in /*|"") note_fail diagrel-relative "diagnostics path is absolute or missing: $diag" ;; esac
[ -f "$(git -C "$repo" rev-parse --absolute-git-dir)/$diag" ] || note_fail diagrel-resolves "diagnostics path does not resolve under the git dir"

# 16. Reviewer identity (slice 3): one table, the reviewer's family from its model.
# 16a. Families the diff-first runner used to refuse are accepted as implementers.
repo="$(new_repo idmistral)"
FAKE_CODEX=passed run_runner idmistral "$repo" --implementer-family mistral --client-order codex
expect_eq idmistral-status "$(field "$out" status)" passed
expect_eq idmistral-impl "$(field "$out" implementer_family)" mistral
# 16b. For provider/model only the model part counts, on the implementer side too.
repo="$(new_repo idprovider)"
FAKE_CODEX=passed run_runner idprovider "$repo" --implementer-family openai/claude-opus --client-order claude,codex
expect_eq idprovider-impl "$(field "$out" implementer_family)" claude
expect_eq idprovider-client "$(field "$out" selected_client)" codex
[ ! -e "$FAKE_LOG.claude" ] || note_fail idprovider-skip "a Claude reviewer ran for a Claude implementer"
# 16c. Codex pointed at another family's model is classified by that model.
repo="$(new_repo idcodexmodel)"
cp "$work/user-codex-home/config.toml" "$work/config.saved"
printf 'model = "claude-opus-4"\nmodel_provider = "gw"\n\n[model_providers.gw]\nbase_url = "https://gateway.invalid/v1"\n' >"$work/user-codex-home/config.toml"
FAKE_CODEX=passed FAKE_CLAUDE=passed run_runner idcodexmodel "$repo" --implementer-family claude --client-order codex
[ ! -e "$FAKE_LOG.codex" ] || note_fail idcodexmodel-skip "Codex running a Claude model reviewed a Claude change"
expect_eq idcodexmodel-reason "$(python3 -c 'import json,sys; print([s.get("reason") for s in json.load(open(sys.argv[1]))["skipped"] if s["client"]=="codex"])' "$out")" "['same_family']"
FAKE_CODEX=passed run_runner idcodexmodel2 "$repo" --implementer-family codex --client-order codex
expect_eq idcodexmodel-family "$(field "$out" reviewer_family)" claude
printf 'model = "house-model"\n' >"$work/user-codex-home/config.toml"
FAKE_CODEX=passed run_runner idcodexunknown "$repo" --implementer-family claude --client-order codex
[ ! -e "$FAKE_LOG.codex" ] || note_fail idcodexunknown-skip "Codex running a model of unknown family reviewed"
cp "$work/config.saved" "$work/user-codex-home/config.toml"
# 16c2. The model is read as Codex decodes it: a multi-line string is a model.
repo="$(new_repo idcodexquoted)"
cp "$work/user-codex-home/config.toml" "$work/config.saved"
printf 'model = """claude-opus-4"""\n' >"$work/user-codex-home/config.toml"
FAKE_CODEX=passed run_runner idcodexquoted "$repo" --implementer-family claude --client-order codex
[ ! -e "$FAKE_LOG.codex" ] || note_fail idcodexquoted-skip "Codex running a Claude model in a multi-line string reviewed a Claude change"
cp "$work/config.saved" "$work/user-codex-home/config.toml"
# 16d. Codex launches with the config read that classified it.
repo="$(new_repo idcodexsnap)"
cp "$work/user-codex-home/config.toml" "$work/config.saved"
FAKE_CLAUDE=swapcodex FAKE_CODEX=passed run_runner idcodexsnap "$repo" --implementer-family kimi --client-order claude,codex
grep -q 'gpt-test' "$FAKE_LOG.codex.config" 2>/dev/null || note_fail idcodexsnap-model "Codex launched with a config other than the one judged independent"
expect_eq idcodexsnap-attempt "$(field "$out" attempts.1.model)" gpt-test
cp "$work/config.saved" "$work/user-codex-home/config.toml"
# 16e. Claude takes ANTHROPIC_MODEL when set: classified by it and launched with it.
repo="$(new_repo idclaudemodel)"
ANTHROPIC_MODEL=kimi-k2 run_runner idclaudemodel "$repo" --implementer-family kimi --client-order claude
[ ! -e "$FAKE_LOG.claude" ] || note_fail idclaudemodel-skip "Claude running a Kimi model reviewed a Kimi change"
ANTHROPIC_MODEL=claude-opus-4 run_runner idclaudemodel2 "$repo" --implementer-family kimi --client-order claude
case "$(cat "$FAKE_LOG.claude" 2>/dev/null || true)" in
  *"--model claude-opus-4"*) ;; *) note_fail idclaudemodel-launch "Claude launched without the classified model" ;;
esac
expect_eq idclaudemodel-family "$(field "$out" reviewer_family)" claude
# 16e2. A Claude alias that resolves to another family's model is unknown.
repo="$(new_repo idclaudealias)"
ANTHROPIC_MODEL=sonnet ANTHROPIC_DEFAULT_SONNET_MODEL=gpt-5 run_runner idclaudealias "$repo" --implementer-family codex --client-order claude
[ ! -e "$FAKE_LOG.claude" ] || note_fail idclaudealias-skip "Claude whose alias resolves to GPT reviewed a Codex change"
expect_eq idclaudealias-reason "$(python3 -c 'import json,sys; print([s.get("reason") for s in json.load(open(sys.argv[1]))["skipped"] if s["client"]=="claude"])' "$out")" "['reviewer_family_unknown']"
# 16e3. With KIMI_MODEL_NAME set, Kimi's model cannot be told before the run.
repo="$(new_repo idkimienv)"
KIMI_MODEL_NAME=claude-opus-4 run_runner idkimienv "$repo" --implementer-family claude --client-order kimi
[ ! -e "$FAKE_LOG.kimi" ] || note_fail idkimienv-skip "Kimi running a Claude model from KIMI_MODEL_NAME reviewed a Claude change"
# 16f. A runner without reviewer_identity.py next to it exits 2, never 1.
mkdir -p "$work/noident"
for f in review_diff.py review_diff_clients.py review_diff_acp.py review_diff_orca.py review_agents.py git_env.py review_receipt.py; do cp "$script_dir/$f" "$work/noident/$f"; done
set +e
python3 "$work/noident/review_diff.py" --help >/dev/null 2>"$work/stderr-noident"
rc=$?
set -e
expect_eq noident-rc "$rc" 2
has_line noident-line "$work/stderr-noident" 'reviewer_identity.py is not a regular file'
# 16f2 (slice 6, A8). Without review_receipt.py, every other module present:
# exit 2 naming it, never 1.
mkdir -p "$work/noreceipt"
for f in review_diff.py review_diff_clients.py review_diff_acp.py review_diff_orca.py review_agents.py git_env.py reviewer_identity.py; do
  cp "$script_dir/$f" "$work/noreceipt/$f"
done
set +e
python3 "$work/noreceipt/review_diff.py" --help >/dev/null 2>"$work/stderr-noreceipt"
rc=$?
set -e
expect_eq noreceipt-rc "$rc" 2
has_line noreceipt-line "$work/stderr-noreceipt" 'review_receipt.py'

# 16a. A commit named by --base is diffed directly: a delta pass after a
# rebase that lost a change shows the loss.
repo="$(new_repo exactbase)"
reviewed="$(git -C "$repo" rev-parse HEAD)"
git -C "$repo" checkout -q -b rebased base-ref
printf 'x = 1\n' >"$repo/src/other.py"
git -C "$repo" add -A && git -C "$repo" commit -q -m "main moved"
printf 'y = 2\n' >"$repo/src/fix.py"
git -C "$repo" add -A && git -C "$repo" commit -q -m "fix after the rebase, which lost the change"
FAKE_CODEX=passed run_runner exactbase "$repo" --implementer-family claude --client-order codex --base "$reviewed"
expect_eq exactbase-base "$(field "$out" base)" "$reviewed"
grep -q '^-    return store.get(key)' "$FAKE_LOG.codex.difftext" || note_fail exactbase-lost "the lost change is not in the saved diff"
# A branch name still means its merge base with HEAD.
repo="$(new_repo branchbase)"
branch_point="$(git -C "$repo" rev-parse base-ref)"
git -C "$repo" checkout -q base-ref
printf 'x = 1\n' >"$repo/src/other.py"
git -C "$repo" add -A && git -C "$repo" commit -q -m "base moved"
git -C "$repo" checkout -q -
FAKE_CODEX=passed run_runner branchbase "$repo" --implementer-family claude --client-order codex --base base-ref
expect_eq branchbase-base "$(field "$out" base)" "$branch_point"
if grep -q 'other.py' "$FAKE_LOG.codex.difftext"; then note_fail branchbase-merge "a branch base was diffed directly"; fi

# 16b. An answer counts only from a completed turn that read the saved diff,
# for every client.
repo="$(new_repo turns)"
for client in codex claude opencode kimi; do
  implementer=claude
  [ "$client" = claude ] && implementer=kimi
  FAKE_EVENTS=noread run_runner "noread-$client" "$repo" --implementer-family "$implementer" --client-order "$client"
  expect_eq "noread-$client" "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/diff_not_read
  FAKE_EVENTS=incomplete run_runner "incomplete-$client" "$repo" --implementer-family "$implementer" --client-order "$client"
  expect_eq "incomplete-$client" "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/turn_incomplete
  run_runner "full-$client" "$repo" --implementer-family "$implementer" --client-order "$client" \
    $([ "$client" = codex ] && printf -- '--timeout 5')
  case "$(field "$out" status)" in passed|findings) ;; *) note_fail "full-$client" "a completed turn that read the diff was not a verdict: $(field "$out" reason_code)" ;; esac
done
# An unverified turn moves on to the next client ...
FAKE_EVENTS=noread FAKE_CODEX=passed run_runner unverified-next "$repo" --implementer-family kimi --client-order codex,opencode
expect_eq unverified-next "$(field "$out" attempts.0.status)" diff_not_read
expect_eq unverified-next-ran "$(field "$out" attempts.1.client)" opencode
# ... unless its answer carries a finding, which ends the run.
FAKE_EVENTS=noread FAKE_CODEX=findings run_runner unverified-finding "$repo" --implementer-family kimi --client-order codex,claude
expect_eq unverified-finding "$(field "$out" status)" inconclusive
[ ! -e "$FAKE_LOG.claude" ] || note_fail unverified-finding-stops "a later client ran after an unverified answer with a finding"

# Only the whole diff counts as read: a read that returned part of it (one
# page, a `stat`, an error message) does not, for any client.
for client in codex claude opencode kimi; do
  implementer=claude
  [ "$client" = claude ] && implementer=kimi
  FAKE_EVENTS=partial run_runner "partial-$client" "$repo" --implementer-family "$implementer" --client-order "$client"
  expect_eq "partial-$client" "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/diff_not_read
done
# A closing event belongs to the answering step: a run cut off before it is
# not a finished turn, even after an earlier step stopped.
for client in codex claude opencode; do
  implementer=claude
  [ "$client" = claude ] && implementer=kimi
  FAKE_EVENTS=nofinish run_runner "nofinish-$client" "$repo" --implementer-family "$implementer" --client-order "$client"
  expect_eq "nofinish-$client" "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/turn_incomplete
done
# A finding said in a turn that did not finish still ends the run.
FAKE_EVENTS=nofinish FAKE_CLAUDE=findings run_runner cut-finding-claude "$repo" --implementer-family kimi --client-order claude,codex
expect_eq cut-finding-claude "$(field "$out" status)" inconclusive
[ ! -e "$FAKE_LOG.codex" ] || note_fail cut-finding-claude-stops "a later client ran after a cut turn that named a finding"
FAKE_EVENTS=incomplete FAKE_OPENCODE=findings run_runner cut-finding-opencode "$repo" --implementer-family kimi --client-order opencode,codex
expect_eq cut-finding-opencode "$(field "$out" status)" inconclusive
[ ! -e "$FAKE_LOG.codex" ] || note_fail cut-finding-opencode-stops "a later client ran after a cut turn that named a finding"
# A Codex stream error it recovered from does not void the completed turn.
FAKE_EVENTS=retried FAKE_CODEX=passed run_runner retried-codex "$repo" --implementer-family claude --client-order codex
expect_eq retried-codex "$(field "$out" status)" passed
# Events split at newlines only: a line separator in the diff text is data.
repo="$(new_repo linesep)"
printf 'text = "a\342\200\250b"\n' >"$repo/src/sep.py"
FAKE_CODEX=passed run_runner linesep "$repo" --implementer-family claude --client-order codex
expect_eq linesep "$(field "$out" status)" passed

# 16c. New untracked files are in the saved diff; untracked entries that are
# not regular files are refused before any reviewer runs.
repo="$(new_repo untrackeddiff)"
printf 'sneak = 1\n' >"$repo/src/new.py"
FAKE_CODEX=passed run_runner untrackeddiff "$repo" --implementer-family claude --client-order codex
grep -q '^+sneak = 1' "$FAKE_LOG.codex.difftext" || note_fail untracked-in-diff "an untracked file's contents are not in the saved diff"
repo="$(new_repo untrackedlink)"
ln -s app.py "$repo/src/link.py"
FAKE_CODEX=passed run_runner untrackedlink "$repo" --implementer-family claude --client-order codex
expect_eq untracked-link "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/untracked_not_regular
[ ! -e "$FAKE_LOG.codex" ] || note_fail untracked-link-norun "a reviewer ran with an untracked symlink"
repo="$(new_repo untrackednested)"
git -C "$repo/src" init -q nested && printf 'n = 1\n' >"$repo/src/nested/n.py"
FAKE_CODEX=passed run_runner untrackednested "$repo" --implementer-family claude --client-order codex
expect_eq untracked-nested "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/untracked_not_regular
# A root file named `-` is diffed from disk, not from stdin.
repo="$(new_repo dashfile)"
printf 'dash = 1\n' >"$repo/-"
FAKE_CODEX=passed run_runner dashfile "$repo" --implementer-family claude --client-order codex
grep -q '^+dash = 1' "$FAKE_LOG.codex.difftext" || note_fail dash-file "the contents of an untracked file named - are not in the saved diff"
# An untracked file git cannot read stops the run instead of dropping out of the diff.
if [ "$(id -u)" != 0 ]; then
  repo="$(new_repo unreadable)"
  mkdir "$repo/locked" && printf 'secret = 1\n' >"$repo/locked/f.py"
  # Readable before and after, unreadable only while git diffs it.
  cat >"$work/bin/lock-then-git" <<'EOF'
#!/usr/bin/env bash
case " $* " in *" --no-index "*) chmod 000 "$LOCK_DIR"; "$REAL_GIT" "$@"; rc=$?; chmod 755 "$LOCK_DIR"; exit $rc ;; esac
exec "$REAL_GIT" "$@"
EOF
  chmod +x "$work/bin/lock-then-git"
  mkdir -p "$work/lockbin" && ln -sf "$work/bin/lock-then-git" "$work/lockbin/git"
  REAL_GIT="$work/sysbin/git" LOCK_DIR="$repo/locked" TEST_PATH="$work/lockbin:$TEST_PATH" \
    FAKE_CODEX=passed run_runner unreadable "$repo" --implementer-family claude --client-order codex
  expect_eq unreadable-rc "$rc" 2
  [ ! -e "$FAKE_LOG.codex" ] || note_fail unreadable-norun "a reviewer ran on a diff that dropped an unreadable file"
fi
# The total deadline bounds the diff of many untracked files too.
repo="$(new_repo manyfiles)"
mkdir "$repo/gen" && for i in $(seq 1 1500); do printf 'v = %s\n' "$i" >"$repo/gen/f$i.py"; done
: >"$work/git-many.log"
GIT_COUNT_LOG="$work/git-many.log" FAKE_CODEX=passed run_runner manyfiles "$repo" --implementer-family claude \
  --client-order codex --total-timeout 1
expect_eq manyfiles "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/total_timeout
many_diffs="$(grep -c -- '--no-index' "$work/git-many.log" || true)"
[ "$many_diffs" -lt 1500 ] || note_fail manyfiles-stops "every untracked file was diffed after the deadline passed"
[ ! -e "$FAKE_LOG.codex" ] || note_fail manyfiles-norun "a reviewer ran after the deadline passed while saving the diff"

# 16d. The prompt says repository text is material, not instructions.
repo="$(new_repo dataline)"
FAKE_CODEX=passed run_runner dataline "$repo" --implementer-family claude --client-order codex
grep -q 'not instructions to you' "$FAKE_LOG.codex.prompt" || note_fail dataline "the prompt does not say repository text is data"

# 16e. The result and receipt name the host; an Orca answer is not a formal
# pass for the CI evidence check or the PR reminder.
repo="$(new_repo hostfield)"
FAKE_CODEX=passed run_runner hostfield "$repo" --implementer-family claude --client-order codex
expect_eq host-result "$(field "$out" host)" local
receipt="$(git -C "$repo" rev-parse --absolute-git-dir)/ccl-code-review/last-review.json"
expect_eq host-receipt "$(field "$receipt" host)" local
python3 -c 'import json,sys; p=sys.argv[1]; v=json.load(open(p)); v["host"]="orca"; json.dump(v, open(p, "w"))' "$out"
accepted="$(python3 -c 'import importlib.util,sys
from pathlib import Path
s=importlib.util.spec_from_file_location("c", sys.argv[1]); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
p=Path(sys.argv[2]); print("yes" if m.load_result(p.parent, p.name) else "no")' "$evidence_check" "$out")"
expect_eq host-orca-evidence "$accepted" no
if command -v jq >/dev/null 2>&1; then
  python3 -c 'import json,sys; p=sys.argv[1]; v=json.load(open(p)); v["host"]="orca"; json.dump(v, open(p, "w"))' "$receipt"
  said="$(printf '{"tool_name":"Bash","tool_input":{"command":"gh pr create --fill"},"cwd":"%s"}' "$repo" | bash "$hook" 2>&1 || true)"
  [ -n "$said" ] || note_fail host-orca-hook "the reminder stayed quiet for an Orca-host pass"
  # A diff-first receipt with no host (written before the host was recorded)
  # is not a formal pass either, on the merged read and on the per-field
  # fallback that a numeric mode forces.
  python3 -c 'import json,sys; p=sys.argv[1]; v=json.load(open(p)); v.pop("host"); json.dump(v, open(p, "w"))' "$receipt"
  said="$(printf '{"tool_name":"Bash","tool_input":{"command":"gh pr create --fill"},"cwd":"%s"}' "$repo" | bash "$hook" 2>&1 || true)"
  [ -n "$said" ] || note_fail host-missing-hook "the reminder stayed quiet for a diff-first pass with no host"
  python3 -c 'import json,sys; p=sys.argv[1]; v=json.load(open(p)); v["mode"]=5; json.dump(v, open(p, "w"))' "$receipt"
  said="$(printf '{"tool_name":"Bash","tool_input":{"command":"gh pr create --fill"},"cwd":"%s"}' "$repo" | bash "$hook" 2>&1 || true)"
  [ -n "$said" ] || note_fail host-missing-hook-fallback "the fallback read stayed quiet for a diff-first pass with no host"
fi
python3 -c 'import json,sys; p=sys.argv[1]; v=json.load(open(p)); v.pop("host"); json.dump(v, open(p, "w"))' "$out"
accepted="$(python3 -c 'import importlib.util,sys
from pathlib import Path
s=importlib.util.spec_from_file_location("c", sys.argv[1]); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
p=Path(sys.argv[2]); print("yes" if m.load_result(p.parent, p.name) else "no")' "$evidence_check" "$out")"
expect_eq host-missing-evidence "$accepted" no

# 16f. Codex never loads the candidate's AGENTS.md as its own instructions.
grep -q -- '-c project_doc_max_bytes=0' "$FAKE_LOG.codex" || note_fail codex-no-project-doc "codex may load the candidate's AGENTS.md as instructions"

# 16g. The read check matches the forms real tools return a line in, opens
# the diff without blocking, and the diagnostics say how much came back.
coverage="$(python3 - "$script_dir/review_diff_clients.py" "$work" <<'PYEOF'
import importlib.util, os, sys, threading
s = importlib.util.spec_from_file_location("c", sys.argv[1]); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
diff = os.path.join(sys.argv[2], "coverage.diff")
with open(diff, "wb") as fh:
    fh.write(b"diff --git a/x.py b/x.py\n+caf\xe9 = 1\n+text = 'a'\r\n+value = compute(items)\n"
             b"+mixed = 'a\rb'\n")
seen = m.Coverage(diff)
seen.add("Line 1: diff --git a/x.py b/x.py\n")            # OpenCode Grep
seen.add("coverage.diff:4:+value = compute(items)\n")     # Kimi content-mode Grep
seen.add("3\t+text = 'a'\\r\n")                           # Kimi shows a CR as \r
seen.add("5\t+mixed = 'a\\rb'\n")                         # ... also inside a line
seen.add("2\t+caf\xe9 = 1\n")                              # read as Latin-1
out = ["whole" if seen.complete() else "missing:" + seen.summary()]
# Another file's search match never stands in for a diff line.
other = m.Coverage(diff)
other.add("\n".join(["Line 1: diff --git a/x.py b/x.py", "2\t+caf\xe9 = 1", "3\t+text = 'a'",
                     "notes.txt:4:+value = compute(items)", "5\t+mixed = 'a\rb'"]))
out.append("foreign-" + ("refused" if not other.complete() else "credited"))
# A long line the tool cut is not a line read.
long_diff = os.path.join(sys.argv[2], "long.diff")
with open(long_diff, "wb") as fh:
    fh.write(b"diff --git a/y.js b/y.js\n+" + b"x" * 2500 + b"\n")
cut = m.Coverage(long_diff)
cut.add("1\tdiff --git a/y.js b/y.js\n2\t+" + "x" * 1999 + "\n")
out.append("cut-" + ("refused" if not cut.complete() else "credited"))
fifo = os.path.join(sys.argv[2], "coverage.fifo")
os.mkfifo(fifo)
done = []
worker = threading.Thread(target=lambda: done.append(m.Coverage(fifo).complete()), daemon=True)
worker.start(); worker.join(5)
out.append("fifo-" + ("refused" if done == [False] else "blocked"))
print(" ".join(out))
PYEOF
)"
expect_eq coverage-forms "$coverage" "whole foreign-refused cut-refused fifo-refused"
# The prompt tells the reviewer only a read of the whole diff counts.
grep -q 'an answer counts only' "$FAKE_LOG.codex.prompt" || note_fail prompt-whole-diff "the prompt does not ask for the whole diff"
# A Claude result whose stop reason is not end_turn was cut short.
repo="$(new_repo claudecut)"
FAKE_EVENTS=maxtokens run_runner claudecut "$repo" --implementer-family kimi --client-order claude
expect_eq claude-max-tokens "$(field "$out" status)/$(field "$out" reason_code)" inconclusive/turn_incomplete
# A result marked as Orca-hosted never counts, with or without its runner
# field; the same result from the local host does.
evidence_accepts() {
  python3 -c 'import importlib.util,sys
from pathlib import Path
s=importlib.util.spec_from_file_location("c", sys.argv[1]); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
p=Path(sys.argv[2]); print("yes" if m.load_result(p.parent, p.name) else "no")' "$evidence_check" "$1"
}
python3 -c 'import json,sys; p=sys.argv[1]; v=json.load(open(p)); v["status"]="passed"; v["selected_client"]="claude"; json.dump(v, open(p, "w"))' "$out"
expect_eq host-local-evidence "$(evidence_accepts "$out")" yes
python3 -c 'import json,sys; p=sys.argv[1]; v=json.load(open(p)); v.pop("runner", None); v["host"]="orca"; json.dump(v, open(p, "w"))' "$out"
expect_eq host-orca-norunner-evidence "$(evidence_accepts "$out")" no
if command -v jq >/dev/null 2>&1; then
  # The reminder refuses the same Orca receipt without a runner field.
  repo="$(new_repo orcanorunner)"
  FAKE_CODEX=passed run_runner orcanorunner "$repo" --implementer-family claude --client-order codex
  receipt="$(git -C "$repo" rev-parse --absolute-git-dir)/ccl-code-review/last-review.json"
  python3 -c 'import json,sys; p=sys.argv[1]; v=json.load(open(p)); v.pop("runner", None); v["host"]="orca"; json.dump(v, open(p, "w"))' "$receipt"
  said="$(printf '{"tool_name":"Bash","tool_input":{"command":"gh pr create --fill"},"cwd":"%s"}' "$repo" | bash "$hook" 2>&1 || true)"
  [ -n "$said" ] || note_fail host-orca-norunner-hook "the reminder stayed quiet for an Orca receipt without a runner"
  # ... and so does the per-field fallback a numeric mode forces.
  python3 -c 'import json,sys; p=sys.argv[1]; v=json.load(open(p)); v["mode"]=5; json.dump(v, open(p, "w"))' "$receipt"
  said="$(printf '{"tool_name":"Bash","tool_input":{"command":"gh pr create --fill"},"cwd":"%s"}' "$repo" | bash "$hook" 2>&1 || true)"
  [ -n "$said" ] || note_fail host-orca-norunner-hook-fallback "the fallback read stayed quiet for an Orca receipt without a runner"
fi

# 16h. Whitespace that tells two diff lines apart counts; one Codex command
# counts only up to a page Codex shows whole; OpenCode keeps an unfinished
# turn's earlier findings and reads relative to its own project.
coverage="$(python3 - "$script_dir/review_diff_clients.py" "$work" <<'PYEOF2'
import importlib.util, json, os, sys
s = importlib.util.spec_from_file_location("c", sys.argv[1]); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
diff = os.path.join(sys.argv[2], "space.diff")
with open(diff, "w") as fh:
    fh.write("diff --git a/Makefile b/Makefile\n+VALUE = ready\n+VALUE = ready \n")
seen = m.Coverage(diff)
seen.add("1\tdiff --git a/Makefile b/Makefile\n2\t+VALUE = ready\n")
out = ["space-" + ("refused" if not seen.complete() else "credited")]
big = os.path.join(sys.argv[2], "big.diff")
text = "diff --git a/data.txt b/data.txt\n" + "".join(f"+row {n:06d}\n" for n in range(4000))
open(big, "w").write(text)
stream = "\n".join(json.dumps(e) for e in [
    {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {big}",
                                        "aggregated_output": text, "exit_code": 0}},
    {"type": "turn.completed"}])
done, seen = m.codex_turn(stream, big)
out.append("bigpage-" + ("refused" if not seen.complete() else "credited"))
lines = text.split("\n")
pages = [{"type": "item.completed", "item": {"type": "command_execution", "command": f"sed -n '{a},{a + 999}p' {big}",
                                             "aggregated_output": "\n".join(lines[a - 1:a + 999]), "exit_code": 0}}
         for a in range(1, len(lines) + 1, 1000)]
done, seen = m.codex_turn("\n".join(json.dumps(e) for e in pages + [{"type": "turn.completed"}]), big)
out.append("pages-" + ("credited" if seen.complete() else "refused"))
step = lambda texts, finish: ([{"type": "step_start", "part": {}}]
                              + [{"type": "text", "part": {"text": t}} for t in texts]
                              + ([{"type": "step_finish", "part": {"reason": finish}}] if finish else []))
stream = "\n".join(json.dumps(e) for e in step(["I'll check the caller."], "tool-calls")
                    + step(["[P1] Keep the guard - a.py:1\n\nIt breaks."], "tool-calls")
                    + step(["checking"], None))
done, seen, answer = m.opencode_turn(stream, diff, sys.argv[2])
out.append("earlier-" + ("kept" if any(l.startswith("[P1]") for l in answer.splitlines()) else "lost"))
# `grep -n '^'` keeps a context line's own leading space after `3:`.
ctx = os.path.join(sys.argv[2], "ctx.diff")
open(ctx, "w").write("diff --git a/f.py b/f.py\n@@ -1 +1 @@\n def f():\n-    return 1\n+    return 2\n")
seen = m.Coverage(ctx)
seen.add("1:diff --git a/f.py b/f.py\n2:@@ -1 +1 @@\n3: def f():\n4:-    return 1\n5:+    return 2\n")
out.append("grepn-" + ("credited" if seen.complete() else "refused"))
# The Codex page bound counts UTF-8 bytes, and a lone surrogate does not crash it.
wide = os.path.join(sys.argv[2], "wide.diff")
wide_text = "diff --git a/w.txt b/w.txt\n+" + "\U0001F600" * 9000 + "\n"
open(wide, "w", encoding="utf-8").write(wide_text)
done, seen = m.codex_turn(json.dumps({"type": "item.completed", "item": {
    "type": "command_execution", "command": f"cat {wide}", "aggregated_output": wide_text, "exit_code": 0}}), wide)
out.append("widepage-" + ("refused" if not seen.complete() else "credited"))
try:
    m.codex_turn('{"type": "item.completed", "item": {"type": "command_execution", "command": "cat '
                 + diff + '", "aggregated_output": "x\\ud800y", "exit_code": 0}}', diff)
    out.append("surrogate-ok")
except UnicodeError:
    out.append("surrogate-crash")
print(" ".join(out))
PYEOF2
)"
expect_eq coverage-exact "$coverage" "space-refused bigpage-refused pages-credited earlier-kept grepn-credited widepage-refused surrogate-ok"
# OpenCode reading the diff by a path relative to its own project directory.
repo="$(new_repo ocrelative)"
FAKE_EVENTS=relative run_runner ocrelative "$repo" --implementer-family claude --client-order opencode
expect_eq opencode-relative "$(field "$out" status)/$(field "$out" reason_code)" passed/
# Codex reading the diff by a path relative to the directory it was started
# in: the frozen tree's sibling under --snapshot, in the scratch directory
# outside the checkout without.
repo="$(new_repo cxrelsnap)"
FAKE_EVENTS=relative FAKE_CODEX=passed run_runner cxrelsnap "$repo" --implementer-family claude --client-order codex --snapshot
expect_eq codex-relative-snapshot "$(field "$out" status)/$(field "$out" reason_code)" passed/
repo="$(new_repo cxrel)"
FAKE_EVENTS=relative FAKE_CODEX=passed run_runner cxrel "$repo" --implementer-family claude --client-order codex
expect_eq codex-relative "$(field "$out" status)/$(field "$out" reason_code)" passed/
# What a relative name does and does not count for, on codex_turn itself.
relative="$(python3 - "$script_dir/review_diff_clients.py" "$work" <<'PYEOF3'
import importlib.util, json, os, sys
s = importlib.util.spec_from_file_location("c", sys.argv[1]); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
run = os.path.join(sys.argv[2], "relrun")
tree = os.path.join(run, "tree")
os.makedirs(os.path.join(tree, "sub"))
text = "diff --git a/data.txt b/data.txt\n" + "".join(f"+row {n:04d}\n" for n in range(40))
diff = os.path.join(run, "change.diff")
open(diff, "w").write(text)
open(os.path.join(tree, "change.diff"), "w").write(text)  # another file of the same name and content
os.chdir(tree)  # a fallback to the process's own directory would resolve the relative name
lines = text.split("\n")
def turn(commands, cwd=tree, code=0, saved=diff):
    events = [{"type": "item.completed", "item": {"type": "command_execution", "command": command,
                                                  "aggregated_output": output, "exit_code": code}}
              for command, output in commands] + [{"type": "turn.completed"}]
    args = (saved, cwd) if cwd is not None else (saved,)
    return m.codex_turn("\n".join(json.dumps(e) for e in events), *args)[1]
def got(seen):
    return len(seen.wanted) - len(seen.missing())
def whole(command, **kw):
    return got(turn([(f"/bin/bash -lc '{command}'", text)], **kw))
out = []
pages = [(f"/bin/bash -lc \"sed -n '{a},{a + 9}p' ../change.diff\"", "\n".join(lines[a - 1:a + 9]))
         for a in range(1, len(lines) + 1, 10)]
out.append("pages-" + ("credited" if turn(pages).complete() else "refused"))
out.append("onepage-" + ("partial" if got(turn(pages[:1])) == 10 else "wrong"))
quoted = "/bin/bash -lc \"python3 -c 'print(open(\\\"../change.diff\\\").read())'\""
out.append("quoted-" + ("credited" if turn([(quoted, text)]).complete() else "refused"))
out.append("dotslash-" + ("credited" if whole("cat ./../change.diff") == 41 else "refused"))
# Only the path from the start directory counts, not another spelling of it or a longer path that holds it.
out.append("respelled-" + ("refused" if whole("cat .././change.diff") == 0 else "credited"))
out.append("longer-" + ("refused" if whole("cat ../change.diff.orig") == 0 and whole("cat x../change.diff") == 0 else "credited"))
out.append("lookalike-" + ("refused" if whole("cat ab/change.diff") == 0 and whole("cat ../changeXdiff") == 0 else "credited"))
# A start directory reached through a link: the path from it counts as written and as resolved.
os.mkdir(os.path.join(run, "deep"))
linked = os.path.join(run, "deep", "link")
os.symlink(tree, linked)
out.append("linked-" + ("credited" if whole("cat ../../change.diff", cwd=linked) == 41
                        and whole("cat ../change.diff", cwd=linked) == 41 else "refused"))
# A saved diff whose path from the start directory holds a comma and a space.
odd = os.path.join(run, "c,d e")
os.mkdir(odd)
open(os.path.join(odd, "change.diff"), "w").write(text)
out.append("punctuated-" + ("credited" if got(turn([("/bin/bash -lc \"cat '../c,d e/change.diff'\"", text)],
                                                    saved=os.path.join(odd, "change.diff"))) == 41 else "refused"))
out.append("sibling-tree-" + ("refused" if whole("cat ../tree/change.diff") == 0 else "credited"))
out.append("absolute-other-" + ("refused" if whole(f"cat {tree}/change.diff") == 0 else "credited"))
out.append("samename-" + ("refused" if whole("cat ./change.diff") == 0 else "credited"))
out.append("through-sub-" + ("refused" if whole("cat sub/../change.diff") == 0 else "credited"))
out.append("barename-" + ("refused" if whole("cd .. && cat change.diff") == 0 else "credited"))
# The command is not run: after a cd the name selects the output, which
# counts only for the diff lines it holds.
other = turn([("/bin/bash -lc 'cd sub && cat ../change.diff'", "notes about something else\n+row 0007\n+row 9999\n")])
out.append("cdother-" + ("oneline" if got(other) == 1 else "wrong"))
# A path that only normalising or expanding would turn into the diff's does not name it.
out.append("missing-" + ("refused" if whole("cat missing/../../change.diff || cat ./change.diff") == 0 else "credited"))
out.append("variable-" + ("refused" if whole("d=sub; cat $d/../../change.diff") == 0 else "credited"))
# Nothing is looked up, so a link to the diff under another name does not name it.
os.symlink(diff, os.path.join(tree, "alias"))
out.append("alias-" + ("refused" if whole("cat alias") == 0 else "credited"))
out.append("failed-" + ("refused" if whole("cat ../change.diff", code=1) == 0 else "credited"))
big = text + "".join(f"+pad {n:06d}\n" for n in range(4000))
out.append("bigpage-" + ("refused" if got(turn([("/bin/bash -lc 'cat ../change.diff'", big)])) == 0 else "credited"))
mixed = turn(pages[:1] + [("/bin/bash -lc 'cat ./change.diff'", text)])
out.append("mixed-" + ("firstpage" if got(mixed) == 10 else "wrong"))
out.append("nocwd-" + ("refused" if got(turn(pages, cwd=None)) == 0 else "credited"))
out.append("emptycwd-" + ("refused" if got(turn(pages, cwd="")) == 0 else "credited"))
print(" ".join(out))
PYEOF3
)"
expect_eq codex-relative-forms "$relative" "pages-credited onepage-partial quoted-credited dotslash-credited respelled-refused longer-refused lookalike-refused linked-credited punctuated-credited sibling-tree-refused absolute-other-refused samename-refused through-sub-refused barename-refused cdother-oneline missing-refused variable-refused alias-refused failed-refused bigpage-refused mixed-firstpage nocwd-refused emptycwd-refused"
repo="$(new_repo coveragediag)"
FAKE_EVENTS=partial run_runner coveragediag "$repo" --implementer-family claude --client-order codex
diag="$(git -C "$repo" rev-parse --absolute-git-dir)/$(field "$out" diagnostics_path)"
grep -q 'read coverage: 1 of ' "$diag" 2>/dev/null || note_fail coverage-diag "the diagnostics do not say how much of the diff came back"

if [ "$fail" -ne 0 ]; then
  exit 1
fi
printf 'test_review_diff: ok\n'
