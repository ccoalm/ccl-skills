#!/usr/bin/env bash
# Deliver the canonical task entry before sampling. The prompt is never classified
# or echoed. One structural check spots a prompt that is exactly one
# <task-notification> envelope, the turn the host starts itself to deliver a
# background completion: that turn keeps the skill-loading and unfinished-work
# boundary but not the routing list, which SessionStart already keeps in context.
SCRIPT_DIR="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
if ! command -v python3 >/dev/null 2>&1; then
  printf 'ccl-skills task-entry: python3 unavailable; task entry omitted\n' >&2
  printf '{}\n'
  exit 0
fi
# fd 3 carries the hook input; stdin is the heredoc program. A closed stdin reads
# as empty input, which keeps the entry.
if ! { : 3<&0; } 2>/dev/null; then exec 0</dev/null; fi
python3 - "$SCRIPT_DIR/../agent-context/session-start.md" 3<&0 <<'PY'
import json
import os
import subprocess
import sys

host_turn = claude_code = False
try:
    with os.fdopen(3, 'rb') as hook_input:
        raw = hook_input.read(1048577)
    payload = json.loads(raw) if len(raw) <= 1048576 else None
    prompt = payload.get('prompt') if isinstance(payload, dict) else None
    envelope = prompt.strip() if isinstance(prompt, str) else ''
    host_turn = (envelope.startswith('<task-notification>') and envelope.endswith('</task-notification>')
                 and envelope.count('<task-notification>') == 1 and envelope.count('</task-notification>') == 1)
    # Claude Code says what it cut from a tool result, so only a proven Claude Code
    # prompt drops the demand to split reads in advance. The variable alone is not
    # proof: a Codex started inside Claude Code inherits it, but its transcript is
    # not `projects/<directory>/<session id>.jsonl`.
    session, transcript = (payload.get(key) if isinstance(payload, dict) else None
                           for key in ('session_id', 'transcript_path'))
    if os.environ.get('CLAUDECODE') == '1' and isinstance(session, str) and isinstance(transcript, str):
        parts = transcript.split('/')
        claude_code = bool(session and len(parts) > 3 and parts[-3] == 'projects' and parts[-2]
                           and parts[-1] == session + '.jsonl')
except (OSError, ValueError, RecursionError):
    # Unreadable input keeps the full entry: trimming is only for a proven host turn.
    host_turn = claude_code = False

try:
    with open(sys.argv[1], 'rb') as stream:
        raw = stream.read(32769)
    if len(raw) > 32768:
        raise ValueError('oversized source')
    source = raw.decode('utf-8')
    opening = '<ccl-skills-routing priority="high">'
    start = '<!-- ccl:entry-routing:start -->'
    end = '<!-- ccl:entry-routing:end -->'
    if not source.startswith(opening) or source.count(start) != 1 or source.count(end) != 1:
        raise ValueError('invalid routing frame')
    if source.index(start) >= source.index(end):
        raise ValueError('invalid routing order')
    entry = source[len(opening):source.index(end) + len(end)].strip()
    boundary = ('Before task-specific investigation or substantive analysis, load the owning SKILL.md body. '
                + ('Load it with the Skill tool, and read on when a result carries a truncation notice; '
                   'a partial read is not a load. ' if claude_code else
                   'Read long skill bodies in bounded chunks until complete; a partial read is not a load. ') +
                'Verify the end of SKILL.md before proceeding. '
                'Wait for the skill read results before dependent investigation tools; do not batch these reads together. '
                'Discovery and required contract reads may come first; do not wait for a source edit. '
                'Apply skills already loaded in the current context without redundant reads. '
                'A trivial self-contained answer needs no workflow.\n\n'
                'When a user follows a diagnosis with a request for a remedy, carry an authorized fix through '
                'execution and verification. A brevity preference applies to replies. Respect advice-only scope. '
                'For an authorized implementation or repair, unrun, failed or inconclusive verification is unfinished work. '
                'Inspect failure evidence, research or change the approach, repair safely and rerun the relevant checks. '
                'A report alone does not complete it. Continue available authorized work; hand back only for a '
                'required user decision or unavailable authority/resource, stating the concrete blocker.\n\n')
    context = '<ccl-task-entry>\n' + (boundary.rstrip('\n') if host_turn else boundary + entry) + '\n</ccl-task-entry>'
    if len(context.encode('utf-8')) > 4096:
        raise ValueError('oversized entry')
    # The user's opt-out follows the entry, whose rules (like SessionStart's) say to keep going.
    try:
        off = subprocess.run([sys.executable, os.path.join(os.path.dirname(sys.argv[1]), '..', 'hooks', 'host-input.py'),
                              'auto-continue'], stdin=subprocess.DEVNULL, capture_output=True, timeout=2).stdout.strip() == b'off'
    except (OSError, subprocess.SubprocessError):
        off = False  # an unread setting keeps the default
    if off:
        context += (
            '\n<ccl-auto-continue setting="off">\n'
            'The user turned automatic continuation off (auto_continue: off in their handoff-style.md). This overrides '
            'every ccl-skills rule to go on to the next step by yourself. Finish what the user asked for, including its '
            'own fixes, tests and review. Then stop: report the result and name a further step, if any, on one '
            'proposed-next: line without starting it; start it only when the user says so. Unfinished or unverified '
            'requested work is still reported as unfinished.\n</ccl-auto-continue>')
    print(json.dumps({'hookSpecificOutput': {
        'hookEventName': 'UserPromptSubmit', 'additionalContext': context}}))
except (OSError, UnicodeError, ValueError):
    print('ccl-skills task-entry: canonical entry unavailable or invalid; task entry omitted', file=sys.stderr)
    print('{}')
PY
