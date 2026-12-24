#!/usr/bin/env bash
# Advisory only. Avoid starting a parser for ordinary commands.
input=$(cat) || exit 0
case "$input" in
  *'|'*|*';'*) ;;
  *) exit 0 ;;
esac
python3 -I -c '
import json, os, re, shlex, sys
command = json.load(sys.stdin)["tool_input"]["command"]
if not isinstance(command, str) or len(command) > 65536:
    sys.exit()
lexer = shlex.shlex(command, posix=True, punctuation_chars="|;&\n")
lexer.whitespace = " \t\r"
lexer.whitespace_split = True
tokens = list(lexer)
start = 0
pipefail = False
testing = False
runners = {"pytest", "eslint", "jest", "vitest", "tsc", "ruff", "pylint", "golangci-lint"}
launchers = {"go", "cargo", "npm", "pnpm", "yarn", "make", "bun", "python", "python3", "npx", "uv"}
for i, op in enumerate(tokens):
    if op not in (";", "&&", "||", "|", "|&", "&", "\n"):
        continue
    words = tokens[start:i]
    if op == "&" and ((words and words[-1].endswith(">")) or (i+1 < len(tokens) and tokens[i+1].startswith(">"))):
        continue
    start = i + 1
    if words[:1] == ["set"] and "pipefail" in words:
        pipefail = any(re.fullmatch(r"-[a-zA-Z]*o", word) for word in words)
    offset = 0
    while offset < len(words) and re.match(r"[A-Za-z_][A-Za-z_0-9]*=", words[offset]):
        offset += 1
    if words[offset:offset+1] == ["timeout"]:
        offset += 2
    exe = os.path.basename(words[offset]) if offset < len(words) else ""
    testing |= exe in runners or (exe in launchers and bool(set(words) & (runners | {"test", "lint", "unittest"})))
    check = testing
    if op not in ("|", "|&"):
        testing = False
    if not check:
        continue
    after = tokens[start:start+3]
    if op in ("|", "|&") and not pipefail and after and after[0] in ("tail", "head", "grep", "tee"):
        note = "The pipe can hide a failed test or check. Turn on set -o pipefail and check the result."
    elif op in (";", "||") and (after[:2] == ["git", "push"] or after in (["gh","pr","merge"], ["glab","mr","merge"])):
        note = "This pushes or merges even if the check fails. Use &&, and confirm that the check passed first."
    else:
        continue
    print(json.dumps({"hookSpecificOutput":{"hookEventName":"PreToolUse","additionalContext":note}}))
    break
' <<<"$input" 2>/dev/null || :
exit 0
