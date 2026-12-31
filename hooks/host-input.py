#!/usr/bin/env python3
"""Normalize host hook inputs and transcript evidence, without executing tool text.

Codex shapes: openai/codex rust-v0.154.0 protocol/models.rs and
core/src/tools/context.rs. Code mode (an `exec` script wrapping tool calls) is
read only through its `event_msg` `item_completed` records and the output that
the model received, never the script text. Unsupported evidence remains unverifiable.
"""
import bisect
import contextlib
import fcntl
import hashlib
import html
import importlib.util
import json
import os
from pathlib import Path
import re
import unicodedata
import shlex
import stat
import subprocess
import sys
import tempfile
import time

# CCL host-input runtime: split
# Hook assets may be installed read-only. Do not write sibling import caches.
sys.dont_write_bytecode = True


def _load_sibling(directory, name):
    source = directory / name
    if source.is_symlink() or not source.is_file():
        raise ImportError(f'required host input module is not a regular sibling: {name}')
    spec = importlib.util.spec_from_file_location(source.stem, source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


try:
    _runtime = Path(__file__).resolve().parent
    _path_input = _load_sibling(_runtime, 'host_input_paths.py')
    _prose = _load_sibling(_runtime, 'host_input_prose.py')
    _records = _load_sibling(_runtime, 'host_input_records.py')

    absolute = _path_input.absolute
    bash_write_targets = _path_input.bash_write_targets
    candidate_paths = _path_input.candidate_paths
    command_directory = _path_input.command_directory
    paths = _path_input.paths

    announces_steps = _prose.announces_steps
    asks_permission = _prose.asks_permission
    declares_close = _prose.declares_close
    declares_action = _prose.declares_action
    handoff = _prose.handoff
    handoff_values = _prose.handoff_values
    hands_back = _prose.hands_back
    hands_decision = _prose.hands_decision
    prose_lines = _prose.prose_lines
    waits_on_user = _prose.waits_on_user
    DISPATCH_STEP = _prose.DISPATCH_STEP
    INLINE_CODE = _prose.INLINE_CODE
    LIST_ITEM = _prose.LIST_ITEM
    SESSION_DISPATCH = _prose.SESSION_DISPATCH

    codex_completed_item = _records.codex_completed_item
    codex_directory = _records.codex_directory
    codex_shell_command = _records.codex_shell_command
    compact_boundary = _records.compact_boundary
    midtask_message_id = _records.midtask_message_id
    restored_skills = _records.restored_skills
    successful_output = _records.successful_output
    track_midtask_replies = _records.track_midtask_replies
except (AttributeError, ImportError, OSError, RuntimeError, SyntaxError) as exc:
    # Shell callers already map a nonzero exit to their own fallback.
    if __name__ == '__main__':
        sys.exit(1)
    raise ImportError('host-input runtime could not be loaded') from exc


class TranscriptTruncated(ValueError):
    """The bounded scan could not establish complete transcript evidence."""


def text_content(content):
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ''
    return '\n'.join(item['text'] for item in content if isinstance(item, dict)
                     and item.get('type') in ('text', 'output_text')
                     and isinstance(item.get('text'), str))


def continuation_contract():
    # Optional in minimal vendored runtimes. Read the canonical rule instead of
    # duplicating its prose; a missing rule only disables this visibility signal.
    path = Path(__file__).resolve().parents[1] / 'skills/product-rd-workflow/SKILL.md'
    try:
        with path.open(encoding='utf-8') as stream:
            source = stream.read(128 * 1024)
    except OSError:
        return ''
    for paragraph in source.split('\n\n'):
        if paragraph.startswith('**Continuation-proposal output contract (session-wide for product delivery).**'):
            return ' '.join(paragraph.split())
    return ''


def visible_contract(content, contract):
    text = text_content(content)
    return bool(contract and 'Warning: truncated output' not in text
                and '<persisted-output>' not in text and contract in ' '.join(text.split()))


def transcript_lines(path):
    # Bound event count and total bytes. One entry may use the whole budget: a large
    # image is a normal entry, and its size says nothing about the rest of the record.
    remaining = 16 * 1024 * 1024
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError('transcript is not a regular file')
        if metadata.st_size > remaining:
            raise TranscriptTruncated()
        for _ in range(20000):
            line = stream.readline(remaining + 1)
            if not line:
                return
            if len(line) > remaining:
                raise TranscriptTruncated()
            remaining -= len(line)
            yield line.decode('utf-8', errors='replace')
        if stream.read(1):
            raise TranscriptTruncated()


def transcript_header(path):
    """The transcript's first record, or None when it is missing, blank, oversized or unreadable."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(descriptor, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return None
            line = stream.readline(1024 * 1024 + 1)
        if len(line) > 1024 * 1024 or not line.strip():
            return None
        event = json.loads(line)
    except Exception:  # includes RecursionError from a deeply nested header
        return None
    return event if isinstance(event, dict) else None


def codex_rollout(header):
    """Whether a transcript_header record opens a Codex rollout."""
    return header.get('type') == 'session_meta'


def headless_codex_session(header):
    """True for a `codex exec` rollout (a session_meta header with source `exec`), whose caller
    may keep only the last reply; False for another transcript; None when transcript_header found
    no header or its payload is malformed, so nothing proves the host interactive."""
    if header is None:
        return None
    if not codex_rollout(header):
        return False
    meta = header.get('payload')
    return meta.get('source') == 'exec' if isinstance(meta, dict) else None


def bounded_skill_source(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('skill source is not a regular file')
        raw = stream.read(128 * 1024 + 1)
    if len(raw) > 128 * 1024:
        raise ValueError('skill source exceeds its bounded limit')
    return raw


def skill_reads(name, args, cwd, sources):
    """Describe literal reads; compare output against bounded current file bytes.

    None means a recognizable but unsupported/unavailable skill read. An empty
    list is unrelated activity. No command is evaluated, including quoted text.
    """
    if name not in ('exec_command', 'shell_command') or not isinstance(args, dict):
        return []
    command = args.get('cmd' if name == 'exec_command' else 'command')
    if not isinstance(command, str) or 'SKILL.md' not in command:
        return []
    if re.search(r'[\n\r;$`|&<>*?{}]', command):
        return None
    try:
        words = shlex.split(command)
    except ValueError:
        return None
    first, last = 1, None
    if words and words[0] in ('cat', '/bin/cat', '/usr/bin/cat'):
        operands = words[1:]
        if operands and operands[0] == '--':
            operands = operands[1:]
    elif (len(words) == 4 and words[0] in ('sed', '/bin/sed', '/usr/bin/sed')
          and words[1] == '-n' and re.fullmatch(r'[1-9][0-9]{0,6},[1-9][0-9]{0,6}p', words[2])):
        first, last = map(int, words[2][:-1].split(','))
        operands = words[3:]
        if first > last:
            return None
    else:
        return None
    if not operands or len(operands) > 32 or any(p.startswith('-') for p in operands):
        return None
    workdir = args.get('workdir', cwd)
    if not isinstance(workdir, str):
        return None
    result = []
    for operand in operands:
        path = Path(absolute(operand, absolute(workdir, cwd)))
        if path.name != 'SKILL.md' or path.parent.parent.name != 'skills':
            return None
        if path not in sources:
            # At most 64 candidate sources; each candidate/canonical read is
            # capped at 128 KiB and never blocks on a FIFO.
            if len(sources) >= 64:
                return None
            try:
                raw = bounded_skill_source(path)
                # The helper's installed package is the authority, never cwd
                # or an environment-selected root. A same-named project file
                # proves this owner only if it is a byte-identical copy.
                canonical = Path(__file__).resolve().parents[1] / 'skills' / path.parent.name / 'SKILL.md'
                if path != canonical.resolve() and raw != bounded_skill_source(canonical):
                    return None
                source = raw.decode('utf-8')
                frontmatter = re.match(r'\A---\r?\n(.*?)\r?\n---\r?\n(.+)', source, re.S)
                if (not frontmatter or not frontmatter[2].strip() or not re.search(
                        r'^name:\s*' + re.escape(path.parent.name) + r'\s*$', frontmatter[1], re.M)):
                    return None
                # sed addresses LF-delimited lines; Unicode separators remain
                # literal body characters and must not shift chunk coverage.
                parts = source.split('\n')
                sources[path] = [part + '\n' for part in parts[:-1]]
                if parts[-1]:
                    sources[path].append(parts[-1])
            except (OSError, UnicodeError, ValueError):
                return None
        lines = sources[path]
        end = min(last or len(lines), len(lines))
        if first > end:
            return None
        result.append({'path': path, 'skill': 'ccl-skills:' + path.parent.name,
                       'first': first, 'last': end, 'total': len(lines),
                       'lines': lines})
    return result


class ReceivedSkills:
    """Installed skills of which the model has received every line since the last reset.

    Codex reads skills in loops, scripts and small slices, and a script often keeps what a
    command returned and prints only a part of it. So the command proves little: what counts
    is the text that reached the model. A slice may cut a line in two; it counts once both
    ends that arrived cover all of it.
    """
    MAX_ITEMS = 200000  # unpacked per context, so that JSON with a million items stays cheap

    def __init__(self):
        self.sources = self.skills = None
        self.reset()

    def reset(self):
        self.wanted, self.calls = None, set()

    def start(self, call_id):
        """Only the output of a call from this context counts, not a late one from before a reset."""
        if isinstance(call_id, str):
            self.calls.add(call_id)

    def _load(self):
        if self.sources is None:
            self.sources = {}
            for path in (Path(__file__).resolve().parents[1] / 'skills').glob('*/SKILL.md'):
                try:
                    source = bounded_skill_source(path).decode('utf-8')
                except (OSError, ValueError):
                    continue
                self.sources['ccl-skills:' + path.parent.name] = {line for line in source.split('\n') if line.strip()}
        self.skills = {}
        for skill, lines in self.sources.items():
            for line in lines:
                self.skills.setdefault(line, []).append(skill)
        # Sorted by their beginning and, reversed, by their end, to look up a piece of a cut line.
        self.edges = sorted(self.skills), sorted(line[::-1] for line in self.skills)

    def _texts(self, output):
        """The texts in a tool output; a result that was printed as JSON is unpacked.

        What follows the header of a command ("Output:") is a text of its own: it may begin
        with JSON or with the rest of a cut line.
        """
        pending = [output]
        while pending and self.items_left:
            self.items_left -= 1
            value = pending.pop()
            if isinstance(value, dict):
                pending.extend(value.values())
            elif isinstance(value, list):
                pending.extend(value)
            elif isinstance(value, str):
                header, mark, body = value.partition('\nOutput:\n')
                if mark:
                    yield header + mark
                    value = body
                try:
                    nested = json.loads(value) if value[:1] in ('{', '[') else None
                except (ValueError, RecursionError):
                    nested = None
                if nested:
                    pending.append(nested)
                else:
                    yield value

    def _cut_lines(self, first, last, single):
        """Lines that are complete now that a text began with `first` and ended with `last`."""
        for side, piece in enumerate((last, first[::-1])):
            # A short piece fits many lines, and many outputs may end in the same one.
            if not piece or (side, piece, single) in self.pieces:
                continue
            index = self.edges[side]
            at = bisect.bisect_left(index, piece)
            while at < len(index) and index[at].startswith(piece):
                self.pieces.add((side, piece, single))
                line = index[at][::-1] if side else index[at]
                at += 1
                ends = self.ends.setdefault(line, [0, 0])
                if side and single and line.startswith(first):
                    continue  # one piece is not both ends of a line; then it counts as the beginning
                ends[side] = max(ends[side], len(piece))
                if sum(ends) >= len(line):
                    yield line

    def add(self, call_id, output):
        """Take the output of one call; return the skills that it completes."""
        if not isinstance(call_id, str) or call_id not in self.calls:
            return []
        if self.skills is None:
            self._load()
        if self.wanted is None:
            self.wanted, self.ends, self.pieces = dict(self.skills), {}, set()
            self.items_left = self.MAX_ITEMS
            self.left = {skill: len(lines) for skill, lines in self.sources.items()}
        complete = []
        for text in self._texts(output):
            lines = text.split('\n')
            for line in (*lines, *self._cut_lines(lines[0], lines[-1], len(lines) == 1)):
                for skill in self.wanted.pop(line, ()):
                    self.left[skill] -= 1
                    if not self.left[skill]:
                        complete.append(skill)
        return complete


REMEDY_FOLLOWUP = re.compile(
    r'(?:(?:少说话|简短点|简洁点)[，,。 ]*)?(?:(?:怎么|如何)(?:优化解决|修复|解决|修)|直接修复)'
    r'|(?:please )?(?:fix (?:it|this)|how (?:do we|can we|to) fix (?:it|this))', re.I)
CAUSE_QUESTION = re.compile(r'^(?:为何|为什么|排查|诊断|why\b|diagnose\b|investigate\b)', re.I)


# Classify only direct operational prompts. A check reported as incomplete
# in a status answer does not by itself establish an implementation request.
REPAIR_REQUEST = re.compile(r'^(?:请|帮我)?(?:修复|修好|配置)|默认\s*(?:走|改用|切换到|设为)\s*\S'
                            r'|(?:缺陷|问题)不用改[吗么]|^(?:please )?(?:fix|configure|repair)\b', re.I)
READ_ONLY_QUESTION = re.compile(r'[?？]|哪里|哪个|什么|为何|是否|如何|怎么')
SCOPE_ONLY = re.compile(r'只(?:查|说|要|问|汇报|看)|先别|不要|别改|方案|状态|解释|'
                        r"\b(?:only|status|explain|plan|do not|don't)\b", re.I)
OPEN_CHECK = re.compile(r'(?:尚未|仍未|还没)(?:验证通过|跑通|解决)|'
                        r'\b(?:verification|validation|tests?) (?:is |are )?(?:still failing|'
                        r'still pending|inconclusive|not yet verified)\b', re.I)


PAST_CHECK = re.compile(r'修复前|修改前|^(?:此前|原先|之前)|\b(?:earlier|previously|before the fix)\b', re.I)
REMEDY_ADVICE = re.compile(r'^(?:建议|可以先|先.{1,64}[，,].{0,8}再|改(?!了).{1,64}[，,]加|'
                           r'(?:try|consider|you (?:can|could|should))\b)', re.I)


# Loading instructions through the Skill tool or a Read of a SKILL.md is not
# work. Shell commands always count: classifying what a command does was
# costly and wrong both ways, and a skill-only session that announces a step
# costs at most one bounded recheck.
def loads_instructions(name, args):
    return name == 'Skill' or (name == 'Read' and isinstance(args, dict)
                               and str(args.get('file_path', '')).endswith('SKILL.md'))


def summarize(lines, cwd, current=False, subagent=False):
    requested, completed, edited = set(), set(), set()
    restored = {}
    midtask, silent = {}, []
    pending = {}
    pending_reads, coverage, sources = {}, {}, {}
    pending_visibility = set()
    received = ReceivedSkills()
    contract = continuation_contract()
    contract_visible = False
    prior_handoff = False
    previous_investigation = remedy_due = False
    verifiable = current
    invalid = False
    unverifiable_reads = False
    ran_tools = False

    request_kind = worked_request = None

    def credit(reads, body):
        """Mark proven lines; False when the output is not exactly the bytes read."""
        expected = ''.join(''.join(read['lines'][read['first'] - 1:read['last']]) for read in reads)
        if body.rstrip('\n') != expected.rstrip('\n'):
            return False
        for read in reads:
            if read['path'] not in coverage:
                coverage[read['path']] = [bytearray(read['total']), 0]
            covered = coverage[read['path']]
            first, last = read['first'] - 1, read['last']
            covered[1] += last - first - covered[0][first:last].count(1)
            covered[0][first:last] = b'\x01' * (last - first)
            if covered[1] == read['total']:
                completed.add(read['skill'])
                # Codex has no Skill request; only a completed full read
                # is invocation evidence, including proven line chunks.
                requested.add(read['skill'])
        return True

    for line in lines:
        try:
            event = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(event, dict):
            continue
        if subagent:
            event.pop('isSidechain', None)
        if compact_boundary(event):
            # Completed audit evidence survives; pending requests and partial
            # coverage must never be joined across a native context reset.
            previous_investigation = remedy_due = False
            request_kind = worked_request = None
            pending.clear()
            pending_reads.clear()
            pending_visibility.clear()
            coverage.clear()
            received.reset()
            continue
        if current and event.get('isSidechain'):
            continue
        if current:
            # Kept apart from the loads: a whole-session audit has the original call, and
            # each reader of the current context decides what a restored text proves.
            restored.update(restored_skills(event))
        midtask_id = midtask_message_id(event)
        if midtask_id:
            midtask[midtask_id] = 0
        if event.get('type') == 'assistant' and not event.get('isSidechain'):
            track_midtask_replies(event, midtask, silent)
        if event.get('type') == 'turn_context':
            context = event.get('payload', {})
            if isinstance(context, dict) and isinstance(context.get('cwd'), str):
                cwd = context['cwd']
        if event.get('type') in ('assistant', 'user'):
            message = event.get('message', {})
            content = message.get('content', []) if isinstance(message, dict) else []
            if (event['type'] == 'assistant' and not event.get('isSidechain')
                    and isinstance(content, list)
                    and not any(isinstance(i, dict) and i.get('type') == 'tool_use' for i in content)):
                prior_handoff = prior_handoff or handoff(text_content(content))
            if not isinstance(content, list):
                continue
            for item in content:
                if not isinstance(item, dict):
                    continue
                if event['type'] == 'assistant' and item.get('type') == 'tool_use':
                    name, args = item.get('name'), item.get('input', {})
                    verifiable = True
                    # Loading instructions (the Skill tool or a SKILL.md read) is not work.
                    ran_tools = ran_tools or (not event.get('isSidechain')
                                              and not loads_instructions(name, args))
                    if not isinstance(name, str):
                        invalid = True
                    if isinstance(name, str) and isinstance(item.get('id'), str):
                        pending_visibility.add(item['id'])
                    if name == 'Skill':
                        skill = args.get('skill') if isinstance(args, dict) else None
                        if isinstance(skill, str) and skill:
                            requested.add(skill.lower())
                            if item.get('id'):
                                pending[item['id']] = [skill.lower()]
                        else:
                            invalid = True
                    if name in ('Edit', 'Write', 'MultiEdit', 'NotebookEdit'):
                        edited.update(paths({'tool_name': name, 'tool_input': args, 'cwd': cwd})['paths'])
                elif event['type'] == 'user' and item.get('type') == 'tool_result':
                    tool_id = item.get('tool_use_id')
                    if isinstance(tool_id, str) and tool_id in pending_visibility:
                        pending_visibility.remove(tool_id)
                        if not item.get('is_error'):
                            contract_visible = contract_visible or visible_contract(item.get('content'), contract)
                    skills = pending.pop(tool_id, []) if isinstance(tool_id, str) else []
                    if not item.get('is_error'):
                        completed.update(skills)
        native = event.get('payload') if event.get('type') == 'event_msg' else None
        if isinstance(native, dict):
            if native.get('type') == 'task_started':
                previous_investigation = worked_request == 'diagnosis'
                remedy_due = False
                request_kind = worked_request = None
            elif native.get('type') == 'item_completed':
                item = native.get('item')
                if isinstance(item, dict) and item.get('type') == 'UserMessage':
                    parts = item.get('content')
                    prompt = (text_content(parts).strip() if isinstance(parts, list) and len(parts) == 1
                              and isinstance(parts[0], dict) and parts[0].get('type') == 'text' else '')
                    remedy_due = previous_investigation and len(prompt) <= 100 and bool(
                        REMEDY_FOLLOWUP.fullmatch(prompt.rstrip('。.!?！？')))
                    request_kind = worked_request = None
                    if CAUSE_QUESTION.match(prompt):
                        request_kind = 'diagnosis'
                    elif (len(prompt) <= 250 and REPAIR_REQUEST.search(prompt)
                          and not SCOPE_ONLY.search(prompt) and not READ_ONLY_QUESTION.search(prompt)):
                        request_kind = 'repair'
                elif isinstance(item, dict) and item.get('type') == 'FileChange' and item.get('status') == 'completed':
                    remedy_due = False
                elif isinstance(item, dict) and item.get('type') in (
                        'CommandExecution', 'McpToolCall', 'Extension'):
                    # Code mode wraps calls in one script; only executed records count.
                    ran_tools = True
                    if remedy_due:
                        worked_request = 'remedy'
                    elif item.get('type') == 'CommandExecution' and item.get('status') == 'completed':
                        worked_request = request_kind
        finished = codex_completed_item(event)
        if finished is not None and finished.get('type') == 'FileChange':
            changes = finished.get('changes')
            for target, change in changes.items() if isinstance(changes, dict) else ():
                if not isinstance(change, dict):
                    continue
                for path in (target, change.get('move_path')):
                    if isinstance(path, str) and path and '\x00' not in path:
                        edited.update(candidate_paths(path, cwd))
        elif finished is not None and finished.get('type') == 'CommandExecution':
            verifiable = True
            argv, output = finished.get('command'), finished.get('aggregated_output')
            command = codex_shell_command(argv)
            succeeded = (finished.get('exit_code') == 0 and isinstance(output, str)
                         and 'Warning: truncated output' not in output)
            if command is None or (not succeeded and finished.get('exit_code') == 0):
                # Another argv shape, or a successful command whose output is
                # missing or truncated, cannot prove a skill read it names.
                unverifiable_reads = unverifiable_reads or 'SKILL.md' in json.dumps(argv)
            elif succeeded:
                contract_visible = contract_visible or visible_contract(output, contract)
                reads = skill_reads('exec_command', {
                    'cmd': command, 'workdir': codex_directory(finished.get('cwd'), cwd)}, cwd, sources)
                if reads is None:
                    unverifiable_reads = True
                elif reads and not credit(reads, output):
                    unverifiable_reads = True
        if event.get('type') != 'response_item' or not isinstance(event.get('payload'), dict):
            continue
        item = event['payload']
        kind, name = item.get('type'), item.get('name')
        if (kind == 'message' and item.get('role') == 'assistant'
                and item.get('phase') in (None, 'final_answer')):
            prior_handoff = prior_handoff or handoff(text_content(item.get('content')))
        if kind in ('function_call', 'custom_tool_call'):
            verifiable = True
            received.start(item.get('call_id'))
            # Code-mode `exec` scripts count through their executed records above.
            if kind == 'function_call':
                ran_tools = True
            if not isinstance(name, str):
                invalid = True
                continue
            if kind == 'custom_tool_call':
                args = {'command': item.get('input')}
            else:
                try:
                    args = json.loads(item.get('arguments', ''))
                except (ValueError, TypeError):
                    invalid = True
                    continue
            if name == 'apply_patch':
                edited.update(paths({'tool_name': name, 'tool_input': args, 'cwd': cwd})['paths'])
            if name in ('exec_command', 'shell_command') and isinstance(item.get('call_id'), str):
                pending_visibility.add(item['call_id'])
            reads = skill_reads(name, args, cwd, sources)
            if reads is None:
                unverifiable_reads = True
            elif reads and isinstance(item.get('call_id'), str):
                pending_reads[item['call_id']] = reads
        elif kind == 'function_call_output':
            call_id = item.get('call_id')
            if isinstance(call_id, str) and call_id in pending_visibility:
                pending_visibility.remove(call_id)
                if successful_output(item.get('output')):
                    body = item['output'].partition('\nOutput:\n')[2]
                    contract_visible = contract_visible or visible_contract(body, contract)
            reads = pending_reads.pop(call_id, []) if isinstance(call_id, str) else []
            if reads and successful_output(item.get('output')):
                unverifiable_reads = not credit(reads, item['output'].partition('\nOutput:\n')[2]) or unverifiable_reads
        if kind in ('function_call_output', 'custom_tool_call_output'):
            whole = received.add(item.get('call_id'), item.get('output'))
            completed.update(whole)
            requested.update(whole)  # as for a completed read: Codex has no Skill request
    return {'requested_skills': sorted(requested), 'completed_skills': sorted(completed),
            'restored_skills': restored,
            'edit_paths': sorted(edited), 'verifiable': verifiable and not invalid and not unverifiable_reads,
            'unverifiable_reads': unverifiable_reads, 'silent_midtask': silent,
            'prior_handoff': prior_handoff, 'continuation_contract_visible': contract_visible,
            'remedy_due': remedy_due, 'remedy_probed': worked_request == 'remedy',
            'checked_repair': worked_request == 'repair', 'ran_tools': ran_tools}


def transcript(path, cwd):
    """Whole-session audit; exceeding any leading scan limit is an error."""
    return summarize(transcript_lines(path), cwd)


def context_transcript(path, cwd, start_offset=0, subagent=False):
    """Current-context evidence from a bounded snapshot of a regular JSONL file.

    A supplied byte high-watermark excludes requests that started before actual
    PostCompact delivery, even before its native boundary record is flushed.
    An omitted prefix is safe only when a later native boundary is visible.
    Unknown/incomplete context discards evidence; IDs contain no transcript text.
    `subagent`: the file is a subagent's own record. Claude Code marks every entry in it as
    `isSidechain`; in a main session's record that mark means someone else's work.
    """
    unknown = {'requested_skills': [], 'completed_skills': [], 'edit_paths': [], 'silent_midtask': [],
               'restored_skills': {}, 'verifiable': False, 'context_complete': False, 'context_id': None,
               'unverifiable_reads': False, 'prior_handoff': False,
               'continuation_contract_visible': False}
    if type(start_offset) is not int or start_offset < 0:
        return unknown
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(descriptor, 'rb') as stream:
            metadata = os.fstat(stream.fileno())
            if not stat.S_ISREG(metadata.st_mode) or start_offset > metadata.st_size:
                return unknown
            end = metadata.st_size
            begin = max(start_offset, end - 16 * 1024 * 1024)
            partial = False
            if begin:
                stream.seek(begin - 1)
                partial = stream.read(1) != b'\n'
            stream.seek(begin)
            data = stream.read(end - begin)
            if len(data) != end - begin:
                return unknown
        omitted = begin > start_offset
        if partial:
            newline = data.find(b'\n')
            if newline < 0:
                return unknown
            begin += newline + 1
            data = data[newline + 1:]
        # rsplit bounds allocated records even for millions of tiny lines.
        records = data.rsplit(b'\n', 20001)
        if records and not records[-1]:
            records.pop()
        if len(records) > 20000:
            dropped = len(records) - 20000
            begin += sum(len(line) + 1 for line in records[:dropped])
            records = records[dropped:]
            omitted = True
        context_id = None if omitted else (f'offset:{start_offset}' if start_offset else 'start:0')
        selected = []
        complete = not omitted
        position = begin
        for raw in records:
            line_position = position
            position += len(raw) + 1
            try:
                line = raw.decode('utf-8')
                event = json.loads(line)
                if not isinstance(event, dict):
                    raise ValueError('unsupported record')
            except (ValueError, UnicodeError, RecursionError):
                complete = False
                continue
            if subagent:
                event.pop('isSidechain', None)
            if compact_boundary(event):
                context_id = f'native:{line_position}:' + hashlib.sha256(raw).hexdigest()[:16]
                selected.clear()
                complete = True
            else:
                selected.append(line)
        if not complete:
            return dict(unknown, context_id=context_id)
        summary = summarize(selected, cwd, current=True, subagent=subagent)
        summary.update(context_complete=True, context_id=context_id)
        return summary
    except (OSError, ValueError, TypeError, RecursionError):
        return unknown


def machine_artifact(text):
    try:
        json.loads(text)
        return True
    except ValueError:
        pass
    lines = text.strip().splitlines()
    match = re.match(r'^(`{3,}|~{3,})', lines[0]) if lines else None
    if not match:
        return False
    fence = match[1]
    for index, line in enumerate(lines[1:], 1):
        if re.fullmatch(re.escape(fence[0]) + '{' + str(len(fence)) + ',}', line.strip()):
            return index == len(lines) - 1
    return False


@contextlib.contextmanager
def _notice_lock(payload, turn=None, final=None):
    """Hold an exclusive actor-scoped lock across multi-lane Stop claims; yields a duplicate-message helper."""
    state = None
    lock_fd = None
    module = None
    stamp = None
    try:
        source = Path(__file__).resolve().with_name('skill-loading.py')
        spec = importlib.util.spec_from_file_location('ccl_stop_state', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        notice_actor = dict(payload)
        notice_actor.pop('agent_transcript_path', None)
        key, path = module.actor(notice_actor)
        info = module.regular_info(path)
        state = module.State(key)
        lock_fd = os.open('notice.lock', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600, dir_fd=state.fd)
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        stamp = [info.st_dev, info.st_ino] if turn is None else turn
    except Exception:
        state = None

    msg_hash = hashlib.sha256(final.encode('utf-8', 'surrogatepass')).hexdigest() if isinstance(final, str) else ''

    def mark_or_check(won):
        if state is None or module is None or not msg_hash:
            return False
        lane = 'stop-notice-delivery-recheck-msg'
        epoch = [stamp, msg_hash]
        if won:
            state.claim_attempt(lane, epoch)
            return False
        try:
            os.stat('attempt-' + module.digest([lane, epoch]), dir_fd=state.fd)
            return True
        except OSError:
            return False

    try:
        yield mark_or_check
    finally:
        if lock_fd is not None:
            try:
                os.close(lock_fd)
            except OSError:
                pass
        if state is not None:
            try:
                state.close()
            except OSError:
                pass


def claim_notice(payload, lane, epoch=None):
    """True on this lane's first attempt, False on a repeat, None when state is unavailable."""
    try:
        # Reuse the installed runtime's owned-directory/no-follow/atomic claim
        # protections. Minimal vendored runtimes may omit this optional helper.
        source = Path(__file__).resolve().with_name('skill-loading.py')
        spec = importlib.util.spec_from_file_location('ccl_stop_state', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        # Stop checks scan transcript_path even if subagent metadata also
        # carries a separate agent_transcript_path.
        notice_actor = dict(payload)
        notice_actor.pop('agent_transcript_path', None)
        key, path = module.actor(notice_actor)
        info = module.regular_info(path)
        state = module.State(key)
        try:
            stamp = [info.st_dev, info.st_ino] if epoch is None else epoch
            return bool(state.claim_attempt('stop-notice-' + lane, stamp))
        finally:
            state.close()
    except Exception:
        return None


def stop_notice(payload, lane, message):
    """Cap notice attempts only; these markers never establish verification."""
    # Missing identity, a broken optional helper or unsafe/unavailable state must
    # not invent success: the notice still shows. This only controls advisory output.
    if claim_notice(payload, lane) is False:
        return None
    return {'systemMessage': message}


# Claude Code reports `sdk-cli` for `claude -p` and an `sdk` entrypoint for the SDKs; interactive
# sessions report other values and are re-invoked when a background task finishes.
NON_INTERACTIVE_ENTRYPOINT = re.compile(r'sdk(?:-[a-z]+)?')


def claim_background_notice(payload, task_id):
    """True the first time this session stops with the task still running, False on a repeat,
    None when state is unavailable. Keyed by session, not transcript, which may not exist."""
    try:
        source = Path(__file__).resolve().with_name('skill-loading.py')
        spec = importlib.util.spec_from_file_location('ccl_stop_state', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        session = payload.get('session_id')
        if not isinstance(session, str) or not session or len(session) > 1024:
            return None
        state = module.State(module.digest([str(module.ROOT), session, 'headless-background']))
        try:
            return bool(state.claim_attempt('headless-background', [task_id]))
        finally:
            state.close()
    except Exception:
        return None


def headless_background(payload):
    """Block a stop once per background task still running in a session nothing re-invokes; the
    caller has already checked that the entrypoint is one (NON_INTERACTIVE_ENTRYPOINT).

    A headless session ends at the stop and the host stops its background tasks seconds later,
    so work waiting on their results is lost. Reads only the hook input, so it also works when
    session persistence is off and the transcript-reading hooks cannot run."""
    if not isinstance(payload, dict) or payload.get('hook_event_name') != 'Stop':
        return None
    tasks = payload.get('background_tasks')
    running = [task for task in tasks if isinstance(task, dict) and task.get('status') == 'running'
               and isinstance(task.get('id'), str) and 0 < len(task['id']) <= 128] if isinstance(tasks, list) else []
    fresh = []
    for task in running:
        claimed = claim_background_notice(payload, task['id'])
        # Without state a repeat cannot be told apart, so the host's own retry flag bounds it.
        if claimed or (claimed is None and payload.get('stop_hook_active') is False):
            fresh.append(task)
    if not fresh:
        return None
    def label(task):
        text = re.sub(r'\s+', ' ', str(task.get('description') or task.get('type') or 'task')).strip()
        return f'- {text[:100]} ({task["id"]})'
    listed = [label(task) for task in fresh[:5]] + ([f'- and {len(fresh) - 5} more'] if len(fresh) > 5 else [])
    return {'decision': 'block', 'reason': (
        'Background task check: this is a headless session. When you stop, the session ends and these '
        'background tasks are stopped within seconds, with no notification afterwards:\n' + '\n'.join(listed) +
        '\nIf the request still depends on one of them, wait for that task in the foreground: poll its output '
        'file, or the files it writes, in a bounded foreground loop until it has finished, then act on its '
        'result. Do not start it again; a second run would repeat its effects. If none is needed, stop it with '
        'TaskStop or say why it can be dropped. '
        'This check fires once per task.')}


def extraction_overflow(payload):
    path = payload.get('transcript_path')
    cwd = payload.get('cwd')
    current = context_transcript(path, cwd if isinstance(cwd, str) else os.getcwd())
    if any(skill in ('skill-extraction-workflow', 'ccl-skills:skill-extraction-workflow')
           for skill in (*current['requested_skills'], *current['restored_skills'])):
        # Positive current-context evidence also proves a session invocation.
        # Missing current evidence cannot prove a missing session invocation.
        return None
    return stop_notice(payload, 'extraction-overflow',
                       'Conversation history is too large for the skill workflow check. '
                       'The check is incomplete; this does not block your task.')


def project_edits(edit_paths, cwd):
    base = os.path.realpath(cwd) if isinstance(cwd, str) and cwd else None
    if not base or base == os.sep:
        return False
    return any(isinstance(path, str) and os.path.realpath(path).startswith(base + os.sep)
               for path in edit_paths)


# Owners whose deliverable is an outward operation (a release, rollout or
# environment change) rather than a file edit.
OPERATION_OWNERS = ('release-coordination', 'platform-release-engineering')


def _completed(summary, names):
    return any(skill in names or skill in tuple('ccl-skills:' + name for name in names)
               for skill in summary['completed_skills'])


def delivery_eligible(summary, cwd=None):
    # A failure or diagnosis goal carries its verified fix through branch push
    # and MR/PR, so a defect-diagnosis repair that changed the project is a
    # delivery even when no product-rd handoff was ever written. Operations
    # turns change no project file, so their owner load is the evidence.
    return (_completed(summary, ('product-rd-workflow',) + OPERATION_OWNERS)
            or summary['prior_handoff'] or summary['continuation_contract_visible']
            or (_completed(summary, ('defect-diagnosis',))
                and project_edits(summary['edit_paths'], cwd)))


LABEL_PREFIX = re.compile(r'(?:done|none|blocked:\s*reserved)\b\s*[—–-]*\s*', re.I)


COMMITMENT = re.compile(r'^(?:I(?:\'ll|’ll| will| am going to)|we(?:\'ll|’ll| will)|我(?:来|会|将|再|去))\s*\S', re.I)


def names_step(final):
    """The final names a step the agent can still run, in its prose or in a done/none/reserved label."""
    labels = [LABEL_PREFIX.sub('', value, count=1) for value in handoff_values(final) if LABEL_PREFIX.match(value)]
    return bool(announces_steps(final) or any(announces_steps(label) or COMMITMENT.match(label) for label in labels))


def decision_due(final, summary, cwd=None):
    """An unlabelled stop that hands work back after observable work."""
    worked = delivery_eligible(summary, cwd) or bool(summary['edit_paths'])
    # Hand-back requests also count after any completed skill load: operations
    # turns change no file. Permission questions keep the narrower evidence, so
    # a plain answer after a skill load stays quiet. Announced or recommended
    # steps also count after a tool call other than a skill load: merge, deploy,
    # acceptance and takeover sessions edit no file and load no delivery owner,
    # and their stops on "建议先…" or "我来做" were silent.
    # Answers to a short question about the work ("需要验收么", "is it pushed?") named a step
    # not done yet and stopped with no tool call in the turn, so announced, recommended and
    # handed-back steps no longer need work evidence: nothing running is not nothing to do.
    # Hand-backs ask the user for something, which is not a step the agent named for itself;
    # they keep the work evidence (any completed skill load or edit).
    # A choice handed back without a label counts after any tool call other than a skill load,
    # as an announced step does: the observed hand-backs followed a shell append (`echo >>`,
    # a code-mode script) that leaves edit_paths empty, and a skill load alone usually means the
    # question is the answer itself. Labelled stops keep their own checks.
    # A permission question phrased with alternatives ("Should I commit or leave it?") keeps the
    # permission question's evidence.
    chose = (hands_decision(final) and not handoff_values(final) and not asks_permission(final)
             and (worked or bool(summary.get('ran_tools'))))
    return bool((worked and asks_permission(final)) or chose or names_step(final)
                or (hands_back(final) and (worked or summary['completed_skills'])))


# The full recheck rules live in agent-context/stop-recheck.md: hosts show a Stop
# reason to the user verbatim, so the reminders carry only their own instruction
# and name the sections the agent reads before stopping again.
def rules_note(*sections):
    rules = Path(__file__).resolve().parents[1] / 'agent-context' / 'stop-recheck.md'
    return (' Before you stop again, read ' + ', '.join('§' + section for section in sections) + ' in `' +
            str(rules) + '` unless they are already in this context.')


# One localized label the user may write instead of `proposed-next:`. It starts with a
# letter and holds only letters, combining marks, digits, spaces, dots and hyphens, so it
# cannot open Markdown (a fence, quote or list) or swallow a neighbor label.
def valid_alias(value):
    if not 0 < len(value) <= 24 or value.casefold() == 'proposed-next':
        return False
    kinds = [unicodedata.category(char)[0] for char in value]
    return (kinds[0] == 'L' and value[-1] not in ' .-'
            and all(kind in 'LMN' or char in ' .-' for kind, char in zip(kinds, value)))


def handoff_style_config():
    """(path, alias) of the user's handoff style file; see read_style_file."""
    return read_style_file()[:2]


def auto_continue():
    """False when the user's style file sets `auto_continue: off` (or false / no): no reminder then
    pushes the agent on to a further step. Anything else, unreadable files included, keeps it on."""
    return read_style_file()[2]


# Printed for task-entry.sh and session-start.sh; empty while automatic continuation is on.
AUTO_CONTINUE_OFF = (
    '<ccl-auto-continue setting="off">\n'
    'The user turned automatic continuation off (auto_continue: off in their handoff-style.md). This overrides '
    'every ccl-skills rule to go on to the next step by yourself. Finish what the user asked for, including its '
    'own fixes, tests and review. Then stop: report the result and name a further step, if any, on one '
    'proposed-next: line without starting it; start it only when the user says so. Unfinished or unverified '
    'requested work is still reported as unfinished. This notice lapses once that file no longer says off.\n</ccl-auto-continue>')


def read_style_file():
    """(path, alias, auto_continue) from ${XDG_CONFIG_HOME:-~/.config}/ccl-skills/handoff-style.md.

    The file is the user's own instruction text; only its path is ever reported.
    The read is bounded to 32 KiB of UTF-8 from a regular file, and any failure
    means the default style, no alias and auto_continue on. A file with an empty body keeps the
    default style but still supplies its frontmatter keys."""
    base = os.environ.get('XDG_CONFIG_HOME', '')
    if not os.path.isabs(base):
        home = os.environ.get('HOME', '')
        if not os.path.isabs(home):
            return None, None, True
        base = os.path.join(home, '.config')
    path = Path(base) / 'ccl-skills' / 'handoff-style.md'
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(descriptor, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return None, None, True
            raw = stream.read(32 * 1024 + 1)
        if len(raw) > 32 * 1024:
            return None, None, True
        text = raw.decode('utf-8')
    except (OSError, UnicodeError, ValueError):
        return None, None, True
    body, alias, proceed = text, None, True
    lines = text.splitlines(keepends=True)
    close = next((i for i, line in enumerate(lines[1:], 1) if line.rstrip() == '---'), None)
    front = lines and lines[0].rstrip('\r\n') == '---' and close is not None
    if front:
        body = ''.join(lines[close + 1:])

        def setting(key):
            keys = (re.match(key + r'[ \t]*:', line) for line in lines[1:close])
            return next((alias_scalar(line.rstrip('\r\n')[key.end():])
                         for line, key in zip(lines[1:close], keys) if key), '')

        value = setting(r'[ \t]*proposed_next_alias')
        if valid_alias(value):
            alias = value
        # Top level only: an indented line can be a sample inside another value.
        proceed = setting('auto_continue').casefold() not in ('off', 'false', 'no')
    return (path if body.strip() else None), alias, proceed


def alias_scalar(raw):
    """A YAML scalar written on one line: one pair of quotes or a bare value, with an optional
    ` #` comment. String operations only, so a long line costs linear time."""
    raw = raw.strip()
    if raw[:1] in ('"', "'"):
        end = raw.find(raw[0], 1)
        rest = raw[end + 1:].strip() if end > 0 else '#'
        return raw[1:end] if end > 0 and (not rest or rest.startswith('#')) else ''
    for marker in (' #', '\t#'):
        if marker in raw:
            raw = raw[:raw.index(marker)]
    return raw.strip()


def localize_label(text, alias):
    """Read the user's alias as `proposed-next:` in the current final message only; earlier
    transcript messages keep the ASCII label, so a new alias never reclassifies history."""
    if not alias or not isinstance(text, str):
        return text
    # Lines split as the handoff parser splits them (str.splitlines), so every boundary it sees counts.
    # Canonically equivalent spellings (a precomposed or decomposed accent) are the same label.
    label = re.compile(r'^(\s*(?:[-*] )?(?:\*\*)?`?)' + re.escape(unicodedata.normalize('NFC', alias)) + r'[:：]')

    def rewrite(line):
        # Match on the normalized line, but replace only the label: the text after it (a quoted
        # reservation, say) keeps its own bytes, so it still matches the user's words verbatim.
        # The prefix before the alias is whitespace, list or emphasis markup, and an alias holds no
        # colon, so the label ends at the first colon after that prefix (one linear scan).
        found = label.match(unicodedata.normalize('NFC', line))
        if not found:
            return line
        start = len(found.group(1))
        end = min((i for i in (line.find(':', start), line.find('：', start)) if i >= 0), default=-1) + 1
        if end and unicodedata.normalize('NFC', line[:end]) == found.group(0):
            return found.group(1) + 'proposed-next:' + line[end:]
        return line
    return ''.join(rewrite(line) for line in text.splitlines(keepends=True))


STYLE_BULLET = '- **Handoff style'


def policy_style_lines(policy):
    """(first, last) 1-based lines of the installed Handoff style bullet, or None.

    session-policy.md has no section headings: the style is one top-level bullet plus its
    indented sub-items, so a heading-range read of "§Handoff style" returns nothing. The read is
    bounded to 256 KiB and any failure means no line numbers."""
    try:
        descriptor = os.open(policy, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(descriptor, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return None
            raw = stream.read(256 * 1024 + 1)
        if len(raw) > 256 * 1024:
            return None
        lines = raw.decode('utf-8').splitlines()
    except (OSError, UnicodeError, ValueError):
        return None
    first = next((i for i, line in enumerate(lines) if line.startswith(STYLE_BULLET)), None)
    if first is None:
        return None
    last = next((i for i in range(first + 1, len(lines)) if lines[i].startswith('- **')), len(lines))
    return first + 1, last


# How to write the message, said in the reminder itself: agents rarely open the file that holds the
# style. This wording was measured on real sessions against the reminder without it and against a
# second wording; a new wording needs a new comparison. The titles restate the default style.
MESSAGE_TITLES = (
    ' Write the message for the person: the title of each item says in one sentence what the task is and what it is '
    'for, so that someone who did not follow this session understands it from the title alone. When you mention a '
    'number or code name such as "item 7", say on the spot what it changed and which problem it solves. Give the '
    'conclusion, the status and the key numbers.')
MESSAGE_KEEPS = (
    ' Keep from the draft every open decision, failure, untested part and risk, and its proposed-next: line; never '
    'say that nothing is needed while something is open, and state nothing the session does not show.')


def message_rule(own_style):
    """The user's own style file replaces the default style, titles included, but not what to keep."""
    return ('' if own_style else MESSAGE_TITLES) + MESSAGE_KEEPS


def with_message_rule(result):
    """A reminder without the style pointer is followed by a message to the user as well."""
    if MESSAGE_KEEPS in result['reason']:
        return result
    return dict(result, reason=result['reason'] + message_rule(handoff_style_config()[0]))


def style_note(lead='If the hand-back stands'):
    """Where the handoff style lives (the user's file, or the installed policy bullet), then the message rule."""
    path = handoff_style_config()[0]
    policy = Path(__file__).resolve().parents[1] / 'agent-context' / 'session-policy.md'
    span = None if path else policy_style_lines(policy)
    where = str(path) if path else (
        str(policy) + (' lines %d-%d' % span if span else '') + ' ("' + STYLE_BULLET + '")')
    return (' ' + lead + ', use the handoff style, in your reply language: read ' + where +
            ' if not in context, and put everything needed to decide in one message.' + message_rule(path))


# The default handoff style names its sections; a hand-back that skips them leaves the user
# scrolling back for progress and MR/PR state. Detection reads only the final message.
# A section counts only as a heading line: optional #, bold markers, then the title.
SECTION_LEAD = r'^[ \t]*(?:#+[ \t]*)?(?:\*\*[ \t]*)?'
# A bare [A]/[B] is an option label, not a section: the ASCII form needs its title.
PROGRESS_SECTION = re.compile(SECTION_LEAD + r'(?:【A】|(?:\[A\][ \t]*)?(?:当前进展|Progress\b))', re.M | re.I)
MR_SECTION = re.compile(SECTION_LEAD + r'(?:【B】|(?:\[B\][ \t]*)?(?:(?:MR/PR|MR|PR)\s*摘要|'
                        r'(?:MR/PR|MR|PR|Pull request|Merge request) summary\b))', re.M | re.I)
# A fenced block shows text, such as the template itself; its headings are not the message's.
# Scanned line-by-line so long unclosed runs of ` or ~ stay O(N) inside the Stop timeout
# and CRLF fence closers work the same as LF ones.
FENCE_OPEN = re.compile(r'^[ \t]*(`{3,}|~{3,})')
MR_MENTION = re.compile(r'(?<![A-Za-z0-9_])(?:PR|MR)\s*[#!]\s*\d+|\bpull/\d+|\bmerge_requests/\d+')
SECTION_TEMPLATE = (
    ': 【A】Progress (title: task, purpose); 【B】MR/PR summary if any; 【C】Open issues; '
    '【D】Your decision (options, costs, best first); numbered')


SECTIONS_LACK = 'This hand-back lacks'
FAULTS_LEAD = 'It uses'


def _strip_fences(text):
    out, fence = [], None
    for line in text.splitlines(keepends=True):
        body = line.lstrip(' \t').rstrip('\r\n')
        if fence is None:
            match = FENCE_OPEN.match(line)
            if match and (match.group(1)[0] == '~' or '`' not in body[len(match.group(1)):]):
                fence = match.group(1)
                continue
            out.append(line)
        else:
            trimmed = body.rstrip(' \t')
            if len(trimmed) >= len(fence) and set(trimmed) == {fence[0]}:
                fence = None
    return ''.join(out)


def missing_sections(final):
    """Default-style sections a hand-back lacks; none when the user's own style file replaces it."""
    if not isinstance(final, str) or handoff_style_config()[0]:
        return []
    no_fences = _strip_fences(final)
    text = blank_code_spans(no_fences)
    missing = [] if PROGRESS_SECTION.search(text) else ['【A】']
    if MR_MENTION.search(no_fences) and not MR_SECTION.search(text):
        missing.append('【B】')
    return missing


# The default style writes no tables and no bold headings; a hand-back that keeps them still reads
# as a report the user has to scan, even when a progress heading is present.
TABLE_CELL = re.compile(r'[ \t]*:?-+:?[ \t]*')


def _table_delimiter(line):
    """A Markdown table delimiter row (| --- | :-: |, or --- | --- without outer pipes)."""
    body = line.strip()
    if '|' not in body or '-' not in body:
        return False
    cells = body.strip('|').split('|')
    return all(TABLE_CELL.fullmatch(cell) for cell in cells) and (len(cells) > 1 or body.startswith('|'))


def blank_code_spans(text):
    """Replace one-line code spans with a space, in linear time per line.

    A run of N backticks opens a span that the next run of exactly N backticks on the same line
    closes; an opener with no closer stays literal text. Each run is visited once, and a closer is
    found through a per-length index, so unmatched openers never rescan the rest of the line."""
    out = []
    for line in text.splitlines(keepends=True):
        if '`' not in line:
            out.append(line)
            continue
        runs = [(m.start(), m.end()) for m in re.finditer(r'`+', line)]
        by_length = {}
        for index, (start, end) in enumerate(runs):
            by_length.setdefault(end - start, []).append(index)
        cursor = {length: 0 for length in by_length}
        pieces, last, index = [], 0, 0
        while index < len(runs):
            start, end = runs[index]
            same = by_length[end - start]
            position = cursor[end - start]
            while position < len(same) and same[position] <= index:
                position += 1
            cursor[end - start] = position
            if position < len(same):
                close = runs[same[position]]
                pieces.append(line[last:start] + ' ')
                last, index = close[1], same[position] + 1
            else:
                index += 1
        out.append(''.join(pieces) + line[last:])
    return ''.join(out)


def _bold_heading(line):
    """A whole line set in bold (** or __), after optional # marks, with at most a colon after it.
    Closing # marks count only after whitespace, as in an ATX heading. String operations only."""
    body = _unquote(line).strip().lstrip('#').strip()
    trimmed = body.rstrip('#')
    if trimmed != body and trimmed[-1:] in (' ', '\t'):
        body = trimmed.strip()
    for mark in ('**', '__'):
        if body.startswith(mark):
            end = body.find(mark, 2)
            if end > 2 and mark[0] not in body[2:end] and body[end + 2:].strip() in ('', ':', '：'):
                return True
    return False


def _unquote(line):
    """The line without its blockquote markers (one optional space after each `>`)."""
    index = len(line) - len(line.lstrip(' \t'))
    if line[index:index + 1] != '>':
        return line
    while line[index:index + 1] == '>':
        index += 1
        if line[index:index + 1] in (' ', '\t'):
            index += 1
    return line[index:]


def format_faults(final):
    """Default-style format faults outside fenced code: Markdown tables (a delimiter row under a
    line with a pipe) and whole-line bold headings, section headings included (the style titles
    sections with 【A】 labels, not bold). Indentation is not parsed: an indented example can be
    named, which costs at most the turn's one format reminder."""
    if not isinstance(final, str) or handoff_style_config()[0]:
        return []
    lines = _strip_fences(final).splitlines()
    cells = [_unquote(blank_code_spans(line)) for line in lines]
    faults = []
    if any(_table_delimiter(line) and '|' in prev for prev, line in zip([''] + cells, cells)):
        faults.append('tables')
    # Bold is judged on the line as written: a code span after a bold word leaves text after it.
    if any(_bold_heading(line) for line in lines):
        faults.append('bold headings')
    return faults


def hands_back_to_user(final, values):
    """A stop that hands a wait, a permission question, a request or an unlabelled choice to the
    user; announcing work the agent will run itself is not one."""
    return bool(waits_on_user(values) or asks_permission(final) or hands_back(final)
                or (not values and hands_decision(final)))


def format_gaps(final, values):
    """(missing sections, format faults) a hand-back owes. Missing sections follow the hand-back
    test; format faults count only for a stop whose own proposed-next: line hands a wait back,
    because the prose test can read a table cell or a quoted example as a request."""
    missing, faults = missing_sections(final), format_faults(final)
    owes_sections = bool(missing) and hands_back_to_user(final, values)
    owes_format = bool(faults) and waits_on_user(values)
    return (missing if owes_sections else []), (faults if owes_format else [])


def sections_note(final, values=None, language=True):
    if not isinstance(final, str):
        return ''
    missing, faults = format_gaps(final, handoff_values(final) if values is None else values)
    fault_note = (' ' + FAULTS_LEAD + ' ' + ' and '.join(faults) +
                  '; keep only if the user asked.') if faults else ''
    if not missing:
        # The sections are there: name the faults alone, which keeps every reminder short.
        return fault_note
    return (' ' + SECTIONS_LACK + ' ' + ' and '.join(missing) + '.' + fault_note +
            (' Sections, in your reply language' if language else ' Sections') + SECTION_TEMPLATE +
            ('.' if faults else ', no tables or bold headings.'))


def sections_due(payload):
    """The final hand-back and user turn when it owes the default sections; None otherwise."""
    final = payload.get('last_assistant_message')
    if not isinstance(final, str) or not final.strip() or machine_artifact(final):
        return None
    values = handoff_values(final)
    if (handoff(final, actionable_only=True) or any(declares_close(value) for value in values)
            or awaits_named_task(payload, final, values)):
        return None
    # A proven reserved wait still hands the decision to the user, so it owes the sections too.
    if format_gaps(final, values) == ([], []):
        return None
    turn = stop_turn(payload)
    return None if turn is None else (final, turn)


def sections_reminder(payload):
    """One block per user turn for a hand-back that lacks the default sections when no other
    reminder of this hook blocks the stop (the turn's recheck is spent, or this is a re-stop).
    Never after the re-stop check, which already told the model the next stop ends the turn."""
    try:
        path = payload.get('transcript_path')
        if isinstance(path, str) and path and restop_state(path) == 'capped':
            return None
        due = sections_due(payload)
        if due is None:
            return None
        with _notice_lock(payload, due[1]):
            if claim_notice(payload, 'handoff-sections', due[1]) is not True:
                return None
        return {'decision': 'block', 'reason': (
            'Handoff format check: this stop hands a decision or wait back to the user.' + sections_note(due[0]) +
            ' Rewrite the message in that format, keeping its content and proposed-next: line. '
            'This reminder supplies no new goal or authorization.')}
    except Exception:  # advisory: a failed check never blocks
        return None


def restop_with_sections(payload):
    """The re-stop check, carrying the missing-section note when that stop owes it: the re-stop is
    the turn's last block, so the format request rides on it instead of following it."""
    restopped = restop_reminder(payload)
    if not restopped:
        return restopped
    try:
        due = sections_due(payload)
        if due is not None and claim_notice(payload, 'handoff-sections', due[1]) is True:
            restopped = dict(restopped, reason=restopped['reason'] + sections_note(due[0]))
    except Exception:  # advisory: the re-stop check stands without the note
        pass
    return restopped


# Observed: a hand-back that already had its sections drew the decision recheck, and the request
# for everything in one message made the agent repeat the whole message. The offer needs a stop
# that hands back to the user with no format gap and no step it names (the same detectors that
# decide the recheck), and a host whose user sees earlier replies. Whether the hand-back stands is
# still the rules' call, and other reminders keep their own demands. The stop that delivers it
# claims the turn's section check, so the short reply is not blocked for lacking the sections its
# predecessor has.
CONFIRM_NOTE = (' If it stands and your last message already holds it, do not repeat that message: say in '
                'one line what changed, then give the proposed-next: line in a §Blockers proof form.')


CONFIRM_MAX_BYTES = 64 * 1024


def decision_recheck(final=None, values=(), offer=True):
    """One bounded recheck (host stop_hook_active) for stops that hand work back to the user.

    It names the rules sections first, then where the handoff style lives: the detectors miss many
    hand-backs (a question after a named step reads as the step), and an announced-step stop only
    gets a sentence it can skip. The rules decide whether the hand-back stands, so they come before
    the style that says how to write it. The real blockers live in the rules sections; it grants no
    authority."""
    # The style pointer just before it already asks for the reply language.
    sec_note = sections_note(final, values, language=False)
    # A hand-back too long to restate is not one to confirm, and the step scan below costs time.
    confirm = bool(offer and isinstance(final, str) and len(final.encode('utf-8', 'replace')) <= CONFIRM_MAX_BYTES
                   and not sec_note
                   and hands_back_to_user(final, values)
                   and not names_step(final)
                   # A headless caller may keep only the last reply, which must then hold everything.
                   and not NON_INTERACTIVE_ENTRYPOINT.fullmatch(os.environ.get('CLAUDE_CODE_ENTRYPOINT', '')))
    return {'decision': 'block', '_sections_note': sec_note, '_confirm': confirm, 'reason': (
        'Decision recheck: this stop hands a decision, confirmation or wait back to the user.' +
        rules_note('Decision', 'Blockers', 'Scope limits', 'Status-only requests') + style_note() +
        (CONFIRM_NOTE if confirm else '') + sec_note + ' This reminder supplies no new goal or authorization.')}


def running_tasks(payload):
    """(count, display ids) of the Stop input's running background tasks. Only ids made of
    plain identifier characters are shown; descriptions never enter a reminder."""
    tasks = payload.get('background_tasks')
    running = [task for task in tasks if isinstance(task, dict) and task.get('status') == 'running'] \
        if isinstance(tasks, list) else []
    ids = [task['id'] for task in running
           if isinstance(task.get('id'), str) and re.fullmatch(r'[A-Za-z0-9_.:-]{1,64}', task['id'])]
    return len(running), ids


def running_note(payload):
    count, ids = running_tasks(payload)
    if not count:
        return ''
    shown = ', '.join(ids[:5]) if ids else 'ids not shown'
    return f'{count} background task(s) still running ({shown}{", …" if len(ids) > 5 else ""})'


# Observed: while a session waited for a review or CI it had started, it was pushed to continue or
# recheck eleven times in one evening, and each push cost another report of the same state. The
# short ending must not cost the user a question: told to name none, agents dropped it from their last
# message. The agent judges what is open, because the detectors miss requests such as "say merge".
WAIT_NOTE = (' If that step only waits on a running background task ({ids}), do not report again: name its id in the '
             'proposed-next: line, name no other next step, and stop; you are resumed when it ends. The exception is a '
             'question: if your draft asks the user for a decision, an approval or anything else, repeat every open '
             'question in full above that line, because the user may read only this last message: what it is about, '
             'its options, your recommendation and what the user must know to decide. Leave the rest of the report '
             'out; it stands in your message above.')


def resumable_ids(payload):
    """Running background tasks whose end resumes this session; a headless host stops them instead."""
    if NON_INTERACTIVE_ENTRYPOINT.fullmatch(os.environ.get('CLAUDE_CODE_ENTRYPOINT', '')):
        return []
    return running_tasks(payload)[1]


def awaits_named_task(payload, final, values):
    """The one handoff line names a background task the host reports as running, and the message asks
    the user nothing. The stop is then a pause, not an end: the checks apply again once the task
    finishes. An unnamed task, such as a server left running, excuses nothing."""
    if len(values) != 1 or declares_close(values[0]) or re.match('blocked:', values[0], re.I):
        return False  # a claimed blocker still owes its proof
    if not any(re.search(r'(?<![\w.:-])' + re.escape(task) + r'(?![\w-]|[.:]\w)', values[0], re.A)
               for task in resumable_ids(payload)):
        return False
    own = '\n'.join(_prose.QUOTED.sub('。', line) for line in final.split('\n'))
    return not (re.search('[?？]', own + values[0]) or asks_permission(own) or hands_back(own)
                or hands_back(values[0]) or names_step(final))


def session_close_recheck(payload, final, values):
    """`proposed-next: done — <evidence>` also closes the session: every task finished, no decision
    pending, nothing running. Returns (reason, waits) when the same stop contradicts that by a
    structural signal or an existing detector, else None. It runs after the other rechecks and joins
    whichever of them fires, so a close never replaces one. It adds no prose heuristics of its own."""
    if not any(declares_close(value) for value in values):
        return None
    conflicts = []
    if len(values) > 1:
        conflicts.append('it is not the only proposed-next: line (an action, blocker, status or repeated close)')
    # Quotations are someone else's words (an old checklist), not the agent's own hand-back.
    own = '\n'.join(_prose.QUOTED.sub('。', line) for line in final.split('\n'))
    waits = bool(waits_on_user(values) or asks_permission(own) or hands_back(own))
    if waits:
        conflicts.append('the message still asks, hands back or waits on the user')
    if names_step(final):
        conflicts.append('the message names a step still to run (unless the request is advice- or report-only)')
    running = running_note(payload)
    if running:
        conflicts.append(running)
    if not conflicts:
        return None
    return ('Session close recheck: this stop declares proposed-next: done — (every task finished, no '
            'decision pending, nothing running), but ' + '; '.join(conflicts) + ', so that close is not true '
            'yet: do not repeat it until this is resolved.'), waits


# Reader-facing documents edited in a session owe the tighten-doc closeout
# readback (the routing rule says so), yet it was skipped in 26 of 29 observed
# sessions. Agent-facing files are excluded: skill bodies, contracts, memory
# and scratch or temporary paths.
READER_DOC_SUFFIXES = ('.md', '.mdx', '.rst')
AGENT_DOC_NAMES = {'skill.md', 'agents.md', 'claude.md', 'memory.md'}
AGENT_DOC_DIRS = {'memory', '.claude', '.codex', '.git', 'node_modules', 'skills', 'agent-context',
                  'scratchpad'}


def _is_agent_scratch_doc(parts):
    """True for Antigravity per-conversation scratch paths (`.../brain/<id>/scratch/...`),
    keeping user-facing artifacts (`.../brain/<id>/walkthrough.md`) in reader_docs."""
    lowered = [p.lower() for p in parts[:-1]]
    return any(
        seg == 'brain' and idx + 2 < len(lowered) and bool(lowered[idx + 1]) and lowered[idx + 2] == 'scratch'
        for idx, seg in enumerate(lowered)
    )


def reader_docs(edit_paths, cwd):
    base = os.path.realpath(cwd) if isinstance(cwd, str) and cwd else None
    temp_roots = tuple(os.path.realpath(root) + os.sep
                       for root in {tempfile.gettempdir(), '/tmp', '/private/tmp', '/var/folders'})
    found = []
    for path in edit_paths:
        if not isinstance(path, str) or not path.lower().endswith(READER_DOC_SUFFIXES):
            continue
        real = os.path.realpath(path)
        if base and (real == base or real.startswith(base + os.sep)):
            parts = os.path.relpath(real, base).split(os.sep)
        elif real.startswith(temp_roots):
            continue
        else:
            parts = real.split(os.sep)
        if (parts[-1].lower() in AGENT_DOC_NAMES
                or any(p.lower() in AGENT_DOC_DIRS for p in parts[:-1])
                or _is_agent_scratch_doc(parts)):
            continue
        found.append(real)
    return found


def stop_summary(payload):
    """Session evidence for the optional closeout notes, or None when unreadable."""
    path, cwd = payload.get('transcript_path'), payload.get('cwd')
    if not isinstance(path, str) or not path:
        return None
    cwd = cwd if isinstance(cwd, str) else os.getcwd()
    try:
        return transcript(path, cwd)
    except TranscriptTruncated:
        return context_transcript(path, cwd)
    except (OSError, ValueError):
        return None


def doc_closeout_note(payload, summary):
    if summary is None:
        return ''
    cwd = payload.get('cwd')
    cwd = cwd if isinstance(cwd, str) else os.getcwd()
    if any(skill.split(':')[-1] == 'tighten-doc'
           for skill in (*summary['completed_skills'], *summary['restored_skills'])):
        return ''
    docs = reader_docs(summary['edit_paths'], cwd)
    if not docs:
        return ''
    names = ', '.join(sorted({os.path.basename(doc) for doc in docs})[:5])
    return ('Document closeout: this session edited reader-facing documents ({}) without loading '
            'tighten-doc. Load it and run its closeout readback on those documents before finishing; '
            'the substance stays as the owning skill decided.'.format(names))


# The closeout rule says to check every requested item, and agents walk the list
# they are tracking. A message absorbed mid-turn has no slot on that list, and a
# generic recheck only re-reads the list. So this names the messages as the thing
# to walk. It counts them and never classifies their wording: a phrasing test on
# this hook has repeatedly failed, and only the agent can read what was meant.
MIDTASK_NOTE = (
    'Later-message recheck: {} message(s) from the user arrived while you were working, and you carried '
    'on without replying. Check every later user message against what you delivered, however casually it was phrased. If it '
    'names something to produce or change, it is a request: do it now if it is in scope; otherwise say '
    'in one line that it is not done and why, or where you handed it off. "X can be a reference, '
    'especially Y" may ask for your own Y or only point at material. If you cannot tell, or you used it '
    'only as material, say in one line how you read it, so the user can correct that; do not absorb it '
    'silently. Answered questions, '
    'used authorizations, status checks and small talk need nothing: leave them and finished items out '
    'of your report. If nothing is open, say nothing about this recheck, not even that nothing is open.')


def recent_transcript(path, cwd):
    """Tail evidence for a transcript past the full-scan limits, or None with no message in it.

    The longest sessions need this check most. Unlike the audits above it can use
    a partial view: a message before the tail was normally checked while the file
    was smaller. One stretch longer than the tail would lose its message; the
    longest seen in real sessions was 9.6 MB.
    """
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode):
            return None
        begin = max(0, metadata.st_size - 16 * 1024 * 1024)
        stream.seek(begin)
        data = stream.read()
    if b'"queued_command"' not in data:
        return None
    if begin:
        data = data.partition(b'\n')[2]
    lines = data.rsplit(b'\n', 20001)[-20000:]
    return summarize((raw.decode('utf-8', errors='replace') for raw in lines), cwd)


def midtask_note(payload, summary):
    """One recheck per newest unanswered message, so a later one can fire it again."""
    tail_only = summary is None or summary.get('context_complete') is False
    if tail_only:
        path, cwd = payload.get('transcript_path'), payload.get('cwd')
        if not isinstance(path, str) or not path:
            return ''
        summary = recent_transcript(path, cwd if isinstance(cwd, str) else os.getcwd())
    if summary is None or not summary['silent_midtask']:
        return ''
    # A transcript past the limits is a long session, and the tail may have lost
    # its delivery evidence; only a complete view can say there was none.
    if not tail_only and not (delivery_eligible(summary) or summary['edit_paths']):
        return ''
    if claim_notice(payload, 'midtask-messages', [summary['silent_midtask'][-1]]) is not True:
        return ''
    return MIDTASK_NOTE.format(len(summary['silent_midtask']))


# Every request re-reads the whole context, so a long session's token cost grows
# with its size, and a 1M-token window compacts only near its limit by default.
# The notice goes to the user only (systemMessage, never the model's context),
# once per band per transcript, and reads just the transcript tail.
CONTEXT_BANDS = (300000, 600000)
CONTEXT_TAIL_BYTES = 1024 * 1024


def last_context_tokens(path):
    """Context size of the latest real Claude request, or None when unknown."""
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode):
            return None
        stream.seek(max(0, metadata.st_size - CONTEXT_TAIL_BYTES))
        tail = stream.read(CONTEXT_TAIL_BYTES)
    for line in reversed(tail.split(b'\n')):
        if b'"usage"' not in line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict) or event.get('type') != 'assistant' or event.get('isSidechain'):
            continue
        message = event.get('message')
        usage = message.get('usage') if isinstance(message, dict) else None
        if not isinstance(usage, dict):
            continue
        total = 0
        for key in ('input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens'):
            value = usage.get(key)
            if isinstance(value, int) and not isinstance(value, bool) and value > 0:
                total += value
        if total:
            return total
    return None


def context_notice(payload):
    path = payload.get('transcript_path')
    if not isinstance(path, str) or not path:
        return None
    tokens = last_context_tokens(path)
    reached = [band for band in CONTEXT_BANDS if tokens is not None and tokens >= band]
    if not reached:
        return None
    message = ('This session holds about {}0k tokens of context, and every later request reads them all again. That is '
               'where most tokens of a long session go. Once the current work is delivered, write a handoff and start '
               'fresh with /clear, or make automatic compaction run earlier with /autocompact (for example '
               '/autocompact 400k). Only you see this message; it does not affect the current task.').format(tokens // 10000)
    # Optional information: without the state helper it stays quiet rather than
    # repeating on every stop.
    return message if claim_notice(payload, 'context-{}k'.format(reached[-1] // 1000)) is True else None


def with_context_notice(payload, result):
    try:
        notice = context_notice(payload) if isinstance(payload, dict) else None
    except Exception:  # advisory: a failed size check never costs another notice
        notice = None
    if not notice:
        return result
    result = dict(result or {})
    result['systemMessage'] = (result['systemMessage'] + '\n' + notice
                               if result.get('systemMessage') else notice)
    return result


def checked_midtask_note(payload, summary):
    try:
        return midtask_note(payload, summary)
    except Exception:  # advisory: a failed message check never costs the reminder
        return ''


def midtask_block(note):
    return {'decision': 'block', 'reason': note + ' Then end with the same proposed-next: line, if you '
            'wrote one. This reminder supplies no new goal or authorization.'}


# Hours of tool output can follow the message that opened a turn: a fixed 1 MiB tail lost more than 2,000
# rechecks and 600 cleanup reminders in three weeks on one machine.
TURN_BYTES = 32 * 1024 * 1024
READ_BYTES = 1024 * 1024


class TurnOutOfReach(ValueError):
    """The start of the turn is too far back, or reading it takes too long: say nothing about the turn."""


def in_time(deadline):
    if time.monotonic() > deadline:
        raise TurnOutOfReach


def latest_lines(stream, size, deadline=float('inf')):
    """The transcript's lines, newest first, each read once. A reader stops at the start of its turn, so an
    ordinary turn costs one small read."""
    start, rest = size, b''
    while start:
        step = min(READ_BYTES, start)
        if size - start + step > TURN_BYTES:
            raise TurnOutOfReach
        start -= step
        stream.seek(start)
        lines = (stream.read(step) + rest).split(b'\n')
        rest = lines.pop(0) if start else b''  # the rest of this line is in the block before
        for line in reversed(lines):
            in_time(deadline)
            yield line


def stop_turn(payload):
    """Identify a user turn from host metadata, never assistant or prompt wording.

    Claude Code writes the turn's `promptId` on the user's message and on every tool result, so the
    newest one names the turn however long it is. Records without it are searched for the message
    that opened the turn."""
    def identifier(value):
        return isinstance(value, str) and bool(value.strip()) and len(value) <= 1024

    if 'turn_id' in payload:
        value = payload['turn_id']
        return ['host-turn', value] if identifier(value) else None
    path = payload.get('transcript_path')
    if not isinstance(path, str) or not path or len(path) > 8192:
        return None
    try:
        # O_NONBLOCK avoids hanging on a FIFO; fstat excludes every non-file.
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                return None
            for line in latest_lines(stream, info.st_size):
                if b'"user"' not in line:
                    continue
                try:
                    event = json.loads(line)
                except (ValueError, UnicodeError, RecursionError):
                    continue
                if not isinstance(event, dict) or event.get('isSidechain') or event.get('isCompactSummary'):
                    continue
                if event.get('isMeta'):
                    continue  # injected by the host, sometimes with an id of its own
                if event.get('type') == 'user' and identifier(event.get('promptId')):
                    return ['claude-user', event['promptId']]
                if event.get('sourceToolAssistantUUID'):
                    continue
                # Codex user-role response items also carry host-injected context;
                # their timestamp/message id cannot establish a genuine user turn.
                # That host needs an explicit turn_id for a blocking recheck.
                if event.get('type') != 'user':
                    continue
                message = event.get('message')
                if not isinstance(message, dict) or message.get('role') != 'user':
                    continue
                content = message.get('content')
                if isinstance(content, list) and any(
                        isinstance(part, dict) and part.get('type') in ('tool_result', 'tool_use')
                        for part in content):
                    continue
                if not isinstance(content, (str, list)) or not content:
                    return None
                value = event.get('uuid')
                return ['claude-user', value] if identifier(value) else None
    except (OSError, ValueError):
        pass
    return None


def repair_followup_reminder(final, summary):
    if not summary or not (summary.get('remedy_due') or summary.get('checked_repair')):
        return None
    if not isinstance(final, str) or not final.strip() or machine_artifact(final):
        return None
    values = handoff_values(final)
    if any(declares_action(value) for value in values) or waits_on_user(values):
        return None  # preserve the dedicated action and blocker decisions
    if asks_permission(final):
        return decision_recheck(final, values)
    if not summary.get('remedy_due') or summary.get('remedy_probed'):
        for line in prose_lines(final):
            line = INLINE_CODE.sub('', line).strip('* ')
            if summary.get('remedy_probed') and REMEDY_ADVICE.match(LIST_ITEM.sub('', line, count=1).lstrip()):
                break
            if any(OPEN_CHECK.search(sentence) and not PAST_CHECK.search(sentence)
                   for sentence in re.split(r'[.。！？!?;；]', line)):
                break
        else:
            return None
    return {'decision': 'block', 'reason': (
        'Recheck the current repair request. A recommendation or an unresolved verification report '
        'can leave authorized work open. Execute the next safe in-scope step and verify the result. '
        'Respect advice-only or status-only scope and real blockers. This reminder grants no authority.')}


# Observed after merges on both hosts: the turn that merged ended without cleaning
# up, or blamed the session's own cwd, and the user's next message was "clean up
# the worktree". The PostToolUse reminder fires after the merge command, but a
# reminder that does not gate the stop was not enough. This one tests repository
# state, not wording: a merge that succeeded in this user turn, and its source
# worktree still registered.
# The tail read for what is recent by nature: the last hook prompts and the latest messages.
MERGE_TAIL_BYTES = 1024 * 1024
# Only the user's own words in this turn keep the worktree.
KEEP_WORKTREE = re.compile(
    r'\b(?:keep|leave)\s+(?:the\s+|this\s+|that\s+|my\s+|its\s+)?worktree\b'
    r'|\b(?:keep|leave)\b.{0,60}\bchecked\s+out\b'
    r'|\b(?:do\s*n[o\']?t|never)\s+(?:clean|remove|delete)\b|\bno\s+clean-?up\b|\bmerge\s+only\b'
    r'|\b(?:do\s*n[o\']?t|never)\s+touch\s+(?:the\s+|this\s+|that\s+|my\s+|its\s+)?(?:worktree|checkout|branch)\b'
    r'|(?:worktree|工作树|分支).{0,12}(?:保留|留着|留给我看|别动|不要动)|(?:保留|留着).{0,12}(?:worktree|工作树|分支)'
    r'|留给我看|只合并|(?:先别|不要|别|不用|先不|不)\s*(?:清理|删)', re.I)
KEEP_NEAR_NAME = re.compile(r'\b(?:keep|leave|stay|stays|preserve|retain|do\s*n[o\']?t|never)\b|保留|留着|留给|别|不要|不用|先不', re.I)
GIT_MERGE_SKIP = {'--abort', '--continue', '--quit', '--skip', '-h', '--help'}
GIT_MERGE_VALUED = {'-m', '-F', '-s', '-X', '--strategy', '--strategy-option', '--file', '--message',
                    '--into-name', '--cleanup'}
PLATFORM_QUEUED = {'--auto', '--auto-merge', '--disable-auto', '--when-pipeline-succeeds',
                   '--merge-when-pipeline-succeeds', '-h', '--help'}
# A successful command that queued the merge or changed only its schedule.
QUEUED_RESULT = re.compile(
    r'merge queue|added to the queue|will be (?:automatically )?merged|auto-?merge (?:is )?(?:enabled|disabled)'
    r'|(?:enabled|disabled) auto-?merge|when (?:the )?pipeline succeeds|scheduled to (?:be )?merge', re.I)
MERGE_TARGETS_NAMED = 3
MERGE_WORD = re.compile('merge|accept')
# The host gives the whole Stop hook 5 s; all git calls of this check share this part of it.
GIT_BUDGET_SECONDS = 1.5
MERGE_BUDGET_SECONDS = 2.5  # reading the turn and git together; the hook has 5 s for all its checks
NOTE_BUDGET_SECONDS = 0.7  # reading the turn for a request to run tests; at most twice in one stop

POST_MERGE_CLEANUP = (
    'Post-merge cleanup: a merge command succeeded in this turn, and the worktree it points to, {targets}, is '
    'still registered. If that merge integrated this worktree\'s branch, worktree-isolation '
    '(references/merge-and-teardown.md, the Cleanup section) makes its cleanup part of finishing the merge. First confirm '
    'that this branch is what merged and that it is integrated: for a '
    'PR/MR, the platform shows it merged from this worktree\'s origin repository and branch at that head SHA; '
    'for a '
    'local merge into a development branch, the branch is an ancestor of it (the default branch needs the '
    'platform\'s merge evidence). Then run git -C <path> status --ignored -s (it must exit 0; rescue costly '
    'or uncertain artifacts and list what you kept or dropped). If this session works in that tree, it is '
    'not an occupant. Under Orca, run worktree-isolation/scripts/worktree-self-cleanup.sh <path> now, even if a '
    'retest or other work remains: the pane closes three minutes after a final reply that ends with the printed '
    'receipt, and a user message stops it. Do or hand over the remaining work first, then append the receipt to '
    'the final proposed-next: done line. Do not poll. Without Orca make the script the last command; Codex keeps '
    'the tree. Tell the user the wait condition or refusal reason. Otherwise follow the teardown guards, verify cleanup and handle the remote separately. '
    'Leave it in '
    'place, and say which case applies, when the merged source is another branch, the branch is the default or '
    'still used after the merge (judge by use, not by name), a migration or deploy still runs in it, a squash merge cannot be '
    'shown integrated, another agent\'s live session or another process uses it, or the user\'s own words '
    'keep it (a handoff brief\'s "keep the worktree" is not the user\'s words). Then end with one proposed-next: line. This reminder supplies no new goal or authorization.')


def _merge_segments(command, cwd):
    """(kind, directory, sources) for each merge invocation in a shell command.

    Best effort, by design: the reminder asks the agent to confirm that the merge
    integrated the worktree's branch before any cleanup, and the hook deletes
    nothing. A merge followed by `||` or `&` is skipped, since its failure or
    completion is hidden from the call's exit status. Its directory is the call's,
    or the `cd <dir>` joined to it by `&&`; after any other `cd` it is unknown and
    nothing counts, even inside a subshell. Here-document bodies are data, not
    commands.
    """
    found, moves, heredoc = [], 0, None
    if not isinstance(command, str) or len(command) > 65536:
        return found
    for line in command.splitlines():
        if heredoc is not None:
            if line.strip() == heredoc:
                heredoc = None
            continue
        opener = re.search(r'<<-?\s*[\'"]?([A-Za-z_][A-Za-z0-9_]*)', line)
        heredoc = opener.group(1) if opener else None
        try:
            lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
            lexer.whitespace_split = True
            tokens = list(lexer)
        except ValueError:
            continue
        segment, previous, joined = [], [], None
        for token in tokens + [';']:
            if token and set(token) <= set(';&|()'):
                # `cd <dir> && merge` runs the merge in <dir> or not at all.
                joined_cd = joined == '&&' and len(previous) == 2 and previous[0] == 'cd'
                here = os.path.normpath(os.path.join(cwd, os.path.expanduser(previous[1]))) if joined_cd else cwd
                hit = _merge_invocation(segment, here) if segment else None
                # Only the cd joined to this merge may have moved the shell.
                if hit and moves == int(joined_cd) and _separator(token) not in ('||', '&'):
                    found.append(hit)
                if segment[:1] in (['cd'], ['pushd'], ['popd']):
                    moves += 1
                previous, joined, segment = segment, _separator(token), []
            else:
                segment.append(token)
    return found


def _separator(token):
    for kind in ('||', '&&', '|', '&'):
        if kind in token:
            return kind
    return ';'


def _merge_invocation(words, cwd):
    while words and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*=.*', words[0]):
        words = words[1:]
    if not words:
        return None
    tool = os.path.basename(words[0])
    if tool in ('gh', 'glab'):
        noun, verbs = ('pr', ('merge',)) if tool == 'gh' else ('mr', ('merge', 'accept'))
        for index in range(1, len(words) - 1):
            if words[index] == noun and words[index + 1] in verbs:
                if words[1] == 'help':  # `gh help pr merge` only prints the help text
                    return None
                options = {word[:-len('=true')] if word.endswith('=true') else word
                           for word in words[index + 2:]}
                if options & PLATFORM_QUEUED:
                    return None
                return ('platform', cwd, ())
        return None
    if tool != 'git':
        return None
    index = 1
    while index < len(words) and words[index].startswith('-'):
        if words[index] == '-C' and index + 1 < len(words):
            cwd = os.path.normpath(os.path.join(cwd, os.path.expanduser(words[index + 1])))
            index += 2
        elif words[index] == '-c':
            index += 2
        else:
            index += 1
    if index >= len(words) or words[index] != 'merge':
        return None
    sources, skip = [], False
    for word in words[index + 1:]:
        if skip:
            skip = False
        elif word in GIT_MERGE_SKIP:
            return None
        elif word in GIT_MERGE_VALUED:
            skip = True
        elif not word.startswith('-'):
            sources.append(word[len('refs/heads/'):] if word.startswith('refs/heads/') else word)
    return ('local', cwd, tuple(sources)) if sources else None


def _result_text(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return text_content(value)
    return ''


def _mentions_merge(command, base):
    """Wider than _merge_segments, which skips a merge whose own success the shell hides (`|| true`)."""
    return bool(re.search(r'\bmerge\b|\bmr\s+accept\b', command) or _merge_segments(command, base))


def _turn_records(lines):
    """The current user turn's records, last first, and its prompts; None when no turn start is found."""
    turn, prompts = [], []
    for raw in lines:
        try:
            event = json.loads(raw)
        except (ValueError, UnicodeError, RecursionError):
            continue
        if not isinstance(event, dict) or event.get('isSidechain'):
            continue
        prompt = _user_prompt(event)
        if prompt is not None:
            return turn, prompts + [prompt]
        if event.get('type') == 'event_msg' and isinstance(event.get('payload'), dict) \
                and event['payload'].get('type') in CODEX_TURN_START:
            return turn, prompts
        if midtask_message_id(event):
            prompts.append(str(event['attachment'].get('prompt', '')))
        steered = _user_prompt(event, legacy=True)
        if steered is not None:
            prompts.append(steered)  # a Codex message steered into the running turn
        turn.append(event)
    return None


def _turn_merges(path, cwd, deadline, commits=None):
    """This user turn's successful merges and prompts, and the trees whose cleanup it scheduled.

    `commits` takes what `_unpushed` keeps of the turn, so that the turn is read once for both checks."""
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            return [], [], []
        found = _turn_records(latest_lines(stream, info.st_size, deadline))
    if found is None:
        return [], [], []  # the turn cannot be bounded
    turn, prompts = found
    merges, scheduled, unpushed = [], [], []
    # A command that commits and then fails in a later step has still committed.
    for command, base, succeeded, text in _turn_commands(reversed(turn), cwd, deadline, failed=commits is not None):
        if commits is not None and isinstance(command, str):
            unpushed = _unpushed(unpushed, command, base, text)
        if succeeded and isinstance(base, str) and MERGE_WORD.search(str(command)) \
                and not QUEUED_RESULT.search(text):  # taking a command apart is slow
            found = _merge_segments(command, base)
            merges.extend(found)
            scheduled = [] if found else scheduled  # a later merge needs its own run
        if succeeded and isinstance(command, str) and 'worktree-self-cleanup.sh' in command \
                and not _mentions_merge(command.partition('worktree-self-cleanup.sh')[2], base or cwd):
            scheduled += re.findall(r'^scheduled: (.+?)(?:, log: | \()', text, re.M)
    if commits is not None:
        commits.extend(unpushed)
    return merges, prompts, scheduled


def _turn_commands(events, cwd, deadline=float('inf'), *, follow_polls=False, failed=False):
    """Pair actual calls with results. Never interpret a code-mode script as execution.

    `failed` adds the code-mode commands that exited non-zero, as calls that did not succeed."""
    calls, results, sessions, polls = {}, {}, {}, {}
    for event in events:
        in_time(deadline)
        if event.get('type') == 'turn_context' and isinstance(event.get('payload'), dict):
            cwd = event['payload'].get('cwd') if isinstance(event['payload'].get('cwd'), str) else cwd
        message = event.get('message') if event.get('type') in ('assistant', 'user') else None
        for item in message.get('content', []) if isinstance(message, dict) and isinstance(
                message.get('content'), list) else ():
            if not isinstance(item, dict):
                continue
            if item.get('type') == 'tool_use' and item.get('name') == 'Bash' and isinstance(item.get('input'), dict):
                base = event.get('cwd') if isinstance(event.get('cwd'), str) else cwd
                calls[item.get('id')] = (item['input'].get('command'), base)
            elif item.get('type') == 'tool_result':
                results[item.get('tool_use_id')] = (not item.get('is_error'), _result_text(item.get('content')))
        payload = event.get('payload') if event.get('type') == 'response_item' else None
        if isinstance(payload, dict) and payload.get('type') == 'function_call' and payload.get('name') in (
                'exec_command', 'shell_command'):
            try:
                args = json.loads(payload.get('arguments', ''))
            except (ValueError, TypeError):
                args = None
            if isinstance(args, dict):
                calls[payload.get('call_id')] = (args.get('cmd') or args.get('command'),
                                                 codex_directory(args.get('workdir'), cwd))
        elif (follow_polls and isinstance(payload, dict) and payload.get('type') == 'function_call'
              and payload.get('name') == 'write_stdin'):
            try:
                args = json.loads(payload.get('arguments', ''))
            except (ValueError, TypeError):
                continue
            if isinstance(args, dict) and not args.get('chars') and type(args.get('session_id')) is int:
                polls[payload.get('call_id')] = sessions.get(str(args['session_id']))
        elif isinstance(payload, dict) and payload.get('type') == 'function_call_output':
            output = payload.get('output')
            # Exit 0 is success even with an empty body: a non-interactive gh merge prints nothing.
            exited = isinstance(output, str) and bool(re.search(r'^Process exited with code 0$', output.partition(
                '\nOutput:\n')[0], re.M)) and 'Warning: truncated output' not in output
            key = payload.get('call_id')
            if follow_polls and isinstance(output, str):
                key = polls.get(key, key)
                running = re.search(r'^Process running with session ID (\d+)$', output.partition(
                    '\nOutput:\n')[0], re.M)
                if running and key in calls:
                    sessions[running[1]] = key
            results[key] = (exited, _result_text(output))
        finished = codex_completed_item(event, failed)
        if finished is not None and finished.get('type') == 'CommandExecution':
            command = codex_shell_command(finished.get('command'))
            calls[id(finished)] = (command, codex_directory(finished.get('cwd'), cwd))
            passed = finished['status'] == 'completed' and finished.get('exit_code') == 0
            results[id(finished)] = (passed, _result_text(finished.get('aggregated_output')))
    for key, (command, base) in calls.items():
        in_time(deadline)  # what the reader did with the command before counts too
        succeeded, text = results.get(key, (False, ''))
        if key is not None:
            yield command, base, succeeded, text


def _user_prompt(event, legacy=False):
    """A person's prompt text in a Claude or Codex record, else None.

    `legacy` also reads Codex `user_message` events, which include messages steered into a
    running turn; the merge check leaves them out so they do not end its turn early.
    """
    if event.get('type') == 'user' and not any(event.get(key) for key in (
            'isMeta', 'isCompactSummary', 'sourceToolAssistantUUID')):
        message = event.get('message')
        content = message.get('content') if isinstance(message, dict) else None
        if isinstance(content, str):
            return content
        if isinstance(content, list) and content and not any(
                isinstance(part, dict) and part.get('type') in ('tool_result', 'tool_use') for part in content):
            return text_content(content)
        return None
    payload = event.get('payload') if event.get('type') == 'event_msg' else None
    if legacy and isinstance(payload, dict) and payload.get('type') == 'user_message' \
            and isinstance(payload.get('message'), str):
        return payload['message']  # older Codex rollouts
    if isinstance(payload, dict) and payload.get('type') == 'item_completed':
        item = payload.get('item')
        if isinstance(item, dict) and item.get('type') == 'UserMessage' and isinstance(item.get('content'), list):
            return text_content(item['content'])
    return None


def _git(deadline, directory, *args):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return None
    try:
        result = subprocess.run(['git', '-C', directory, *args], capture_output=True, text=True,
                                timeout=remaining, stdin=subprocess.DEVNULL,
                                env=dict(os.environ, GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0',
                                         GIT_NO_LAZY_FETCH='1'))
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return result.stdout if result.returncode == 0 else None


def _worktrees(deadline, directory):
    """Registered worktrees as (path, branch, is_main, locked), main checkout first; None when unreadable."""
    listing = _git(deadline, directory, 'worktree', 'list', '--porcelain', '-z')
    if listing is None:
        return None
    entries, fields = [], {}
    for field in listing.split('\0') + ['']:
        if field:
            key, _, value = field.partition(' ')
            fields[key] = value
            continue
        if 'worktree' in fields:
            branch = fields.get('branch', '')
            branch = branch[len('refs/heads/'):] if branch.startswith('refs/heads/') else ''
            # The first record is the main checkout even when it is a bare repository.
            if 'prunable' not in fields:
                entries.append((fields['worktree'], '' if 'bare' in fields else branch, not entries,
                                'locked' in fields))
            elif not entries:
                entries.append((fields['worktree'], '', True, False))
        fields = {}
    return entries


def _default_branches(deadline, directory, main_branch):
    """Protect remote defaults even when their tracking branches are missing."""
    remotes = _git(deadline, directory, 'remote')
    if remotes is None:
        return None
    defaults = {main_branch}
    for remote in remotes.splitlines() or ['origin']:
        prefix = f'refs/remotes/{remote}/'
        head = (_git(deadline, directory, 'symbolic-ref', '-q', prefix + 'HEAD') or '').strip()
        if head.startswith(prefix):
            defaults.add(head[len(prefix):])
    return defaults


def post_merge_note(payload, commits=None):
    started = time.monotonic()
    path = payload.get('transcript_path')
    if not isinstance(path, str) or not path:
        return ''
    cwd = payload.get('cwd') if isinstance(payload.get('cwd'), str) else os.getcwd()
    try:
        merges, prompts, scheduled = _turn_merges(path, cwd, started + MERGE_BUDGET_SECONDS, *(
            () if commits is None else (commits,)))
    except TurnOutOfReach:
        return ''
    if not merges or any(KEEP_WORKTREE.search(prompt) for prompt in prompts):
        return ''
    # Reading a long turn takes time too, so git gets its own share.
    deadline = min(time.monotonic() + GIT_BUDGET_SECONDS, started + MERGE_BUDGET_SECONDS)
    targets, repositories = {}, {}
    for kind, directory, sources in merges[:32]:
        top = (_git(deadline, directory, 'rev-parse', '--show-toplevel') or '').strip()
        if not top:
            continue
        entries = _worktrees(deadline, top)
        if not entries:
            continue
        main_path, main_branch = entries[0][0], entries[0][1]
        if main_path not in repositories:
            repositories[main_path] = _default_branches(deadline, top, main_branch)
        defaults = repositories[main_path]
        if defaults is None:
            continue
        protected = defaults | {'main', 'master'}

        def due(branch, locked):
            return bool(branch) and not locked and branch not in protected
        if kind == 'platform':
            # The merge ran in this worktree. Which PR it merged needs the platform, so the
            # reminder has the agent confirm the source repository and branch first.
            for worktree, branch, is_main, locked in entries:
                if not is_main and worktree == top and due(branch, locked):
                    targets[worktree] = branch
            continue
        # A local merge integrates its source into another, non-default branch; the default
        # branch needs the platform's merge evidence.
        target = next((branch for worktree, branch, _, _ in entries if worktree == top), '')
        if not target or target in defaults:
            continue
        for worktree, branch, is_main, locked in entries:
            if (not is_main and branch in sources and branch != target
                    and due(branch, locked)
                    and _git(deadline, top, 'merge-base', '--is-ancestor', f'refs/heads/{branch}', 'HEAD') is not None):
                targets[worktree] = branch
    # A prompt that names the worktree or its branch with a keep or negation word keeps it.
    targets = {worktree: branch for worktree, branch in targets.items()
               if worktree not in scheduled and not any((worktree in prompt or re.search(r'(?<![\w-])' + re.escape(branch) + r'(?![\w-])', prompt))
                          and KEEP_NEAR_NAME.search(prompt)
                          for prompt in prompts)}
    # A call the budget cut short reads like "no such ref", so a spent budget vouches for nothing.
    if not targets or time.monotonic() >= deadline:
        return ''
    def clean(text):
        return re.sub(r'[\x00-\x1f\x7f]', '?', text)[:300]
    named = '; '.join('{} (branch {})'.format(clean(w), clean(b))
                      for w, b in sorted(targets.items())[:MERGE_TARGETS_NAMED])
    if len(targets) > MERGE_TARGETS_NAMED:
        named += '; and {} more'.format(len(targets) - MERGE_TARGETS_NAMED)
    return POST_MERGE_CLEANUP.format(targets=named)


# Observed on Claude Code: investigations, checks and handovers ended on `done` and left their tree for the
# user to remove. The rule in the always-on text did not change that in replays (0 of 6 investigations), and
# such an ending has no merge the check above could see. The facts are the workspace Orca gave this session,
# a branch with nothing left to merge and a reply without the receipt of a scheduled removal. A branch
# that waits for its merge stays quiet, and so does `claude -p`: it inherits the variables of the pane it
# was started from. Whether the session is really finished stays the agent's judgment.
OWN_TREE_NOTICE = 'own-worktree'
OWN_TREE = (
    'Own worktree: the reply says done, {target} belongs to this session, the default branch holds all its '
    'commits, and the last line starts no removal: it carries no receipt of the cleanup script. Judge by "A session is finished" in worktree-isolation '
    '(references/merge-and-teardown.md, the Cleanup section): nothing is open, no work goes on here, and what the '
    'user asked for exists outside this window (merged, pushed, in a file outside the tree, or sent), because the '
    'window closes too. If so, remove the tree now, also when nothing was merged: save uncommitted work and '
    'costly ignored files outside it, run git -C <path> status --ignored -s (it must exit 0), then '
    'worktree-isolation/scripts/worktree-self-cleanup.sh <path>. Say in the last message that the window closes three '
    'minutes later unless the user writes, and end with the proposed-next: done line the script prints. If '
    'not, or if the user asked to keep this worktree or window, or another session or a running task uses it, '
    'leave it, say why in one line and end with the same proposed-next: line. A request not to change the code or '
    'the repository limits the work, not this cleanup. This reminder supplies no new goal or authorization.')
# The form orca_cleanup.py waits for; a receipt anywhere else never starts the removal.
CLEANUP_CLOSE = re.compile(r'proposed-next: done — .+ cleanup-[0-9a-f]{12}')


def own_tree_note(payload, deadline):
    """Name this session's own workspace when the reply says done and nothing schedules its removal, else ''."""
    final, workspace = payload.get('last_assistant_message'), os.environ.get('ORCA_WORKTREE_ID', '').partition('::')[2]
    if not (workspace and os.environ.get('ORCA_TERMINAL_HANDLE') and os.environ.get('ORCA_PANE_KEY')
            and isinstance(final, str) and final.strip()):
        return ''
    written = payload.get('_unlocalized_message', final)  # the removal reads what the agent wrote
    if written.count('proposed-next:') == 1 and CLEANUP_CLOSE.fullmatch(written.strip().splitlines()[-1]):
        return ''
    last = [line.replace('**', '').strip() for line in prose_lines(final) if line.strip()][-1:]
    if not any(declares_close(value) for line in last for value in handoff_values(line) or [line]):
        return ''
    # Runs without a person and helper agents inherit the pane's variables, so the host must show an interactive
    # session: a Codex rollout with a plain source, or Claude Code's entrypoint, which the Antigravity bridge drops.
    header = transcript_header(payload.get('transcript_path')) or {}
    if codex_rollout(header):
        source = header['payload'].get('source') if isinstance(header.get('payload'), dict) else None
        interactive = isinstance(source, str) and source != 'exec'
    else:
        entrypoint = os.environ.get('CLAUDE_CODE_ENTRYPOINT', '')
        interactive = bool(header and entrypoint) and not NON_INTERACTIVE_ENTRYPOINT.fullmatch(entrypoint)
    if not interactive:
        return ''
    deadline = min(time.monotonic() + GIT_BUDGET_SECONDS, deadline)
    # A session started from this pane in another tree, or in one nested here, does not own this one.
    root, cwd = os.path.realpath(workspace), payload.get('cwd')
    if not (isinstance(cwd, str) and cwd) or (
            _git(deadline, cwd, 'rev-parse', '--show-toplevel') or '').rstrip('\n') != root:
        return ''
    entries = _worktrees(deadline, workspace)
    own = [entry for entry in entries or () if os.path.realpath(entry[0]) == root]
    if not own:
        return ''
    path, branch, is_main, locked = own[0]
    defaults = _default_branches(deadline, workspace, entries[0][1])
    if is_main or locked or not branch or defaults is None or branch in defaults | {'main', 'master'}:
        return ''
    if _git(deadline, workspace, 'merge-base', '--is-ancestor', f'refs/heads/{branch}', 'refs/remotes/origin/HEAD') is None:
        return ''
    clean = [re.sub(r'[\x00-\x1f\x7f]', '?', text)[:300] for text in (path, branch)]
    return OWN_TREE.format(target='{} (branch {})'.format(*clean))


def own_tree_block(payload, note):
    """The reminder, once per session, so that a tree with a reason to stay costs one turn and not one per `done`."""
    return with_message_rule({'decision': 'block', 'reason': note}) if note and claim_notice(
        payload, OWN_TREE_NOTICE, 'session') is True else None


def own_tree_after_retry(payload):
    """Claude Code marks the stop after any reminder as a retry; the work it asked for may now be done."""
    try:
        started = time.monotonic()
        note = own_tree_note(payload, started + GIT_BUDGET_SECONDS)
        # The first stop's conditions: nothing else is open, and the merge reminder has not asked about this tree.
        # Only a labelled closing line can be checked for a contradiction.
        if (not note or restop_state(payload['transcript_path']) == 'capped'
                or not any(declares_close(value) for value in handoff_values(payload['last_assistant_message']))
                or post_merge_note(payload) or with_close_conflicts(payload, None)
                or doc_closeout_note(payload, stop_summary(payload)) or checked_midtask_note(payload, None)):
            return None
        return own_tree_block(payload, note)
    except Exception:  # advisory: a failed check never costs the stop
        return None


# Observed on Codex: 9 of 11 `done` stops whose work was not submitted, and 7 of 32 that ended after one
# round of a larger goal, left commits of that turn on this machine only; the user then wrote "open the
# MR" or "go on". 5 of 163 stops that were fine did so too. The check reads what git printed and what the
# repository holds, never how the reply words it. Uncommitted files said nothing about such stops, and
# Claude Code did this once in 364 `done` stops, so neither is checked.
COMMIT_ID = re.compile(r'^\[(\S+|detached HEAD)(?: \([^)\n]*\))? ([0-9a-f]{7,40})\] ', re.M)
GIT_COMMIT = re.compile(r'\bcommit\b')
# `   1a2b3c4..5d6e7f8  topic -> topic` or ` * [new branch]  topic -> topic`; a fetch names `origin/topic` last.
PUSHED_REF = re.compile(r'^ [ +*] (?:\[new branch\]|[0-9a-f]{7,40}\.{2,3}([0-9a-f]{7,40})) +'
                        r'(\S+) -> (?!\S+/\2(?:\s|$))(\S+)', re.M)
# Where a command says it works: `cd DIR`, `git -C DIR`, `W=DIR`.
NAMED_DIRECTORY = re.compile(r'(?:\bcd\s+|-C\s*|(?:^|[\s;&(])[A-Za-z_]\w*=)("[^"\n]+"|\'[^\'\n]+\'|[^\s;&|"\']+)')
UNSUBMITTED_NAMED = 3
UNSUBMITTED_CHECKED = 16
UNSUBMITTED_PRINTED = 256  # lines read per command and kept per turn: a script's output can hold any number
UNSUBMITTED_HEADER = 'Unsubmitted work:'
UNSUBMITTED = (
    UNSUBMITTED_HEADER + ' this turn committed {commits}, no remote branch holds it, and the reply says done. '
    'Compare the result with the goal the user set, not with this round. If the goal is not reached and you can '
    'go on, go on now. Once it is reached, submit the work: run the checks the repository requires, push the '
    'feature branch and open or update its MR/PR. Leave it on this machine only when the words of the user or a '
    'contract file say so, or when it is a private record: say which in one line. Never push to the default '
    'branch. This reminder supplies no new goal or authorization.')


def _unpushed(commits, command, base, text):
    """The turn's commits so far as (branch, id, directory, command), without those git then printed as pushed.

    Git is asked about the rest later. What it printed still counts, because a squash merge that deletes
    the remote branch leaves no remote ref behind."""
    printed = [(match.start(), match) for match in COMMIT_ID.finditer(text)] if GIT_COMMIT.search(command) else []
    if '--dry-run' not in command:
        printed += [(match.start(), match) for match in PUSHED_REF.finditer(text)]
    commits = list(commits)
    for _, match in sorted(printed, key=lambda item: item[0])[-UNSUBMITTED_PRINTED:]:
        if match.re is COMMIT_ID:
            commits.append((match[1], match[2], base, command))
        else:
            tip, *names = match.groups()  # `HEAD -> review/topic` names the branch only by its new commit
            names = {*names, *(branch for branch, sha, *_ in commits
                               if tip and branch != 'detached HEAD' and (tip.startswith(sha) or sha.startswith(tip)))}
            commits = [commit for commit in commits if commit[0] not in names]
    return commits[-UNSUBMITTED_PRINTED:]


def codex_says_done(payload):
    """Whether a Codex reply says `done`, with automatic continuation on."""
    final = payload.get('last_assistant_message')
    return (isinstance(final, str) and any(
        re.match(r'done\b', value, re.I) and not declares_action(value) for value in handoff_values(final))
        and codex_rollout(transcript_header(payload.get('transcript_path')) or {}) and auto_continue())


def unsubmitted_note(payload, commits, deadline):
    """Name the turn's commits that are on a local branch and on no remote one, else ''."""
    deadline = min(time.monotonic() + GIT_BUDGET_SECONDS, deadline)
    named, seen, remotes, session = {}, set(), {}, payload.get('cwd')
    for branch, sha, base, command in reversed(commits[-UNSUBMITTED_CHECKED:]):
        # Worktrees share their objects, so any directory of the repository will do.
        start = base if isinstance(base, str) else session if isinstance(session, str) else ''
        for directory in dict.fromkeys([start, session, *(
                os.path.join(start, os.path.expanduser(name.strip('"\''))) for name in NAMED_DIRECTORY.findall(command)[:32])]):
            if (isinstance(directory, str) and os.path.isdir(directory)
                    and _git(deadline, directory, 'cat-file', '-e', sha + '^{commit}') is not None):
                break
        else:
            continue
        # The newest commit of a branch holds the ones before it; other repositories may use the same name.
        if directory not in remotes:
            remotes[directory] = (_git(deadline, directory, 'remote') or '').strip()
        if (branch, directory) in seen or not remotes[directory]:
            continue
        holders = _git(deadline, directory, 'for-each-ref', '--contains', sha, '--format=%(refname:short)',
                       'refs/heads')
        if not holders:  # amended or dropped: an earlier commit may still be there
            continue
        if branch != 'detached HEAD':
            seen.add((branch, directory))
        if _git(deadline, directory, 'rev-list', '--max-count=1', sha, '--not', '--remotes'):
            named.setdefault((holders.splitlines()[0], directory), sha)
    if not named:
        return ''
    listed = ['{} ({})'.format(sha, re.sub(r'[^\w./@+-]', '?', branch)[:120]) for (branch, _), sha in named.items()]
    more = len(listed) - UNSUBMITTED_NAMED
    return UNSUBMITTED.format(commits=', '.join(listed[:UNSUBMITTED_NAMED]) + (
        ' and {} more'.format(more) if more > 0 else ''))


def proposed_next(payload):
    if not isinstance(payload, dict) or payload.get('hook_event_name') != 'Stop':
        return None
    if payload.get('stop_hook_active') is True:
        return restop_with_sections(payload) or sections_reminder(payload) or own_tree_after_retry(payload)
    if payload.get('stop_hook_active') is not False:
        return None
    # Cap repeated delivery reminders even if the host loses the claim key.
    # Independent checks still apply to new tool activity after the last reminder.
    path = payload.get('transcript_path')
    after_retry = False
    try:
        state = restop_state(path) if isinstance(path, str) and path else None
        if state == 'capped':
            return None
        after_retry = state == 'progress'
    except Exception:  # advisory: a failed read leaves the existing checks in place
        pass
    # First, so its git budget sits early in the host's 5 s for the whole hook.
    cleanup, unsubmitted, started = '', '', time.monotonic()
    try:
        commits = [] if codex_says_done(payload) else None
        cleanup = post_merge_note(payload, commits)
        unsubmitted = unsubmitted_note(payload, commits, started + MERGE_BUDGET_SECONDS) if commits else ''
    except Exception:  # advisory: a failed repository check never costs another reminder
        pass
    own_tree = ''
    try:
        own_tree = '' if cleanup or unsubmitted else own_tree_note(payload, started + MERGE_BUDGET_SECONDS)
    except Exception:  # advisory, as above
        pass
    summary, note = None, ''
    try:
        summary = stop_summary(payload)
        note = doc_closeout_note(payload, summary)
    except Exception:  # advisory: a failed document check never costs the reminder
        pass
    truncated, unpushed = None, False
    try:
        result = None if after_retry else (
            repair_followup_reminder(payload.get('last_assistant_message'), summary) or delivery_reminder(payload))
        # The user can turn the push to a further step off. The hand-back such a reminder would
        # have met still owes its format, which the reminder would have carried, and a true quote.
        if result and not auto_continue():
            result, unpushed = (UNPROVEN_QUOTE if result is RESERVED_MISSING else None), True
        elif result and resumable_ids(payload) and len(handoff_values(payload['last_assistant_message'])) == 1:
            # A waiting agent repeats its question, so the offer not to repeat the message goes.
            wait = WAIT_NOTE.format(ids=', '.join(resumable_ids(payload)[:5]))
            result = dict(result, reason=result['reason'].replace(CONFIRM_NOTE, '', 1) + wait)
        result = with_close_conflicts(payload, result)
    except TranscriptTruncated as error:
        # The cleanup check reads its own bounded window, so an oversized session keeps it.
        later = checked_midtask_note(payload, None)
        # The close check reads only the final and the Stop input, so an oversized session keeps it.
        close = with_close_conflicts(payload, None)
        if not (later or cleanup or close or unsubmitted or own_tree):
            # The re-stop check reads its own bounded window, so a long rollout keeps it too.
            restopped = restop_with_sections(payload)
            if restopped:
                return restopped
            raise
        truncated, result = error, close
    sec_note = result.pop('_sections_note', '') if isinstance(result, dict) else ''
    confirm = result.pop('_confirm', False) if isinstance(result, dict) else False
    # What the offer needs from the transcript: a turn summary with no requested repair still open,
    # and a host shown to be interactive (`codex exec` may hand its caller only the last reply).
    # `summarize` reads an open repair from Codex records alone, so an unread part of a Claude Code
    # session, past the budget for the whole record, hides none and keeps the offer. The entrypoint names
    # Claude Code: the Antigravity bridge drops it, and its transcripts look like Claude Code's.
    if confirm:
        header = transcript_header(payload.get('transcript_path'))
        if (not summary or summary.get('remedy_due') or summary.get('checked_repair')
                or headless_codex_session(header) is not False
                or (summary.get('context_complete') is False
                    and (codex_rollout(header) or not os.environ.get('CLAUDE_CODE_ENTRYPOINT')))):
            confirm, result = False, dict(result, reason=result['reason'].replace(CONFIRM_NOTE, '', 1))
    if unsubmitted:
        result = {'decision': 'block', 'reason': unsubmitted + ' ' + result['reason']} if result else {
            'decision': 'block', 'reason': unsubmitted + ' Then end with the proposed-next: line that is true.'}
    if note:
        result = {'decision': 'block', 'reason': note + ' ' + result['reason']} if result else {
            'decision': 'block', 'reason': note + ' Then end with the same proposed-next: line. '
            'This reminder supplies no new goal or authorization.'}
    if cleanup:
        result = {'decision': 'block', 'reason': cleanup + ' ' + result['reason']} if result else {
            'decision': 'block', 'reason': cleanup}
    # What this stop owes, also when the turn's claim then holds it back.
    open_work = result is not None or unpushed
    restop, spent = result is None, False
    if result and result.get('decision') == 'block':
        turn = stop_turn(payload)
        with _notice_lock(payload, turn, payload.get('last_assistant_message')) as mark_or_check:
            claimed = claim_notice(payload, 'delivery-recheck', turn) if turn is not None else None
            if claimed:
                mark_or_check(True)
                result = with_message_rule(result)
                due = sections_due(payload) if unpushed else None
                if due and claim_notice(payload, 'handoff-sections', turn) is True:
                    result = dict(result, reason=result['reason'] + sections_note(due[0]))
                if sec_note and claim_notice(payload, 'handoff-sections', turn) is False:
                    # An earlier stop in this turn already spent the format block.
                    result = dict(result, reason=result['reason'].replace(sec_note, '', 1))
                elif confirm and claim_notice(payload, 'handoff-sections', turn) is None:
                    # Without the claim the short reply would be asked for its sections: withdraw it.
                    result = dict(result, reason=result['reason'].replace(CONFIRM_NOTE, '', 1))
            elif claimed is False:
                duplicate = mark_or_check(False)
                result, restop, spent = None, True, not duplicate
            else:
                result = {'systemMessage': 'Delivery recheck skipped: user turn or attempt state is unavailable. '
                          'This advisory check does not prevent stopping or establish completion or authority.'}
    if restop:
        # A host that reports the retry as a first stop still gets the re-stop check, which reads
        # its own bounded window, so a spent cleanup over an overflowing scan does not mask it.
        # A hand-back the spent recheck would have blocked, or a proven reserved wait after a
        # completed skill load or edit, still owes its sections once per turn; pure Q&A stays quiet.
        final = payload.get('last_assistant_message')
        reserved_worked = bool(
            summary and isinstance(final, str)
            and (summary.get('completed_skills') or summary.get('edit_paths'))
            and waits_on_user(handoff_values(final))
        )
        restopped = restop_with_sections(payload) or (
            (spent or reserved_worked or unpushed) and sections_reminder(payload))
        if restopped:
            result = restopped
    if truncated is None:
        later = checked_midtask_note(payload, summary)
    # Last: any other reminder means that work is open. It has a claim of its own.
    if not (open_work or later or result):
        result = own_tree_block(payload, own_tree)
    if not later:
        if truncated is not None and not (result and result.get('decision') == 'block'):
            raise truncated  # the cleanup could not block: keep the overflow notice
        return result
    # Bounded by its own per-message claim, so it needs no per-turn claim and can
    # join a reminder that has one. It shares that reminder's one continuation.
    if result and result.get('decision') == 'block':
        return with_message_rule({'decision': 'block', 'reason': later + ' ' + result['reason']})
    # The per-turn claim can be unavailable, which drops the close conflict above. The
    # later-message block would ask to repeat the same line, so a contradicted close
    # replaces that instruction with the conflict itself.
    close = with_close_conflicts(payload, {'decision': 'block', 'reason': ''})
    blocked = {'decision': 'block', 'reason': later + ' ' + close['reason'].strip()
               + ' This reminder supplies no new goal or authorization.'} if close['reason'] else midtask_block(later)
    blocked = with_message_rule(blocked)
    return dict(blocked, systemMessage=result['systemMessage']) if result else blocked


# Observed: in a design Q&A every turn ended on a decision the user had reserved, the
# decision recheck fired on every turn, and the user had the hook removed, losing the
# whole check. A wait whose reservation is quoted from the user or a contract, or a
# status-only answer that asks the user to choose and names no runnable step, ends the turn.
RESERVED_LINE = re.compile(r'blocked:\s*reserved\b', re.I)
RESERVED_SCAN = 1200  # a quote is at most 400 characters; longer values are cut before parsing
RESERVED_QUOTE = re.compile(r'「([^」]*)」|“([^”]*)”|"([^"]*)"')
OPTION_MARK = re.compile(r'还是|或者|哪(?:个|种|一)|选(?:择|项)|方案\s*[A-Z1-9一二三]|倾向|\bor\b|\bwhich\b|\boption|'
                         r'\bprefer', re.I)
QUOTED_SPAN = re.compile(r'「[^」]{0,2000}」|『[^』]{0,2000}』|“[^”]{0,2000}”|"[^"\n]{0,2000}"|`[^`\n]{0,2000}`')
NEGATED = re.compile(r'(?:\b(?:not|never|no need to|without)|n\'t|不要|不用|别|无需|不必|不)\s*$', re.I)
# Advice about the choice the user is asked to make is part of the question, not work.
ADVICE = re.compile(r'\bI (?:recommend|suggest|would pick|lean towards?)\b|(?:^|[，,。])\s*(?:我|只|所以|因此)?(?:建议|推荐)', re.I)
RESERVED_QUOTE_MIN = 6
RECORD_SCAN = 4 * 1024 * 1024  # longer historical records are skipped unparsed
QUOTE_WINDOW = 2100  # one quoted span (at most 2,000 characters) plus its delimiters
RESERVED_MISSING = {'decision': 'block', 'reason': (
    'Reserved-wait check: the quoted words are not in your user\'s messages of this session (outside quoted '
    'material) or in the committed AGENTS.md, CLAUDE.md or CODEOWNERS or the user\'s global instructions, so '
    'end with proposed-next: blocked: reserved — 「<their exact words, at least six characters>」 (<where>), or '
    'run the step if nothing reserves it.')}


# The same check while automatic continuation is off: correct the claim, start nothing.
UNPROVEN_QUOTE = {'decision': 'block', 'reason': (
    'Reserved-wait check: the quoted words are not in your user\'s messages or a contract file. Correct or drop the '
    'quote and end with the same proposed-next: step; do not start it. This reminder supplies no new goal or '
    'authorization.')}


def _normalize_quote(text):
    return re.sub(r'\s+', ' ', text).strip()


def _readable_text(path, limit=262144):
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        with os.fdopen(descriptor, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return None  # checked on the open descriptor, so a swapped-in FIFO never blocks
            return stream.read(limit).decode('utf-8', errors='replace')
    except OSError:
        return None


def _instruction_texts(cwd):
    """The user's global instruction files and the repository's committed root contracts."""
    home = os.path.expanduser('~')
    codex_homes = {os.path.join(home, '.codex')}
    if os.environ.get('CODEX_HOME'):
        codex_homes.add(os.environ['CODEX_HOME'])
    paths = [os.path.join(home, '.claude', 'CLAUDE.md')] + [os.path.join(c, 'AGENTS.md') for c in sorted(codex_homes)]
    rules = os.path.join(home, '.claude', 'rules')
    try:
        paths += [os.path.join(rules, name) for name in sorted(os.listdir(rules))[:50] if name.endswith('.md')]
    except OSError:
        pass
    for path in paths:
        text = _readable_text(path)
        if text:
            yield text
    deadline = time.monotonic() + 1.0
    for name in ('AGENTS.md', 'CLAUDE.md', 'CODEOWNERS', '.github/CODEOWNERS'):
        text = _git(deadline, cwd, '--no-replace-objects', 'show', 'HEAD:' + name)
        if text:
            yield text[:262144]


def _session_prompts(path):
    """Genuine user prompts in the transcript tail, including messages absorbed mid-turn."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(descriptor, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return []
            size = os.fstat(stream.fileno()).st_size
            stream.seek(max(0, size - MERGE_TAIL_BYTES))
            data = stream.read(MERGE_TAIL_BYTES)
    except OSError:
        return []
    return list(_prompts_in(data.splitlines()))


def _quote_in_full_transcript(path, quote, deadline):
    """A user prompt anywhere in the transcript says the words; parse only lines that may contain them."""
    word = max(quote.split(), key=len)
    needles = {word.encode('utf-8'), json.dumps(word)[1:-1].encode('utf-8')}
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(descriptor, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return False
            for raw in stream:
                if time.monotonic() >= deadline:
                    return False
                if len(raw) > RECORD_SCAN or not any(needle in raw for needle in needles):
                    continue
                for prompt in _prompts_in([raw]):
                    if _said_outside_quotes(quote, prompt):
                        return True
    except OSError:
        return False
    return False


def _prompts_in(lines):
    """Genuine user prompts in transcript lines; a malformed record is skipped, never fatal."""
    for raw in lines:
        try:
            event = json.loads(raw)
            if not isinstance(event, dict) or event.get('isSidechain'):
                continue
            prompt = _user_prompt(event, legacy=True)
            if prompt is None and midtask_message_id(event):
                prompt = str(event['attachment'].get('prompt', ''))
        except Exception:
            continue
        if prompt:
            yield prompt


def _said_outside_quotes(quote, text):
    """The user's own words: not inside quoted material or a blockquote, and not negated before."""
    own = _normalize_quote('\n'.join(line for line in text.splitlines() if not line.lstrip().startswith('>')))
    start, seen = own.find(quote), 0
    while start >= 0 and seen < 50:
        seen += 1
        end = start + len(quote)
        # Quoted spans are at most 2,000 characters, so only a bounded window can hold one around
        # this occurrence; scanning the whole prompt could exceed the hook's time budget.
        left = max(0, start - QUOTE_WINDOW)
        window = own[left:end + QUOTE_WINDOW]
        inside = any(match.start() + left < start and end < match.end() + left
                     for match in QUOTED_SPAN.finditer(window))
        if not inside and not NEGATED.search(own[max(0, start - 16):start]):
            return True
        start = own.find(quote, start + 1)
    return False


def _choice_question(final):
    """A sentence that asks the user to choose between options."""
    own = '\n'.join(line for line in prose_lines(final) if not line.lstrip().startswith('>'))
    own = QUOTED_SPAN.sub(' ', own)
    return any(('?' in part or '？' in part) and OPTION_MARK.search(part)
               for part in re.split(r'(?<=[.。!！?？])\s+|(?<=[。！？])|\n', own))


def _names_work_beyond_advice(final, choosing):
    """Runnable work named in the final; advice on the choice the user is asked to make is not work."""
    if not choosing:
        return names_step(final)
    # A recommendation beside a choice the user is asked to make is advice on that choice: in the
    # observed design Q&A, rechecking it on every turn led the user to remove the hook.
    kept = [part for part in re.split(r'(?<=[。.!?！？])\s*|\n', final) if not ADVICE.search(part)]
    return names_step('\n'.join(kept))


# Provenance alone does not distinguish an instruction from a reservation.
# Unknown wording costs one advisory recheck. This never decides authority.
RESERVATION = re.compile(
    r'先别|不要|禁止|不得|不许|暂不|只(?:能|做|查|看|读|给|要)|暂停|停下|等(?:待)?我|'
    r'(?:由|让|需(?:要)?|待|经).{0,20}(?:确认|审批|审核|批准|决定|选择|同意|签字)|'
    r'我(?:来|会|要)?(?:确认|决定|选择|批准|拍板)|前给我看|我先\s*(?:review|看|审核)|'
    r"\b(?:do not|don['’]t|must not|never|only|(?:stop|pause)(?! (?:hook|button))|hold off|wait for|"
    r'no \w+ without (?:my )?(?:approval|confirmation)|(?:ask|check with) me before|'
    r'let me|i (?:will )?(?:choose|decide|approve)|decided by|requires? (?:\w+ )?approval)\b', re.I)
CONTINUE_CUE = re.compile(
    r'(?:不要|不得|不许|别)(?:停|暂停)|(?:不要等|无需|不用|不必|不需要).{0,10}(?:批准|审批|确认|同意)|'
    r"\b(?:do not|don['’]t|never|must not) (?:stop|pause)\b|"
    r"\b(?:do not wait for|don['’]t wait for|no need for|no) (?:my )?(?:approval|confirmation)\b", re.I)


def reserved_wait(final, values, payload):
    """Return an empty string for a supported wait, a correction for a weak quote, else None."""
    choosing = _choice_question(final)
    if _names_work_beyond_advice(final, choosing):
        return None  # runnable work the final names comes first
    reserved = [value for value in values if RESERVED_LINE.match(value)]
    if not reserved:
        if all(re.match(r'none\b', value, re.I) for value in values) and choosing:
            return ''
        return None
    if any(re.match(r'blocked:', value, re.I) and not RESERVED_LINE.match(value) for value in values):
        return None  # a free-form blocker beside it keeps its recheck
    quotes = []
    for value in reserved:
        match = RESERVED_QUOTE.search(value[:RESERVED_SCAN])
        quote = _normalize_quote(next((group for group in match.groups() if group is not None), '')) if match else ''
        if len(quote) < RESERVED_QUOTE_MIN:
            return RESERVED_MISSING
        quotes.append(quote)
    path = payload.get('transcript_path')
    cwd = payload.get('cwd') if isinstance(payload.get('cwd'), str) else os.getcwd()
    prompts = _session_prompts(path) if isinstance(path, str) and path else []
    contracts, deadline = None, time.monotonic() + 1.0
    for quote in quotes:
        if any(_said_outside_quotes(quote, prompt) for prompt in prompts):
            continue
        if contracts is None:
            contracts = [_normalize_quote(text) for text in _instruction_texts(cwd)]
        if any(quote in text for text in contracts):
            continue
        # A host that keeps no prompts (OpenCode) says so: a quote nobody can look up is not a wrong one.
        if payload.get('user_prompts') == 'unavailable':
            continue
        # A reservation made early in a long design conversation can sit before the tail.
        if not (isinstance(path, str) and path and _quote_in_full_transcript(path, quote, deadline)):
            return RESERVED_MISSING
    if any(not RESERVATION.search(CONTINUE_CUE.sub('', q)) for q in quotes):
        return decision_recheck(final, values)
    return ''


def with_close_conflicts(payload, result):
    """Join a contradicted `done —` close to the reminder that already fires, or block on it alone."""
    final = payload.get('last_assistant_message')
    if not isinstance(final, str) or not final.strip() or machine_artifact(final):
        return result
    close = session_close_recheck(payload, final, handoff_values(final))
    if not close:
        return result
    reason, waits = close
    if result and result.get('decision') == 'block':
        joined = result['reason'] + ' ' + reason
        # The reminder it joins may carry no style pointer (an announced step); a wait still needs one.
        if waits and 'handoff style' not in result['reason']:
            joined += style_note('If a decision goes back to the user instead')
        return dict(result, reason=joined)
    rest = 'the remaining work' if auto_continue() else 'only what the user asked for'
    return {'decision': 'block', 'reason': reason + ' Finish ' + rest + ' (stop a background task only '
            'if the request no longer needs its result) and close again, or '
            'end with the line that is true: the next action, proposed-next: blocked: <action> — <blocker>, or '
            'proposed-next: none — status only. This reminder supplies no new goal or authorization.'
            + (style_note('If a decision goes back to the user instead') if waits else '')}


RUN_TESTS = re.compile(
    r'(?:运行|执行|跑)(?:一下|一遍|完)?(?:本地|单元|回归|相关|全部|所有|自动化|的|\s){0,10}测试'
    r'|\b(?:run|rerun) (?:the )?(?:(?:local|unit|regression|all|relevant) ){0,3}tests?\b', re.I)
TEST_COMMAND = re.compile(
    r'^(?:pytest|python(?:3(?:\.\d+)?)?\s+(?:-m\s+(?:pytest|unittest)|\S*test\w*\.py)|'
    r'(?:make|go|cargo|npm|pnpm|yarn|bun|(?:\./)?gradlew)\s+(?:run\s+)?test|'
    r'node\s+--test|tox|npx\s+vitest)(?:\s|$)')
TEST_PREFIX = re.compile(
    r'^(?:cd[ \t]+[\w./-]+[ \t]*&&[ \t]*)?(?:[A-Za-z_]\w*=[\w./:-]*[ \t]+)*'
    r'(?:timeout\s+\d+[smh]?\s+)?(?:uv\s+run\s+)?')
TEST_NOTE = (' Check the requested tests against actual command results. Verify prior work first. '
             'Run only missing, authorized checks and repair failures in scope. Respect real refusals, '
             'approval gates and explicit stop or status limits.')


ASSUMED_ACCESS = re.compile(
    r'(?:^|[，。：\s]|我|当前|暂时|目前|由于|但|仓库)(?:没有|缺少|缺乏|无)'
    r'(?:相应|足够|操作|执行|访问|写入)?(?:权限|授权)|'
    r"\bI (?:lack|need|do not have|don['’]t have) (?:the )?(?:permission|access|authorization)\b", re.I)
ACCESS_NOTE = (' Check whether a tool actually refused this step or a rule reserves it. '
               'Respect genuine limits and continue independent authorized work.')
NON_RUN = re.compile(r'[;&|\n<>\x60$]|--(?:collect-?only|co|dry-run|no-run|just-print|help|version)\b|'
                     r'\s(?:-h|-run[ =]NONE)\b')
DENIAL = re.compile(r'permission (?:to [^\n]{1,200} )?denied|access denied|not permitted|read-only file system|'
                    r'HTTP 403|user rejected(?: command)?|rejected by user|无权限|权限不足|拒绝访问', re.I)
TEST_WAIVER = re.compile(
    r'(?:(?:不用|无需|不必|没必要|别)(?:再)?(?:运行|执行|跑)?|跳过)(?:本地|相关|全部)?测试|'
    r'\b(?:no need to|skip|need not)\s+(?:(?:re)?run )?(?:the )?(?:local )?tests?\b', re.I)


def needs_test_recheck(events, project, deadline=float('inf')):
    """Recognize simple successful test runs. A pipeline can hide the test exit status."""
    passed = refused = False
    for command, cwd, success, output in _turn_commands(events, project, deadline, follow_polls=True):
        if not isinstance(command, str):
            continue
        raw = command.strip()
        prefix = TEST_PREFIX.match(raw).group()
        command = raw[len(prefix):]
        if not TEST_COMMAND.match(command):
            if passed and cwd and project_edits(bash_write_targets(raw, cwd), project):
                passed = False
            continue
        # A failed assertion can quote a denial verbatim. Only a standalone
        # refusal can end this reminder, never a match inside test output.
        _, separator, body = output.partition('\nOutput:\n')
        refused = not success and DENIAL.fullmatch((body if separator else output).strip())
        command = re.sub(r'[ \t]+(?:2>&1|[12]?>>?[ \t]*[\w./-]+)', '', command)
        passed = (success and not NON_RUN.search(command) and 'no tests to run' not in output.lower()
                  and not re.search(r'--(?:collect-?only|co|dry-run|no-run)\b', prefix)
                  and not re.match(r'tox\s+(?:-l\b|--listenvs\b|-e\s*lint\b)', command)
                  and not (command.startswith('make ') and re.search(r'\s-n\b', command)))
    return not (passed or refused)


def outstanding_note(path, final, cwd):
    """Bounded hint for direct Codex test requests. Never certify a result or replay a command."""
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                return ''
            deadline = time.monotonic() + NOTE_BUDGET_SECONDS
            return _outstanding(latest_lines(stream, info.st_size, deadline), final, cwd, deadline)
    except (OSError, TypeError, ValueError, AttributeError):
        return ''


def _outstanding(lines, final, cwd, deadline):
    turn = []
    after_edit = None
    access = False
    claims_access = ASSUMED_ACCESS.search(final)
    for line in lines:
        try:
            event = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(event, dict) and event.get('type') in ('user', 'assistant'):
            return ''  # another host's transcript
        if not isinstance(event, dict) or event.get('isSidechain'):
            continue
        if event.get('type') == 'event_msg':
            prompt = _user_prompt(event, legacy=True)
            if prompt is not None:
                own = ' '.join(QUOTED_SPAN.sub('', line) for line in prose_lines(prompt))
                own = CONTINUE_CUE.sub('', own)
                if re.search(
                        r'只(?:查|说|问|汇报|看|报告)|暂停|停下|先别动|'
                        r'\b(?:status only|only report|(?:stop|pause)(?! (?:hook|button)))\b',
                        own, re.I):
                    return ''
                # Steering can add work without cancelling the original request.
                if READ_ONLY_QUESTION.search(own):
                    continue
                for part in re.split(r'[，,。.;；!！(（]', own):
                    request = RUN_TESTS.search(part)
                    waiver = TEST_WAIVER.search(part)
                    if waiver and (not request or waiver.start() < request.start()):
                        return ''
                    if not request:
                        continue
                    if SCOPE_ONLY.search(part) or RESERVATION.search(part):
                        return ''
                    project = cwd if isinstance(cwd, str) and cwd else os.getcwd()
                    return TEST_NOTE if needs_test_recheck(reversed(turn[:after_edit]), project, deadline) else ''
                if claims_access and REPAIR_REQUEST.search(own) and not SCOPE_ONLY.search(own):
                    access = True
                continue
            if isinstance(event.get('payload'), dict) and event['payload'].get('type') in CODEX_TURN_START:
                break
        if event.get('type') == 'compacted':
            break
        item = codex_completed_item(event)
        call = event.get('payload') if event.get('type') == 'response_item' else None
        if ((item and item.get('type') == 'FileChange') or
                (isinstance(call, dict) and call.get('type') in ('custom_tool_call', 'function_call')
                 and call.get('name') == 'apply_patch')):
            if after_edit is None:
                after_edit = len(turn)
        turn.append(event)
    if access and not any(not success and DENIAL.search(text) for _, _, success, text
                          in _turn_commands(reversed(turn), '', deadline)):
        return ACCESS_NOTE
    return ''


def delivery_reminder(payload):
    final = payload.get('last_assistant_message')
    if not isinstance(final, str) or not final.strip() or machine_artifact(final):
        return None
    values = handoff_values(final)
    if awaits_named_task(payload, final, values):
        return None
    actionable = handoff(final, actionable_only=True)
    path = payload.get('transcript_path')
    if not actionable:
        waiting = reserved_wait(final, values, payload) if values else None
        if waiting == '':
            return None
        note = outstanding_note(path, final, payload.get('cwd')) if isinstance(path, str) and path else ''
        if note:
            # Outstanding tests or unproven access mean the hand-back may not stand: no short reply.
            result = decision_recheck(final, values, offer=False)
            result['reason'] += note
            return result
        if waiting is not None:
            return waiting
    if values and not actionable:
        if waits_on_user(values) or asks_permission(final):
            return decision_recheck(final, values)
        if not (names_step(final) or hands_back(final)):
            return None
        # An announcement or hand-back request beside a status handoff still
        # needs the work evidence used below; a status-only explanation cannot
        # create a delivery task.
    # A declared next action triggers a recheck, never inferred authorization.
    # proposed_next applies the host retry guard and an owned per-user-turn claim.
    if actionable:
        return {'decision': 'block', 'reason': (
            'Delivery continuation reminder: a proposed-next: action is still declared. '
            'Recheck the active goal and current user scope before stopping. If that action is already '
            'authorized and runnable, execute it now instead of waiting for another continue message.' +
            rules_note('Continuation', 'Blockers', 'Scope limits', 'Status-only requests') +
            ' This reminder supplies no new goal or authorization.'
            # A continued stop may end on a hand-back that no second reminder can reach this turn.
            + style_note('If you hand a decision back after this recheck') + (
                ' ' + DISPATCH_STEP if any(SESSION_DISPATCH.search(value) for value in values
                                           if declares_action(value)) else ''))}
    path = payload.get('transcript_path')
    if not isinstance(path, str) or not path:
        return None
    cwd = payload.get('cwd')
    cwd = cwd if isinstance(cwd, str) else os.getcwd()
    try:
        summary = transcript(path, cwd)
    except TranscriptTruncated:
        summary = context_transcript(path, cwd)
        if not delivery_eligible(summary, cwd):
            if decision_due(final, summary, cwd):
                return decision_recheck(final, values)
            # A complete recent context can establish eligibility, but cannot
            # disprove evidence in the omitted session prefix.
            raise
    if decision_due(final, summary, cwd):
        return decision_recheck(final, values)
    if not delivery_eligible(summary, cwd):
        return None
    return {'decision': 'block', 'reason': (
        'Delivery handoff reminder: repair one proposed-next: line with the next action and scope, '
        'proposed-next: none — status only when there is no authorized next action, or '
        'proposed-next: done — <evidence> when every task is finished and nothing is pending or running'
        + (' (it is not: ' + running_note(payload) + ')' if running_note(payload) else '') + '. '
        'Preserve the active original goal, current user stop and requested output format. '
        'Do not invent work or authority, and do not ask the user to repair formatting. '
        'If already-authorized work remains and can be completed now, finish it instead of ending prematurely. '
        'An input you can look up yourself, or a choice you are already authorized to make and the evidence '
        'settles, is not a blocker; approval, access or a material tradeoff still is. '
        'This reminder supplies no new goal or authorization.')}


# Observed on Codex: after the continuation reminder, and after the decision recheck in the
# next turn, the agent stopped again with no tool call, once repeating the action with a reason
# the reminder rules out and once dropping the question for a status line; the host retry flag
# and the per-turn claim let both stops end the turn. In a replay of local transcripts, about half
# of such Codex re-stops were followed by the user pushing the agent to act, against under 1% on
# Claude Code, where they were background, orchestration or merge waits; so the check reads only
# Codex records. It reads transcript structure only: this hook's own reminder headers in Codex
# hook prompts, tool records and user prompts.
FIRST_REMINDERS = ('Delivery continuation reminder:', 'Decision recheck:')
RESTOP_HEADER = 'Re-stop check:'
CLEANUP_HEADER = 'Post-merge cleanup:'
# Match the object of the hold, not another branch or artifact kept after removal.
WORKTREE_OBJECT = r'\s+(?:(?:the|this|local|my|your)\s+){0,2}worktree\b'
WORKTREE_HOLD = re.compile(
    rf'\b(?:kept|keeping|keep|retained){WORKTREE_OBJECT}(?!\s+clean\b)'
    rf'|\b(?:leave|leaving|left){WORKTREE_OBJECT}\s+(?:in place|intact|alone|untouched|as is)\b'
    rf'|\bleave{WORKTREE_OBJECT}(?=[.!?]|$|\s+(?:because|as requested)\b)'
    r'|\bworktree\s+(?:(?:was |is )?(?:kept|retained)|stays|remains)\b(?!\s+clean\b)'
    r'|(?:保留|留着|禁止清理|不清理|未清理|没(?:有)?清理)(?:了|本地|当前|该|这个|的|\s){0,6}(?:worktree|工作树)'
    r'|(?:worktree|工作树)\s*(?:仍然|仍|暂时|继续|已|按要求)?(?:保留|留着|不清理|未清理|没(?:有)?清理)', re.I)
HOLD_NEGATION = re.compile(r"(?:\b(?:not|no|nothing|never)|n't|没(?:有)?|未|不再|不|无需|取消)\s*$", re.I)
CLEANUP_SOURCE_CHECK = (
    'Check the source of the worktree hold. A worker assignment can appear as a user message. '
    'Distinguish its temporary limits from earlier or relayed user instructions, which still apply. '
    'Respect binding contracts and other occupants. If unsure, keep the tree. If only an expired '
    'assignment limit remains, resume the original cleanup checks. Never repeat a scheduled cleanup. '
    'Report the outcome with one proposed-next: line.')
CODEX_HOOK_PROMPT = '<hook_prompt'
# A Plan item is rendered from the reply's own text, not a tool call.
CODEX_QUIET_ITEMS = {'Reasoning', 'AgentMessage', 'HookPrompt', 'Plan'}
CODEX_QUIET_RESPONSES = {'message', 'reasoning'}
CODEX_TURN_START = ('task_started', 'turn_started')
RESTOP_REMINDER = {'decision': 'block', 'reason': (
    RESTOP_HEADER + ' you stopped again right after this hook\'s reminder without a tool call beyond reading the guidance it named, and this stop '
    'still ends on the handoff that reminder answered. Rewording the same action, dropping or relabelling the '
    'proposed-next: line, replacing it with a status line, or giving a reason the reminder already rules out '
    'does not answer it, and quoting the request back is not a limit on it. If the step is authorized and '
    'runnable, run it now; respect explicit stop, planning-only and status-only requests. If a real blocker '
    'stands, end on proposed-next: blocked: reserved — 「<the user\'s or a contract\'s exact words that reserve '
    'it>」 (<where>), or proposed-next: blocked: refused — <the refusal a tool returned>. This is the last '
    'reminder in this user turn: the next stop ends it. '
    'This reminder supplies no new goal or authorization.')}


# A Stop prompt from this hook names this plugin's hooks.json in its run id and starts with one of
# this hook's reason heads: a reminder, or a note this hook puts in front of one. One Codex message
# can carry several prompts, each XML-escaped.
CODEX_PROMPT_ELEMENT = re.compile(r'<hook_prompt\b([^>]*)>(.*?)</hook_prompt>', re.S)
CODEX_STOP_RUN = re.compile(r'\bhook_run_id="stop:\d+:([^"]+)"')
OWN_STOP_HEADS = FIRST_REMINDERS + (RESTOP_HEADER, CLEANUP_HEADER, UNSUBMITTED_HEADER, 'Document closeout:',
                                    'Later-message recheck:', 'Handoff format check:')
# A header counts at the start of a reason or of a sentence after a note, never inside a name.
REASON_START = r'(?:^|[.!?。]\s+)'
FIRST_AT = re.compile(REASON_START + '(?:' + '|'.join(map(re.escape, FIRST_REMINDERS)) + ')')
CLEANUP_AT = re.compile(REASON_START + re.escape(CLEANUP_HEADER))
RESTOP_AT = re.compile(REASON_START + re.escape(RESTOP_HEADER))
# More handoff values than this are not verified one by one inside the Stop timeout.
RESTOP_VERIFIED_VALUES = 8


def _restop_record(event):
    """('feedback', text), 'reply', 'tool', 'boundary' or None for one Codex rollout record."""
    if not isinstance(event, dict):
        return None
    kind = event.get('type')
    if kind in ('user', 'assistant'):
        return 'boundary'  # a Claude Code transcript: this check does not apply there
    payload = event.get('payload') if isinstance(event.get('payload'), dict) else {}
    if kind == 'response_item':
        if payload.get('type') not in CODEX_QUIET_RESPONSES:
            return 'tool'
        if payload.get('type') == 'message' and payload.get('role') == 'user':
            parts = payload.get('content') if isinstance(payload.get('content'), list) else []
            text = ''.join(part['text'] for part in parts if isinstance(part, dict)
                           and part.get('type') == 'input_text' and isinstance(part.get('text'), str))
            return ('feedback', text) if text.lstrip().startswith(CODEX_HOOK_PROMPT) else 'boundary'
        if payload.get('type') == 'message' and payload.get('role') == 'assistant':
            return 'reply'
        return None
    if kind == 'event_msg':
        if _user_prompt(event, legacy=True) is not None or payload.get('type') in CODEX_TURN_START:
            return 'boundary'
        item = payload.get('item') if isinstance(payload.get('item'), dict) else {}
        if payload.get('type') in ('item_started', 'item_completed') and item.get('type') not in CODEX_QUIET_ITEMS:
            return 'tool'
        return None
    return 'boundary' if kind in ('turn_context', 'compacted') else None


CODEX_CALLS = {'function_call', 'custom_tool_call', 'local_shell_call'}
CODEX_CALL_OUTPUTS = {'function_call_output', 'custom_tool_call_output', 'local_shell_call_output'}
# A guidance read is one of these programs with only these options, every other word one of the
# files the reminder named by absolute path. Anything else is work: another program or option, and
# a pipe, redirection or expansion, which leaves a word that names no such file. The list is closed
# on purpose.
GUIDANCE_READERS = {
    'cat': (set('n'), set()),
    'head': (set(), set('n')),
    'tail': (set(), set('n')),
    'grep': (set('nEFiwHh'), set('ABCm')),
    'rg': (set('nFiwHN'), set('ABCm')),
}
SED_PRINT = re.compile(r'\d+(?:,\d+)?p')


def _guidance_files():
    """The files the reminders name: the rules file, the installed policy, the user's style file."""
    context = Path(__file__).resolve().parents[1] / 'agent-context'
    files = {os.path.realpath(context / 'stop-recheck.md'), os.path.realpath(context / 'session-policy.md')}
    style = handoff_style_config()[0]
    if style:
        files.add(os.path.realpath(str(style)))
    return files


def _named(word, files):
    return os.path.isabs(word) and os.path.realpath(word) in files


def _reads_only(words, files):
    """True when one simple command only reads named guidance files."""
    # A pattern is the one word not checked as a file: an operator or expansion there is work.
    if any(set(word) <= set('|&;<>()') or '$' in word or '`' in word for word in words):
        return False
    program, args = words[0], words[1:]
    if program == 'sed':
        return (len(args) >= 3 and args[0] == '-n' and SED_PRINT.fullmatch(args[1]) is not None
                and all(_named(word, files) for word in args[2:]))
    if program not in GUIDANCE_READERS:
        return False
    flags, valued = GUIDANCE_READERS[program]
    operands, index = [], 0
    while index < len(args):
        word = args[index]
        if word.startswith('-') and len(word) > 1:
            letters = word[1:]
            if letters.isdigit() and program in ('head', 'tail'):
                index += 1
                continue
            for position, letter in enumerate(letters):
                if letter in valued:
                    rest = letters[position + 1:]
                    if not rest:
                        index += 1
                        if index >= len(args) or not args[index].isdigit():
                            return False
                    elif not rest.isdigit():
                        return False
                    break
                if letter not in flags:
                    return False
            index += 1
            continue
        operands.append(word)
        index += 1
    if program in ('grep', 'rg'):
        operands = operands[1:]  # the pattern
    return bool(operands) and all(_named(word, files) for word in operands)


def _reads_guidance(item, files):
    """True when this command execution only reads the guidance the reminder named."""
    command = item.get('command')
    if (isinstance(command, list) and len(command) == 3 and isinstance(command[0], str)
            and os.path.basename(command[0]) in ('bash', 'zsh', 'sh') and command[1] in ('-lc', '-c')):
        command = command[2]
    if not isinstance(command, str) or not command.strip():
        return False
    for line in command.splitlines():
        try:
            lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
            lexer.whitespace_split = True
            lexer.commenters = ''  # a shell starts a comment only after a blank; a word stays whole
            words = list(lexer)
        except ValueError:
            return False
        simple = []
        for word in words + [';']:
            if word in ('&&', ';'):
                if simple and not _reads_only(simple, files):
                    return False
                simple = []
            else:
                simple.append(word)
    return True


def _only_guidance_reads(events):
    """True when the tool records after a reminder only read the guidance it named.

    Each command Codex completed must parse, by the closed grammar above, as reads of the named
    files, and there must be no more tool calls than completed commands: a call with no command of
    its own (a patch, a search) is work, and so is any input to a running shell. Rollouts that record
    no completed command keep the old rule: any tool record is work.

    This is a nudge, not a security boundary: a wrong answer costs one capped reminder that grants
    nothing, or the old behavior. So it reads the command as an agent following the reminder writes
    it, and does not model a command built to pass it (a look-alike program on the path, a search
    configuration file, an environment that changes how a reader parses its options)."""
    files = _guidance_files()
    commands, calls = 0, 0
    for event in events:
        payload = event.get('payload') or {}
        if event.get('type') == 'event_msg':
            item = payload.get('item') or {}
            if item.get('type') != 'CommandExecution' or not _reads_guidance(item, files):
                return False
            commands += payload.get('type') == 'item_completed'
        elif payload.get('type') in CODEX_CALLS:
            if 'write_stdin' in json.dumps([payload.get('name'), payload.get('input'), payload.get('arguments')]):
                return False
            calls += 1
        elif payload.get('type') not in CODEX_CALL_OUTPUTS:
            return False
    return 0 < commands and calls <= commands


def _own_stop_prompts(text):
    """The bodies of this hook's Stop prompts in one Codex user message."""
    manifest = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hooks.json'))
    bodies = []
    for attributes, body in CODEX_PROMPT_ELEMENT.findall(text):
        run = CODEX_STOP_RUN.search(attributes)
        if run and os.path.realpath(html.unescape(run.group(1))) == manifest:
            body = html.unescape(body).strip()
            if body.startswith(OWN_STOP_HEADS):
                bodies.append(body)
    return bodies


def restop_state(path, *, outstanding=False, final=''):
    """'capped' after the re-stop check ('progress' if new tools ran), 'reminded' when it drew its
    continuation or decision reminder. A worktree hold after a cleanup prompt gets a source check.
    Other tools normally end the check unless a direct request
    still lacks evidence."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(descriptor, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                return None
            # One byte more, so a window that starts exactly at a record keeps that record.
            start = max(0, info.st_size - MERGE_TAIL_BYTES - 1)
            stream.seek(start)
            tail = stream.read(MERGE_TAIL_BYTES + 1)
    except OSError:
        return None
    if start:
        tail = tail.partition(b'\n')[2]
    if CODEX_HOOK_PROMPT.encode() not in tail:
        return None  # no hook feedback in the window: skip the parse on every ordinary stop
    prompts, tools = [], []
    for raw in reversed(tail.splitlines()):
        try:
            event = json.loads(raw)
            record = _restop_record(event)
        except ValueError:
            continue
        if record == 'boundary':
            return None
        if record == 'tool':
            tools.append(event)
            continue
        if record == 'reply' and prompts:
            break  # the stop these prompts answered
        if isinstance(record, tuple):
            prompts.append(record[1])
    own = [body for text in prompts for body in _own_stop_prompts(text)]
    progress = tools and not _only_guidance_reads(tools)
    if any(RESTOP_AT.search(body) for body in own):
        return 'progress' if progress else 'capped'
    reminded = any(FIRST_AT.search(body) for body in own)
    if progress:
        return 'reminded' if outstanding and reminded else None
    if (any(CLEANUP_AT.search(body) for body in own)
            and any(not HOLD_NEGATION.search(final[max(0, m.start() - 16):m.start()])
                    for m in WORKTREE_HOLD.finditer(final))
            and not re.search(r'(?:^|\n)proposed-next: done — .+ cleanup-[0-9a-f]{12}$', final)):
        return 'combined' if reminded else 'cleanup'
    return 'reminded' if reminded else None


def restop_reminder(payload):
    """One bounded recheck after no progress or an unresolved direct request."""
    try:
        final = payload.get('last_assistant_message')
        path = payload.get('transcript_path')
        # A machine-shaped final is not exempt: the stop before it was not, or no reminder fired.
        if (not isinstance(final, str) or not final.strip()
                or not isinstance(path, str) or not path):
            return None
        outstanding = outstanding_note(path, final, payload.get('cwd'))
        state = restop_state(path, outstanding=outstanding, final=final)
        if not auto_continue():  # switched off since that reminder: only the cleanup part stands
            outstanding, state = '', {'combined': 'cleanup', 'reminded': None}.get(state, state)
        if state not in ('reminded', 'cleanup', 'combined'):
            return None
        values = handoff_values(final)
        # Only a proven reserved wait or an option-question status answer ends the turn here, as in
        # delivery_reminder: never beside a declared action. A quote of the user's words alone does
        # not: the observed re-stop quoted the request itself.
        # A done — or none — relabel is not proof the step ran; work delivered in the reply itself
        # costs one more reminder, and the cap then ends the turn.
        # A wait the session-close check contradicts is not proven either.
        if (values and len(values) <= RESTOP_VERIFIED_VALUES and not handoff(final, actionable_only=True)
                and not session_close_recheck(payload, final, values)
                and reserved_wait(final, values, payload) == ''):
            return None
        turn = stop_turn(payload)
        if turn is None or claim_notice(payload, 'delivery-restop', turn) is not True:
            return None
        source_check = ' ' + CLEANUP_SOURCE_CHECK if state in ('cleanup', 'combined') else ''
        if outstanding or state == 'cleanup':
            return {'decision': 'block', 'reason': RESTOP_HEADER + outstanding + source_check +
                    ' This is the last reminder in this user turn. It supplies no new goal or authorization.'}
        return dict(RESTOP_REMINDER, reason=RESTOP_REMINDER['reason'] + source_check)
    except Exception:  # advisory: a failed check never blocks
        return None


# A popup question is read without the transcript beside it, so the question carries one
# sentence of current state before the ask (the default handoff style: one decision per popup).
QUESTION_TOOLS = ('AskUserQuestion', 'question')


# Single-line quoted spans can hold question marks ('Save?', 「确认覆盖？」) that do not end the ask.
# Excluded opener characters prevent O(N^2) backtracking on long runs of unclosed openers.
POPUP_QUOTE = re.compile(
    r'「[^「」\n]*」|『[^『』\n]*』|“[^“”\n]*”|"[^"\n]*"|(?<!\w)\'[^\'\n]*\'|'
    r'(?<!`)(`+)(?!`)[^\n]*?(?<!`)\1(?!`)'
)
# A state sentence ends in 。！；; or an English period (outside dotted abbreviations like a.m./e.g.),
# or is a Chinese clause before ， that is not splitting an A，还是/或者 B choice ask.
STATE_STRONG_END = re.compile(r'[。！!；;]|(?<!\.[A-Za-z])(?<!\bvs)(?<!\betc)\.(?=\s)')
STATE_COMMA_END = re.compile(r'，')
CHOICE_COMMA_TAIL = re.compile(r'\s*(?:还是|或者)')
CJK_CHAR = re.compile(r'[\u3400-\u9fff\uf900-\ufaff]')


def _enough_state_words(context):
    words = re.sub(r'[\W_]+', '', context)
    return (len(words) >= 5 or len(CJK_CHAR.findall(words)) >= 4
            or (len(words) >= 4 and len(context.strip().split()) >= 2))


def has_state_sentence(text):
    """True when a state sentence (>=5 word characters or >=4 CJK characters) precedes the final ask."""
    masked = POPUP_QUOTE.sub(lambda match: match.group(0).translate(str.maketrans('?？', '  ')), text.rstrip())
    marks = [index for index, char in enumerate(masked) if char in '?？']
    ask_end = marks[-1] if marks else len(masked.rstrip('。！!；;.'))
    before = masked[:ask_end]
    strong = [match.start() for match in STATE_STRONG_END.finditer(before)]
    if strong:
        context = re.split(r'[?？]', before[:strong[-1]])[-1]
        return _enough_state_words(context)
    commas = [match.start() for match in STATE_COMMA_END.finditer(before)]
    valid = [pos for pos in commas if not CHOICE_COMMA_TAIL.match(before, pos + 1)]
    if not valid:
        return False
    context = re.split(r'[?？]', before[:valid[-1]])[-1]
    return _enough_state_words(context)


def question_context(payload):
    """Deny a popup question whose text is the bare ask, with no sentence of current state."""
    if not isinstance(payload, dict) or payload.get('tool_name') not in QUESTION_TOOLS:
        return None
    if handoff_style_config()[0]:
        return None  # the user's own style replaces the default one
    tool_input = payload.get('tool_input')
    questions = tool_input.get('questions') if isinstance(tool_input, dict) else None
    if not isinstance(questions, list):
        return None
    # Numbered, not quoted: the denial does not echo popup text into another output channel.
    bare = [index for index, item in enumerate(questions, 1)
            if isinstance(item, dict) and isinstance(item.get('question'), str)
            and not has_state_sentence(item['question'])]
    if not bare:
        return None
    return {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
            'permissionDecisionReason': (
                'Popup question check: question ' + str(bare[0]) + ' is only the ask. Start it with one '
                'sentence of current state or background (what is done, what this decides), then ask; put '
                'each option\'s cost in its description and the recommended option first. Retry the same '
                'tool with that text. This check grants no new goal or authorization.')}}


def main():
    if sys.argv[1] == 'paths':
        value = json.load(sys.stdin)
        print(json.dumps(paths(value if isinstance(value, dict) else {})))
    elif sys.argv[1] == 'command-directory':
        # The caller's pattern is a POSIX expression for grep and awk; Python spells its classes differently.
        folder = command_directory(json.load(sys.stdin)['tool_input']['command'], sys.argv[3],
                                   sys.argv[2].replace('[[:space:]]', r'\s'))
        if folder:
            print(folder)
    elif sys.argv[1] == 'transcript':
        path = sys.argv[2]
        if not os.path.isfile(path):
            return 1
        try:
            print(json.dumps(transcript(path, sys.argv[3] if len(sys.argv) > 3 else os.getcwd())))
        except TranscriptTruncated:
            # Discard partial evidence even for callers that inspect stdout
            # without propagating the subprocess failure status.
            print(json.dumps({'requested_skills': [], 'completed_skills': [], 'edit_paths': [],
                              'verifiable': False, 'truncated': True, 'prior_handoff': False,
                              'continuation_contract_visible': False}))
            return 1
    elif sys.argv[1] == 'headless-background':
        if not NON_INTERACTIVE_ENTRYPOINT.fullmatch(os.environ.get('CLAUDE_CODE_ENTRYPOINT', '')):
            return 0  # an interactive session hears nothing from this check, whatever its input
        try:
            raw = sys.stdin.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise ValueError('oversized input')
            result = headless_background(json.loads(raw))
            if result:
                print(json.dumps(result))
        except (OSError, ValueError, TypeError, IndexError, AttributeError):
            print(json.dumps({'systemMessage': 'Background task check unavailable: input could not be verified.'}))
    elif sys.argv[1] == 'auto-continue':
        import signal  # a config directory that hangs must not cost the caller its whole time limit
        signal.alarm(2)
        if not auto_continue():
            print(AUTO_CONTINUE_OFF)
    elif sys.argv[1] == 'question-context':
        try:
            raw = sys.stdin.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise ValueError('oversized input')
            result = question_context(json.loads(raw))
            if result:
                print(json.dumps(result))
        except (OSError, ValueError, TypeError, AttributeError):
            pass  # advisory: an unreadable input never blocks a question
    elif sys.argv[1] in ('proposed-next', 'extraction-overflow'):
        payload = {}
        try:
            raw = sys.stdin.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise ValueError('oversized input')
            payload = json.loads(raw)
            if isinstance(payload, dict):
                # Never raises: an unusable style file means the ASCII label alone.
                payload['_unlocalized_message'] = payload.get('last_assistant_message')
                payload['last_assistant_message'] = localize_label(
                    payload.get('last_assistant_message'), handoff_style_config()[1])
            result = (extraction_overflow(payload) if sys.argv[1] == 'extraction-overflow'
                      else with_context_notice(payload, proposed_next(payload)))
            if result:
                print(json.dumps(result))
        except TranscriptTruncated:
            result = stop_notice(payload, 'handoff-overflow',
                                 'Delivery handoff reminder unverified: transcript scan exceeded its bounded limit.')
            if sys.argv[1] == 'proposed-next':
                result = with_context_notice(payload, result)
            if result:
                print(json.dumps(result))
        except (OSError, ValueError, TypeError, IndexError, AttributeError):
            message = ('Skill workflow check incomplete: input or conversation history could not be verified. '
                       'This does not block your task.' if sys.argv[1] == 'extraction-overflow' else
                       'Delivery handoff reminder unavailable: input or transcript could not be verified.')
            print(json.dumps({'systemMessage': message}))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, IndexError):
        sys.exit(1)
