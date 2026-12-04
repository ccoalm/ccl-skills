#!/usr/bin/env python3
"""Normalize host hook inputs and transcript evidence, without executing tool text.

Codex shapes: openai/codex rust-v0.154.0 protocol/models.rs and
core/src/tools/context.rs. Code mode (an `exec` script wrapping tool calls) is
read only through its `event_msg` `item_completed` records, never the script
text. Unsupported evidence remains unverifiable.
"""
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import re
import shlex
import stat
import sys
import tempfile
from urllib.parse import unquote, urlparse

# Hook assets may be installed read-only; importing the optional state helper
# must not create bytecode beside them.
sys.dont_write_bytecode = True


class TranscriptTruncated(ValueError):
    """The bounded scan could not establish complete transcript evidence."""


def prose_lines(text):
    """Yield assistant prose lines, skipping fenced, quoted and indented text."""
    if not isinstance(text, str):
        return
    fence = None
    for line in text.splitlines():
        stripped = line.strip()
        match = re.match(r'^(`{3,}|~{3,})', stripped)
        if match:
            token = match[1]
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and stripped == token:
                fence = None
            continue
        if fence is not None or stripped.startswith('>') or line.startswith(('    ', '\t')):
            continue
        yield stripped


HANDOFF = re.compile(r'(?:[-*] )?(?:\*\*)?proposed-next:(?:\*\*)?\s*(.+)')
# One inline-code pair around the whole label, list marker and bold outside it.
CODE_WRAPPED = re.compile(r'((?:[-*] )?(?:\*\*)?)`(proposed-next:[^`]*)`((?:\*\*)?)')


def handoff_line(line):
    """Match a whole prose line as a handoff label, unwrapping inline code."""
    wrapped = CODE_WRAPPED.fullmatch(line)
    return HANDOFF.fullmatch(''.join(wrapped.groups()) if wrapped else line)


def handoff_values(text):
    """Return assistant handoff values, never quoted examples or fenced output."""
    values = []
    for stripped in prose_lines(text):
        match = handoff_line(stripped)
        if match and match[1].strip() and not match[1].strip().startswith('<'):
            values.append(match[1].strip())
    return values


def declares_action(value):
    """A handoff value that declares an action, not a status or a blocker."""
    return not re.fullmatch(r'(?:none(?:\s*[—–-]\s*.+)?|blocked:\s*.+)', value, re.IGNORECASE)


def handoff(text, actionable_only=False):
    """Recognize an assistant handoff, never quoted examples or fenced output."""
    return any(not actionable_only or declares_action(value) for value in handoff_values(text))


# A stop that waits on the user: a blocked handoff, a non-status "none" naming
# a wait for the user, or a last prose line asking permission. Matching is
# phrase-based so finished states ("PR approved", "tests confirm") stay quiet.
USER_WAIT = re.compile(
    r'^blocked:'
    r'|\b(?:await(?:s|ing)?|waiting (?:for|on)|pending)\s+(?:your|the user|user|the owner|owner|approval'
    r'|confirmation|a decision|decision|sign[- ]?off|input|reply|a resource|access|credentials)\b'
    r'|\b(?:approval|confirmation|decision|sign[- ]?off) (?:is )?(?:pending|needed|required)\b'
    r'|(?<!after )(?<!per )(?<!on )(?<!following )\byour (?:call|decision|approval|confirmation|go-ahead'
    r'|input|reply)\b|\b(?:up|over) to you\b'
    r'|\bneeds? (?:approval|confirmation|a decision|your|the owner|an owner|sign[- ]?off|access|credentials)\b'
    r'|待确认|待你(?:确认|决定|审批|批准|回复|选择)|等你|等待(?:你|用户|确认|审批|批准|授权|决定)|请你|请选择|需要你'
    r'|你来定|由你定|你定吧|由你决定|你决定|负责人未定|待审批|待批准|待授权', re.IGNORECASE)
PERMISSION_QUESTION = re.compile(
    r'(?:(?:^|[.;!:,—–-]\s*)(?:should|shall|may) I\b|\bcan I (?:proceed|continue|go ahead|start|merge|push)\b'
    r'|\b(?:do|would) you (?:want|like) me\b|\bwant me to\b'
    r'|\bok(?:ay)? to (?:merge|push|proceed|continue|go ahead|start|deploy)\b'
    r'|^(?:proceed|continue|go ahead)\b|\bgo ahead(?: and [^?？]{0,40})?(?=[?？])'
    r'|是否(?:继续|需要我|要我|合并|推送|提交|执行|开始)|需要我|请确认|你决定|您决定|由你决定|(?:^|我|[。，！；.!;,]\s*)继续'
    r'|继续吗|接着做|要不要我|要我(?:直接)?修复|可以吗|行吗'
    r'|(?<!已)(?<!已经)(?:推送|开\s*(?:MR|PR))[^。？?！!已]{0,40}吗)', re.IGNORECASE)
PERMISSION_REQUEST = re.compile(
    r'\blet me know if you(?:\'d| would)? (?:like|want) me to (?:continue|proceed|go ahead|push|merge)\b'
    r'|^要不要我[^。]*$', re.IGNORECASE)
# Requests that hand an input or a go-ahead back without a question mark:
# "please provide/specify X", "reply X and I will", "once you confirm, I'll".
HAND_BACK = re.compile(
    r'请(?:你|您)?(?:提供|给我|发我|告诉我|指定|明确|授权|注入|补充)'
    r'|(?:你|您)(?:回复|确认|同意|授权|批准|提供|指定)[^。！？!?]{0,40}(?:我就|我会|我再|我马上|即可|就能|就可以)'
    r'|(?:给我|发我)[^。！？!?]{0,60}(?:我就|就能|我马上|即可)|把[^。！？!?]{0,60}即可继续'
    r'|等(?:你|您)的?(?:确认|同意|授权|批准|回复|决定|指示)'
    r'|只需要?(?:你|您)?(?:确认|提供|指定|授权)'
    r'|\bplease (?:provide|send|share|specify|grant|authori[sz]e|confirm|approve)\b'
    r'|\b(?:once|after|when) you (?:confirm|approve|reply|send|provide|share|grant)\b[^.;!?]{0,80}'
    r'\bI(?:\'ll| will)\b'
    r'|^\W*(?:please )?(?:reply|respond|send me|give me|tell me)\b[^.;!?]{0,80}\band I(?:\'ll| will)\b',
    re.IGNORECASE)


# A final message that announces the agent's own next steps, or parks one on a
# decision nobody was asked for, has not finished the work it names.
ANNOUNCED_STEP = re.compile(
    r'\b(?:next|now|then),? (?:I|we)(?:\'ll| will| am going to|\'m going to)\b'
    r'|\bI(?:\'ll| will) (?:now|next|then|start|begin|proceed|continue|move on)\b'
    r'|^(?:next|now),? let me\b|^let me now\b'
    r'|\b(?:still )?needs? to (?:settle|decide|agree on|confirm) (?:a |the )?(?:budget|cost|spend|quota|cap|limit)\b'
    r'|接下来(?:我|先)?(?:会|将|要|去|就|再|先)|下一步(?:我)?(?:会|将|要|去|就|先)|先推进'
    r'|我(?:会|将|马上|这就|随后|接着)(?:去|来|再|先)?(?:推进|做|处理|执行|修|改|补|跑|运行|实现|开始|继续|提交|推送|验证|测试|检查)'
    r'|还需要(?:先)?(?:确定|确认|决定|商定)|需要先(?:确定|确认|决定)', re.IGNORECASE)
# Offers conditioned on the user are pleasantries or scope questions, not steps.
CONDITIONAL_OFFER = re.compile(r'\bif you\b|\blet me know\b|如果你|如需|如果需要|需要的话|要是你', re.IGNORECASE)


# A declared action that runs in its own session, worktree or agent. A modifier
# binds to the destination noun ("a new field in the session config" or "the
# new session's config" is not one), and "更新会话" or "另开一个文件" is not a new session.
SESSION_DISPATCH = re.compile(
    r'\b(?:new|fresh|separate|another|dedicated|its own|their own)\s+(?:[\w-]+\s+)?'
    r'(?:session|worktree|agent|chat|terminal)s?\b'
    r'(?!(?:\'s|’s)?\s+(?:config|configuration|table|token|cookie|id|state|timeout|store|cache|field|key|file'
    r'|variable|data|settings?|prompts?)\b)'
    r'|(?:(?<![更刷最重创])新的?|单独的?|独立的?|另一个|另外的?|另(?:开|起))[^。；！？，,]{0,8}?'
    r'(?:会话|worktree|工作树|终端|agent|智能体)'
    r'(?!(?:的)?(?:配置|超时|状态|表|记录|文件|变量|数据|设置|提示词|名称|文档))', re.IGNORECASE)
DISPATCH_STEP = (
    'The next step is meant to run in its own session, worktree or agent: when the current request and plan '
    'already authorize that step, launching that session is your action, not the user\'s; a preference for a '
    'fresh session changes where the step runs, not who starts it. An explicit stop, a planning-only or '
    'status-only request, or a later step the request never covered keeps the outcome this reminder already '
    'gives it (the stop, the status answer, or the next action named), not a launch. '
    'Load the dispatch owner first, then check every remaining step within that scope: one that already has a '
    'live agent or terminal working on it is left alone; one left part-way on a branch with no agent, or not '
    'started, gets a new session whose handoff points at the plan and its evidence; one already landed needs '
    'nothing. Launch only authorized steps whose preconditions are met and report an unmet one with its '
    'precondition. ')


def announces_steps(text):
    lines = [line for line in prose_lines(text) if line and not handoff_line(line)]
    # Conditions qualify their own sentence/semicolon clause. A separate
    # optional offer must not hide an unconditional step elsewhere on the line.
    clauses = (clause.strip('*_ ') for line in lines[-3:]
               for clause in re.split(r'[.;!?。；！？]', line))
    return any(ANNOUNCED_STEP.search(clause) and not CONDITIONAL_OFFER.search(clause)
               for clause in clauses)


def waits_on_user(values):
    return any(USER_WAIT.search(value) for value in values
               if not re.fullmatch(r'none\s*[—–-]\s*status only\.?', value, re.IGNORECASE))


INLINE_CODE = re.compile(r'`[^`]*`')
LIST_ITEM = re.compile(r'(?:[-*+]|\d+[.)])\s')
CJK = re.compile(r'[\u3000-\u303f\u3400-\u9fff\uff00-\uffef]')


def _prose_blocks(text):
    """(block, is_list_item) pairs: soft-wrapped lines join once per block; blank
    lines, handoff labels, headings and list markers start new blocks, and list
    markers are dropped ("1." must not end a clause, "1)" must not hide one)."""
    blocks, parts, item = [], [], False

    def flush():
        if parts:
            pieces = [parts[0]]
            for previous, line in zip(parts, parts[1:]):
                # A wrap between two CJK characters carries no space in the source.
                pieces += ['' if CJK.match(previous[-1:]) and CJK.match(line[:1]) else ' ', line]
            blocks.append((''.join(pieces), item))

    for line in prose_lines(text):
        starts = not line or handoff_line(line) or line.startswith('#') or LIST_ITEM.match(line)
        if not starts and parts:
            parts.append(line)
            continue
        flush()
        keep = bool(line) and not handoff_line(line)
        marker = LIST_ITEM.match(line) if keep else None
        parts, item = ([line[marker.end():] if marker else line] if keep else []), bool(marker)
    flush()
    return blocks


def hands_back(text):
    """True when the last three prose blocks hand an input or go-ahead back."""
    tagged, conditional = [], False
    for block, item in _prose_blocks(text):
        if item:
            # Items under a conditional introduction ending in a colon are optional.
            tagged.append((block, conditional))
            continue
        tagged.append((block, False))
        intro = block.rstrip('*_ ')
        # Only the clause that introduces the list decides whether its items are optional.
        conditional = bool(intro.endswith((':', '：'))
                           and CONDITIONAL_OFFER.search(re.split(r'[.;!?。；！？]', intro)[-1]))
    # Optional offers ("如需排查，请提供日志") qualify only their own clause, and
    # inline code is quoted text, not the agent's own request.
    return any(HAND_BACK.search(clause) and not CONDITIONAL_OFFER.search(clause)
               for block, optional in tagged[-3:] if not optional
               for clause in (part.strip() for part in re.split(r'[.;!?。；！？]', INLINE_CODE.sub(' ', block))))


def asks_permission(text):
    lines = [line for line in prose_lines(text) if line and not handoff_line(line)]
    if not lines:
        return False
    line = lines[-1]
    # Remove one terminal emphasis pair, including a question after a prose
    # prefix. Fixed marker choices keep malformed Markdown scans linear.
    for marker in ('***', '___', '**', '__', '*', '_'):
        if not line.endswith(marker):
            continue
        opening = line.rfind(marker, 0, len(line) - len(marker))
        if (opening >= 0 and not line[opening + len(marker)].isspace()
                and (opening == 0 or not (line[opening - 1].isalnum()
                                         or line[opening - 1] in '\\*_'))):
            line = line[:opening] + line[opening + len(marker):-len(marker)]
            break
    # Test terminal punctuation once, rather than rescanning the remaining
    # suffix for every permission phrase in an unpunctuated long line.
    return bool((line.endswith(('?', '？')) and PERMISSION_QUESTION.search(line))
                or PERMISSION_REQUEST.search(line))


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
    # Bound both event count and bytes, including a hostile oversized JSONL line.
    remaining = 16 * 1024 * 1024
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError('transcript is not a regular file')
        if metadata.st_size > remaining:
            raise TranscriptTruncated()
        for _ in range(20000):
            limit = min(remaining, 1024 * 1024)
            if limit <= 0:
                if stream.read(1):
                    raise TranscriptTruncated()
                return
            line = stream.readline(limit + 1)
            if not line:
                return
            if len(line) > limit:
                raise TranscriptTruncated()
            remaining -= len(line)
            yield line.decode('utf-8', errors='replace')
        if stream.read(1):
            raise TranscriptTruncated()


def absolute(path, cwd):
    return os.path.realpath(os.path.join(cwd, path))


def candidate_paths(path, cwd):
    joined = os.path.join(cwd, path)
    resolved = os.path.realpath(joined)
    stripped = joined.rstrip('/')
    leaf = os.path.basename(stripped)
    if not stripped or leaf in ('', '.', '..'):
        return [resolved]
    entry = os.path.join(os.path.realpath(os.path.dirname(stripped)), leaf)
    return [entry] if entry == resolved else [entry, resolved]


def paths(payload):
    tool = payload.get('tool_name')
    args = payload.get('tool_input')
    args = args if isinstance(args, dict) else {}
    cwd = payload.get('cwd') or os.getcwd()
    cwd = cwd if isinstance(cwd, str) else os.getcwd()
    found = []
    malformed = False
    if tool == 'apply_patch':
        patch = args.get('command', args.get('patchText', args.get('input')))
        if not isinstance(patch, str):
            return {'paths': [], 'malformed_patch': True}
        # Patch framing splits on LF/CRLF only. Other Unicode separators are
        # filename characters and must not hide a symlinked protected target.
        lines = [line[:-1] if line.endswith('\r') else line
                 for line in patch.strip().split('\n')]
        if len(lines) < 3 or lines[0] != '*** Begin Patch' or lines[-1] != '*** End Patch':
            return {'paths': [], 'malformed_patch': True}
        operation = None
        for line in lines[1:-1]:
            match = re.fullmatch(r'\*\*\* (Add|Update|Delete) File: (.+)', line)
            move = re.fullmatch(r'\*\*\* Move to: (.+)', line)
            if match:
                operation = match[1]
                found.append(match[2])
            elif move and operation == 'Update':
                found.append(move[1])
            elif line.startswith('*** ') and line != '*** End of File':
                malformed = True
        malformed = malformed or not found or any(not p.strip() or '\x00' in p for p in found)
    else:
        for key in ('file_path', 'notebook_path', 'path'):
            value = args.get(key)
            if isinstance(value, str) and value and '\x00' not in value:
                found.append(value)
                break
    return {'paths': list(dict.fromkeys(c for p in found for c in candidate_paths(p, cwd))),
            'malformed_patch': malformed}


SHELL_WRAPPERS = frozenset(('sudo', 'env', 'command', 'nohup', 'time', 'exec', 'builtin'))
SHELL_SEPARATORS = frozenset(';&|()')
SHELL_REDIRECTS = frozenset('<>&|')
INTERPRETER = re.compile(r'(?:python[0-9.]*|node|ruby)\Z')
# A path argument is a string literal (groups 1-2) or a bare identifier
# (group 3) that the code bound to a literal earlier. The identifier must be
# the whole argument: `p + '.bak'` names another file.
_LITERAL = r"""\s*(?:(['"])([^'"\n]+)\1|([A-Za-z_]\w*)\b(?=\s*[,)]))"""
_WRITE_MODE = r"""\(\s*(?:mode\s*=\s*)?['"][rbt]*[wxa+]"""
# The call parenthesis may follow whitespace or a backslash line continuation.
_CALL = r"""(?:\s|\\\n)*\("""
# Only the path a write call writes to is a target: a path that is merely
# read in the same code (or the same statement) never is.
WRITE_CALLS = tuple(re.compile(pattern) for pattern in (
    r"""\bopen\(""" + _LITERAL + r"""\s*,\s*(?:mode\s*=\s*)?['"][rbt]*[wxa+]""",
    r"""\bPath\(""" + _LITERAL + r"""\s*\)\s*\.(?:(?:write_text|write_bytes|touch|unlink)""" + _CALL + r"""|open""" + _WRITE_MODE + ')',
    r"""\b(?:writeFile|appendFile|unlink|rm)(?:Sync)?\(""" + _LITERAL,
    r"""\bFile\.write\(""" + _LITERAL,
    r"""\bos\.(?:remove|unlink)\(""" + _LITERAL,
    r"""\b(?:shutil\.(?:copy\w*|move)|os\.(?:replace|rename))\([^,()]+,""" + _LITERAL,
))
# `p.write_text(...)` writes the path only when `p` is bound to `Path(literal)`.
PATH_METHOD_CALL = re.compile(
    r"""(?<![\w.])([A-Za-z_]\w*)\s*\.(?:(?:write_text|write_bytes|touch|unlink)""" + _CALL + r"""|open""" + _WRITE_MODE + ')')
# Every binding of a name, literal or not; the nearest one before a call decides.
_BINDING = re.compile(
    r"""(?:^|(?<=[\n;]))[ \t]*(?:(?:const|let|var)[ \t]+)?([A-Za-z_]\w*)[ \t]*"""
    r"""(?:(?://|\*\*|>>|<<|[-+*/%&|^@])=|=(?!=))[ \t]*([^\n;]*)"""
    r"""|\bfor[ \t]+([A-Za-z_]\w*)[ \t]+in\b|\bas[ \t]+([A-Za-z_]\w*)\b""")
_BOUND_LITERAL = re.compile(r"""(Path\(\s*)?(['"])([^'"\n]+)\2(?(1)\s*\))\s*(?:#.*|//.*)?""")
HEREDOC = re.compile(r"""<<(-?)[ \t]*(['"]?)([A-Za-z_][\w.-]*)\2""")
# Shell metacharacters inside quotes are word characters. They are swapped for
# private-use stand-ins before tokenizing, so a quoted '>' never reads as a
# redirection, and swapped back in each word afterwards.
_METACHARACTERS = ';&|<>()'
_HIDE = {ord(char): 0xE000 + index for index, char in enumerate(_METACHARACTERS)}
_SHOW = {value: key for key, value in _HIDE.items()}


def _live_syntax(line, comment='#'):
    """Scan text: a per-character mask (True = unquoted, unescaped code) and the
    index where the first unquoted comment starts (the length when none).

    Quotes span lines, so a multi-line string stays text; a comment ends at
    its newline.
    """
    live, quote, escaped, commented, first = [], None, False, False, len(line)
    quotes = ('"', "'", '`') if comment == '//' else ('"', "'")
    for index, char in enumerate(line):
        if commented:
            commented = char != '\n'
            live.append(False)
        elif escaped:
            escaped = False
            live.append(False)
        elif quote:
            if char == '\\' and quote != "'":
                escaped = True
            elif char == quote:
                quote = None
            live.append(False)
        elif char == '\\':
            escaped = True
            live.append(False)
        elif char in quotes:
            quote = char
            live.append(False)
        elif line.startswith(comment, index) and (comment != '#' or not index or line[index - 1] in ' \t\n;&|()'):
            commented, first = True, min(first, index)
            live.append(False)
        else:
            live.append(True)
    return live, first


def _heredocs(command):
    """Cut heredoc bodies out of the command; each operator keeps a placeholder.

    Only a live operator counts: `<<` inside quotes or a comment is text.
    """
    lines, bodies, out, index = command.split('\n'), [], [], 0
    while index < len(lines):
        line = lines[index]
        live = _live_syntax(line)[0]
        pending = []

        def mark(match):
            if not live[match.start()] or match.start() and line[match.start() - 1] == '<':
                return match[0]
            pending.append((match[1] == '-', match[3]))
            return '<< __ccl_heredoc_%d' % (len(bodies) + len(pending) - 1)
        out.append(HEREDOC.sub(mark, line))
        index += 1
        for strip, delimiter in pending:
            body = []
            while index < len(lines) and (lines[index].lstrip('\t') if strip else lines[index]) != delimiter:
                body.append(lines[index])
                index += 1
            index += 1
            bodies.append('\n'.join(body))
    return '\n'.join(out), bodies


def _shell_text(text):
    """Unquoted newlines become ';'; quoted or escaped metacharacters are hidden.

    An unquoted '#' that starts a word comments out the rest of its line.
    """
    out, quote, escaped, comment = [], None, False, False
    for char in text:
        if comment:
            if char != '\n':
                continue
            comment = False
        if escaped:
            escaped = False
            char = char.translate(_HIDE)
        elif char == '\\' and quote != "'":
            escaped = True
        elif quote:
            quote = None if char == quote else quote
            char = char.translate(_HIDE) if quote else char
        elif char in ('"', "'"):
            quote = char
        elif char == '#' and (not out or out[-1] in ' \t;&|()'):
            comment = True
            continue
        elif char == '\n':
            char = ';'
        out.append(char)
    return ''.join(out)


def _target(word, cwd):
    """Absolute path of a literal word; None when it is not literal, or relative
    to a directory the parser could not follow (cwd None)."""
    if not word or '$' in word or '`' in word or '\x00' in word or word == '/dev/null':
        return None
    word = os.path.expanduser(word)
    if cwd is None and not os.path.isabs(word):
        return None
    return absolute(word, cwd or '/')


def _operands(args, takes_value=()):
    found, skip = [], False
    for arg in args:
        if skip:
            skip = False
        elif arg in takes_value:
            skip = True
        elif not arg.startswith('-') or arg == '-':
            found.append(arg)
    return found[:MAX_TARGETS]


def _indent(code, position):
    """Leading-whitespace width of the line holding `position`."""
    line = code[code.rfind('\n', 0, position) + 1:position]
    return len(line) - len(line.lstrip(' \t'))


def _bindings(code, live):
    """name -> [(position, indent, literal path or None, bound through Path())] in code order."""
    found = {}
    for match in _BINDING.finditer(code):
        if match[1]:
            name, start = match[1], match.start(1)
            # Only a plain `=` keeps a literal; `+=` and the like rebind to an unknown value.
            plain = code[match.end(1):match.start(2)].strip() == '='
            literal = _BOUND_LITERAL.fullmatch(match[2].strip()) if plain else None
        else:
            name, start, literal = match[3] or match[4], match.start(), None
        if live[start]:
            found.setdefault(name, []).append((start, _indent(code, start), literal[3] if literal else None,
                                               bool(literal and literal[1])))
    return found


def _resolve(name, position, bindings, code, need_path=False):
    """The literal path `name` holds at `position`, or None when that is not certain.

    The nearest straight-line binding before the call decides. A binding
    deeper than the call (a branch, a function or loop body) before it makes
    the value depend on control flow this scan does not follow, so the name is
    unknown until a later binding at the call's depth or shallower settles it.
    Bindings after the call do not change its value.
    """
    depth, nearest = _indent(code, position), None
    for start, indent, literal, through_path in bindings.get(name, ()):
        if start >= position:
            break
        nearest = None if indent > depth else (literal, through_path)
    if nearest is None or nearest[0] is None or need_path and not nearest[1]:
        return None
    return nearest[0]


def _code_targets(code, cwd, comment):
    """Write-call targets in inline code. A call counts only where it is live
    code: one inside a comment or a string literal is text. A bare identifier
    resolves through its nearest preceding binding, and only to a literal."""
    live = _live_syntax(code, comment)[0]
    bindings = None

    def words():
        nonlocal bindings
        for pattern in WRITE_CALLS:
            for match in pattern.finditer(code):
                if not live[match.start()]:
                    continue
                if match[2]:
                    yield match[2]
                    continue
                if bindings is None:
                    bindings = _bindings(code, live)
                yield _resolve(match[3], match.start(), bindings, code)
        for match in PATH_METHOD_CALL.finditer(code):
            if live[match.start()]:
                if bindings is None:
                    bindings = _bindings(code, live)
                yield _resolve(match[1], match.start(), bindings, code, need_path=True)
    return [_target(word, cwd) for word in itertools.islice(words(), MAX_TARGETS) if word]


MAX_TARGETS = 256  # bounds the path work one command can cause
MAX_VARIABLES = 64  # shell variables followed for `cd`; later ones stay unknown
DRY_RUN = re.compile(r'--dry-run\Z|-[a-zA-Z]*n[a-zA-Z]*\Z')


def _segment(words, cwd, bodies, depth, variables=None):
    """Write targets of one simple command; returns (targets, cwd for later segments).

    `variables` holds shell variables an earlier assignment-only command in the
    same command line set to a literal word (None when not literal); only `cd`
    reads them.
    """
    variables = {} if variables is None else variables
    args, targets, heredoc, index = [], [], None, 0
    while index < len(words):
        word = words[index]
        # Operators are recognised on the raw token, where a quoted metacharacter
        # is still hidden; every word is shown again only after that test.
        if word and set(word) <= SHELL_REDIRECTS and ('<' in word or '>' in word):
            following = (words[index + 1] if index + 1 < len(words) else '').translate(_SHOW)
            if word in ('<<', '<<-'):
                match = re.fullmatch(r'__ccl_heredoc_(\d+)', following)
                heredoc = bodies[int(match[1])] if match and int(match[1]) < len(bodies) else heredoc
            elif '>' in word and not following.isdigit() and following != '-' and len(targets) < MAX_TARGETS:
                targets.append(_target(following, cwd))
            if args and args[-1].isdigit():
                args.pop()  # file-descriptor number, not an operand
            index += 2
            continue
        args.append(word.translate(_SHOW))
        index += 1
    assignments = []
    while args and re.fullmatch(r'[A-Za-z_]\w*=.*', args[0], re.S):
        assignments.append(args.pop(0).partition('='))
    if not args:
        # Assignment-only command: the values persist for later commands.
        for name, _, value in assignments:
            if name in variables or len(variables) < MAX_VARIABLES:  # bounds the copies groups keep
                variables[name] = value if value and not set(value) & set('$`\x00') else None
    while args and os.path.basename(args[0]) in SHELL_WRAPPERS:
        wrapper = os.path.basename(args.pop(0))
        while args and (args[0].startswith('-') or re.fullmatch(r'[A-Za-z_]\w*=.*', args[0], re.S)):
            option = args.pop(0)
            if wrapper == 'env' and (option == '-C' or option.startswith('--chdir')):
                # The wrapped command runs from a directory this parser does not
                # track; its operands could resolve anywhere, so none counts.
                return targets, cwd
            if wrapper == 'command' and re.fullmatch(r'-[pvV]*[vV][pvV]*', option):
                return targets, cwd  # `command -v/-V` looks the name up; nothing runs
            if option in ('-u', '-g', '-C', '-h', '-p', '-U', '-D'):
                args = args[1:]  # wrapper option value, e.g. sudo -u root
    if not args:
        return targets, cwd
    name, rest = os.path.basename(args[0]), args[1:]
    if name == 'cd':
        while rest and re.fullmatch(r'-[LPe]+', rest[0]):
            rest = rest[1:]  # -P/-L choose how symlinks resolve, not where (-@ may fail: unknown)
        rest = rest[1:] if rest[:1] == ['--'] else rest
        if not rest:
            return targets, os.path.realpath(os.path.expanduser('~'))
        bound = re.fullmatch(r'\$(?:([A-Za-z_]\w*)|\{([A-Za-z_]\w*)\})', rest[0])
        if bound and len(rest) == 1:
            rest = [variables.get(bound[1] or bound[2]) or '$']  # an unknown value stays unknown
        # A directory this parser cannot follow (a variable, `-`, a command
        # substitution) is unknown, not unchanged: later relative words then
        # name no target rather than one in the old directory.
        return targets, (_target(rest[0], cwd) if len(rest) == 1 and rest[0] != '-' else None)
    if name == 'git' and rest[:1] in (['mv'], ['rm']):
        if not any(DRY_RUN.match(arg) for arg in rest[1:] if not arg.startswith('--') or arg == '--dry-run'):
            operands = _operands(rest[1:])
            targets += [_target(word, cwd) for word in operands]
            destination = _target(operands[-1], cwd) if rest[0] == 'mv' and len(operands) > 1 else None
            if destination and (operands[-1].endswith('/') or os.path.isdir(destination)):
                targets += [os.path.join(destination, os.path.basename(source.rstrip('/')))
                            for source in operands[:-1]]
    elif name == 'tee':
        targets += [_target(word, cwd) for word in _operands(rest)]
    elif name in ('sed', 'perl'):
        flags = 'nrEsuz' if name == 'sed' else 'a-zA-Z'
        inplace = any(arg in ('--in-place',) or arg.startswith('--in-place=')
                      or re.fullmatch('-[' + flags + ']*i.*', arg, re.S) for arg in rest)
        if inplace:
            scripted = any(re.match(r'-[ef]|--(?:expression|file)\b', arg) for arg in rest)
            files = [word for word in _operands(rest, ('-e', '-f', '--expression', '--file')) if word]
            targets += [_target(word, cwd) for word in (files if scripted else files[1:])]
    elif name == 'rsync' and any(DRY_RUN.match(arg) for arg in rest
                                 if not arg.startswith('--') or arg == '--dry-run'):
        pass  # a dry run writes nothing
    elif name in ('cp', 'mv', 'install', 'ln', 'rsync'):
        # Option arities differ per command: rsync -t preserves times, while
        # for the others -t names the target directory.
        directory_flags = () if name == 'rsync' else ('-t', '--target-directory')
        values = {'rsync': ('-e', '--rsh'), 'install': ('-m', '-o', '-g', '-S', '-t')}.get(name, ('-S', '-t'))
        directory = next((rest[i + 1] for i, arg in enumerate(rest[:-1])
                          if arg in directory_flags), None)
        operands = _operands(rest, values)
        sources = operands if directory else operands[:-1]
        destination = directory or (operands[-1] if len(operands) > 1 else None)
        resolved = _target(destination, cwd) if destination and ':' not in destination else None
        if resolved and (directory or destination.endswith('/') or os.path.isdir(resolved)):
            targets += [os.path.join(resolved, os.path.basename(source.rstrip('/'))) for source in sources]
        elif resolved:
            targets.append(resolved)
        if name == 'mv':
            targets += [_target(source, cwd) for source in sources]  # a move removes its source
    elif name in ('touch', 'truncate', 'rm', 'unlink'):
        values = {'truncate': ('-s', '--size', '-r', '--reference'), 'touch': ('-r', '-d', '-t')}.get(name, ())
        targets += [_target(word, cwd) for word in _operands(rest, values)]
    elif name in ('bash', 'sh', 'zsh') and '-c' in rest and depth < 1:
        position = rest.index('-c')
        # -n parses without running: nothing is written.
        if position + 1 < len(rest) and not any(re.fullmatch(r'-[a-zA-Z]*n[a-zA-Z]*', arg)
                                                 for arg in rest[:position]):
            targets += bash_write_targets(rest[position + 1], cwd, depth + 1)
    elif INTERPRETER.fullmatch(name):
        flag = next((i for i, arg in enumerate(rest) if arg in ('-c', '-e', '--eval')), None)
        code = rest[flag + 1] if flag is not None and flag + 1 < len(rest) else heredoc
        if code:
            targets += _code_targets(code, cwd, '//' if name == 'node' else '#')
    return targets, cwd


def bash_write_targets(command, cwd, depth=0):
    """Literal files a shell command would write; never evaluates the command.

    Best effort on the quiet side: unrecognised forms, words carrying `$` or
    backticks, and anything shlex cannot tokenize yield no target.
    """
    if not isinstance(command, str) or not command or len(command) > 65536:
        return []
    text, bodies = _heredocs(command)
    lexer = shlex.shlex(_shell_text(text), posix=True, punctuation_chars=_METACHARACTERS)
    lexer.whitespace_split = True
    lexer.commenters = ''
    try:
        tokens = list(lexer)
    except ValueError:
        return []
    # A `cd` reaches later commands only in the same shell: a `( ... )` group
    # restores the directory when it closes, and every member of a pipeline
    # runs in its own subshell.
    split = []
    for token in tokens:
        parts = re.findall(r'&>>?|>\||>>?&?|<<<|<<-?|<&|<>|<|&&|\|\||\|&|[;&|()]', token) \
            if token and set(token) <= set(_METACHARACTERS) else []
        split += parts if parts and ''.join(parts) == token else [token]
    tokens = split
    # Shell variables follow the same scoping: a pipeline member or a `( ... )`
    # group sets them in a subshell, which the rest of the line never sees.
    found, segment, saved, piped, variables = [], [], [], False, {}
    for token in tokens + [';']:
        if len(found) >= MAX_TARGETS:
            break
        if not (token and set(token) <= SHELL_SEPARATORS):
            segment.append(token)
            continue
        pipe = '|' in token.replace('||', '')
        subshell = piped or pipe
        targets, moved = _segment(segment, cwd, bodies, depth, dict(variables) if subshell else variables)
        found += targets
        if not subshell:
            cwd = moved
        piped, segment = pipe, []
        for char in token:
            if char == '(':
                saved.append((cwd, dict(variables)))
            elif char == ')' and saved:
                cwd, variables = saved.pop()
    return list(dict.fromkeys(path for path in found if path))[:MAX_TARGETS]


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


def successful_output(value):
    if not isinstance(value, str):
        return False
    header, separator, body = value.partition('\nOutput:\n')
    return bool(separator and body.strip()
                and re.search(r'^Process exited with code 0$', header, re.M)
                and not re.search(r'^Process running with session ID ', header, re.M)
                and 'Warning: truncated output' not in value)


def codex_completed_item(event):
    """A finished Codex action (`event_msg` `item_completed`), or None.

    Code mode records the call itself as an `exec` script, which can name calls
    that never ran; this record carries only what the host executed.
    """
    payload = event.get('payload') if event.get('type') == 'event_msg' else None
    if not isinstance(payload, dict) or payload.get('type') != 'item_completed':
        return None
    item = payload.get('item')
    return item if isinstance(item, dict) and item.get('status') == 'completed' else None


def codex_shell_command(argv):
    """The command string of a `<shell> -c|-lc <command>` argv, else None."""
    if (isinstance(argv, list) and len(argv) == 3 and all(isinstance(part, str) for part in argv)
            and os.path.basename(argv[0]) in ('bash', 'sh', 'zsh') and argv[1] in ('-c', '-lc')):
        return argv[2]
    return None


def codex_directory(value, fallback):
    """The command's directory; None when the record names one that is unusable."""
    if value is None:
        return fallback
    if isinstance(value, str) and '\x00' in value:
        return None
    if isinstance(value, str) and value.startswith('file://'):
        try:
            parsed = urlparse(value)
        except ValueError:
            return None
        if parsed.netloc in ('', 'localhost') and parsed.path.startswith('/'):
            value = unquote(parsed.path)
    if isinstance(value, str) and value.startswith('/') and '\x00' not in value:
        return value
    return None


def compact_boundary(event):
    """Only native top-level records identify a context reset."""
    return (not event.get('isSidechain') and
            ((event.get('type') == 'system' and event.get('subtype') == 'compact_boundary')
             or (event.get('type') == 'compacted' and isinstance(event.get('payload'), dict))))


def midtask_message_id(event):
    """Identify a person's message the host absorbed into a running turn.

    Such a message has no turn start of its own, so nothing prompts a reply to it.
    Claude Code records it as a queued_command attachment. Peer agents and task
    notifications carry another origin or mode; headless input has no origin.
    """
    if event.get('type') != 'attachment' or event.get('isSidechain'):
        return None
    attachment = event.get('attachment')
    if not isinstance(attachment, dict) or attachment.get('type') != 'queued_command':
        return None
    origin = attachment.get('origin')
    if attachment.get('commandMode') != 'prompt' or (
            origin is not None and (not isinstance(origin, dict) or origin.get('kind') != 'human')):
        return None
    value = attachment.get('source_uuid')
    return value if isinstance(value, str) and value else None


# Tool calls an agent may make after such a message before any prose counts as
# carrying on without replying. Measured on real sessions: about a third of these
# messages get prose first, and 5% wait for this many calls. Those are mostly
# real requests, and it fires about once in ten sessions; a limit of 5 fires four
# times as often.
MIDTASK_SILENT_CALLS = 10


def track_midtask_replies(event, waiting, silent):
    """Move a message to silent once enough tool calls pass with no prose at all."""
    message = event.get('message')
    content = message.get('content') if isinstance(message, dict) else None
    for item in content if isinstance(content, list) else []:
        if not isinstance(item, dict):
            continue
        if item.get('type') == 'text' and str(item.get('text', '')).strip():
            waiting.clear()
        elif item.get('type') == 'tool_use':
            for key in list(waiting):
                waiting[key] += 1
                if waiting[key] >= MIDTASK_SILENT_CALLS:
                    silent.append(key)
                    del waiting[key]


# Only a short standalone follow-up qualifies. Extra scope or instructions
# belong to the user and are never stripped to manufacture an action request.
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


def summarize(lines, cwd, current=False):
    requested, completed, edited = set(), set(), set()
    midtask, silent = {}, []
    pending = {}
    pending_reads, coverage, sources = {}, {}, {}
    pending_visibility = set()
    contract = continuation_contract()
    contract_visible = False
    prior_handoff = False
    previous_investigation = remedy_due = False
    verifiable = current
    invalid = False
    unverifiable_reads = False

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
        if compact_boundary(event):
            # Completed audit evidence survives; pending requests and partial
            # coverage must never be joined across a native context reset.
            previous_investigation = remedy_due = False
            request_kind = worked_request = None
            pending.clear()
            pending_reads.clear()
            pending_visibility.clear()
            coverage.clear()
            continue
        if current and event.get('isSidechain'):
            continue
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
    return {'requested_skills': sorted(requested), 'completed_skills': sorted(completed),
            'edit_paths': sorted(edited), 'verifiable': verifiable and not invalid and not unverifiable_reads,
            'unverifiable_reads': unverifiable_reads, 'silent_midtask': silent,
            'prior_handoff': prior_handoff, 'continuation_contract_visible': contract_visible,
            'remedy_due': remedy_due, 'remedy_probed': worked_request == 'remedy',
            'checked_repair': worked_request == 'repair'}


def transcript(path, cwd):
    """Whole-session audit; exceeding any leading scan limit is an error."""
    return summarize(transcript_lines(path), cwd)


def context_transcript(path, cwd, start_offset=0):
    """Current-context evidence from a bounded snapshot of a regular JSONL file.

    A supplied byte high-watermark excludes requests that started before actual
    PostCompact delivery, even before its native boundary record is flushed.
    An omitted prefix is safe only when a later native boundary is visible.
    Unknown/incomplete context discards evidence; IDs contain no transcript text.
    """
    unknown = {'requested_skills': [], 'completed_skills': [], 'edit_paths': [], 'silent_midtask': [],
               'verifiable': False, 'context_complete': False, 'context_id': None,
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
            if len(raw) > 1024 * 1024:
                complete = False
                continue
            try:
                line = raw.decode('utf-8')
                event = json.loads(line)
                if not isinstance(event, dict):
                    raise ValueError('unsupported record')
            except (ValueError, UnicodeError, RecursionError):
                complete = False
                continue
            if compact_boundary(event):
                context_id = f'native:{line_position}:' + hashlib.sha256(raw).hexdigest()[:16]
                selected.clear()
                complete = True
            else:
                selected.append(line)
        if not complete:
            return dict(unknown, context_id=context_id)
        summary = summarize(selected, cwd, current=True)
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
           for skill in current['requested_skills']):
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


def decision_due(final, summary, cwd=None):
    """An unlabelled stop that hands work back after observable work."""
    worked = delivery_eligible(summary, cwd) or bool(summary['edit_paths'])
    # Hand-back requests also count after any completed skill load: operations
    # turns change no file. Permission questions and announced steps keep the
    # narrower evidence, so a plain answer after a skill load stays quiet.
    return bool(((asks_permission(final) or announces_steps(final)) and worked)
                or (hands_back(final) and (worked or summary['completed_skills'])))


# Stops kept surviving the recheck by restating the blocker in a new term, so
# the test is stated as an invariant (who can act) and the observed terms are
# only examples of restatements that fail it.
NOT_BLOCKERS = (
    'A blocker names something only the user can supply: a decision the evidence cannot settle, a credential '
    'or access grant, permission the goal does not cover, or a fact absent from every source you can read. '
    'A next step you can perform yourself is not a blocker, whatever it costs in time or runs: a fix with its '
    'tests and review, a branch push and MR/PR, marking that MR/PR ready once your own checks pass instead of '
    'leaving it in Draft, waiting on a CI run you can poll, a rerun or retry of a failed, timed-out or '
    'inconclusive check, or a lookup. Restatements observed to fail this test: "you only asked me to investigate" — a failure or '
    'diagnosis goal includes the verified fix, tests, review, branch push and MR/PR to the development target '
    'unless an explicit user limit says otherwise (diagnosis only, or no push at all for this task); '
    'a bare "don\'t push yet" means push once local checks and required reviews pass (a condition the '
    'user names, such as their own review first, still binds), and keeping the results local or leaving them for '
    'review means keep the worktree, so neither is a no-push limit; "pushing or opening an MR is outward-facing" — a feature branch '
    'and its MR/PR are routine; a count, round or stop bar you proposed yourself, unless the user adopted it as '
    'a limit; "the check can only restart '
    'from scratch"; "what is missing now is X" or "please provide/specify X" when X is a choice you are already '
    'authorized to make and the evidence settles (such as a channel or tool the task already uses) or a record, '
    'identifier or path you can look up, while a choice that needs approval, access or a material tradeoff stays '
    'a blocker; and facts, logs, test data or access you can find or reuse yourself. A clarifying question '
    'is not a status-only request: answer it, then continue. ')

# Design-only and document-only requests kept ending on "blocked: implement —
# you only asked for a design" or "after you confirm the defaults": both
# reminders say to respect planning-only requests and offer a blocked: format,
# so the request's own scope was reported as a blocker.
SCOPE_LIMIT = (
    'A planning-only or document-only request is a scope limit, not a blocker and not a wait: stop at that '
    'scope and write proposed-next: <the next action beyond it> as the action itself, without "after you '
    'confirm", "once you approve" or "tell me to start"; the scope itself never becomes a blocked: line. An '
    'approval, authority, credential or resource that the next step independently lacks is still written as '
    'blocked: or as its stated precondition. When the requester alone owns the work (the request, the '
    'repository and the task material name no other accountable person, team or approver, no platform rule '
    'requires someone else\'s approval, every resource involved is the requester\'s own, and the request does '
    'not ask to be consulted first; when unsure, treat it as a team setting), defaults you adopted are in '
    'effect: list them with how to change them, '
    'and do not ask the requester to confirm them. There, a question you can recommend an answer to is a '
    'default too: adopt the recommendation and list it, and leave the requester only a choice that has no '
    'option you can recommend and is hard to undo. A decision the request or repository reserves for someone '
    'else still goes to them, and a named approval stays a precondition of the step it gates. ')

# One bounded recheck (host stop_hook_active) for stops that hand work back to
# the user; it names the real blockers and grants no authority.
DECISION_RECHECK = {'decision': 'block', 'reason': (
    'Decision recheck: this stop hands a decision, confirmation or wait back to the user. '
    'Real blockers are: missing credentials or authority; a fact unavailable from local evidence; '
    'an action the safety rules gate (destructive or irreversible without recovery, production or '
    'customer data, merge or publication outside the goal); overturning an established user direction; '
    'or a material product tradeoff the evidence cannot settle. ' + NOT_BLOCKERS +
    'An ordinary change needs no human review, '
    'sign-off or risk owner: run the self-review and external review yourself. '
    'Small tests and routine development/test-environment operations within the authorized task '
    'run directly with configured accounts; do not ask for per-run approval or invent a cost cap. '
    'Respect explicit user cost or run-count limits and keep production, destructive actions and '
    'new purchases within their actual authorization boundaries. '
    'Announcing a plan or next steps is not a stopping point: run the runnable steps now; '
    'a real blocker parks only its dependent step. Design-time security questions, '
    'security self-review, choosing the owner skill, module or approach, test and naming choices, and '
    'the next in-scope step are yours: decide, state the assumption, and finish the remaining requested '
    'work now. A report or summary does not complete delivery. If a real blocker remains, first finish '
    'all independent work, then end with proposed-next: blocked: <action> — <concrete blocker>. '
    'Respect explicit stop, planning-only and status-only requests and add no work beyond the request. '
    + SCOPE_LIMIT + 'This reminder supplies no new goal or authorization.')}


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
    if any(skill.split(':')[-1] == 'tighten-doc' for skill in summary['completed_skills']):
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
    message = ('本会话上下文约 {} 万 token：之后每次请求都会重读这些内容，长会话的 token 主要花在这里。'
               '当前交付收口后可先写好交接再 /clear 开新会话；或用 /autocompact 把自动压缩提前'
               '（如 /autocompact 400k）。此提示只显示给你，不影响当前任务。').format(tokens // 10000)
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


def stop_turn(payload):
    """Identify a user turn from host metadata, never assistant or prompt wording."""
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
            limit = 1024 * 1024
            offset = max(0, info.st_size - limit)
            stream.seek(offset)
            tail = stream.read(limit)
        if offset:
            tail = tail.partition(b'\n')[2]
        for line in reversed(tail.splitlines()):
            try:
                event = json.loads(line)
            except (ValueError, UnicodeError):
                continue
            if not isinstance(event, dict) or any(event.get(key) for key in (
                    'isMeta', 'isSidechain', 'isCompactSummary', 'sourceToolAssistantUUID')):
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
            value = event.get('promptId') or event.get('uuid')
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
        return DECISION_RECHECK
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


def proposed_next(payload):
    if (not isinstance(payload, dict) or payload.get('hook_event_name') != 'Stop'
            or payload.get('stop_hook_active') is not False):
        return None
    summary, note = None, ''
    try:
        summary = stop_summary(payload)
        note = doc_closeout_note(payload, summary)
    except Exception:  # advisory: a failed document check never costs the reminder
        pass
    try:
        result = repair_followup_reminder(payload.get('last_assistant_message'), summary) or delivery_reminder(payload)
    except TranscriptTruncated:
        later = checked_midtask_note(payload, None)
        if not later:
            raise
        return midtask_block(later)
    if note:
        result = {'decision': 'block', 'reason': note + ' ' + result['reason']} if result else {
            'decision': 'block', 'reason': note + ' Then end with the same proposed-next: line. '
            'This reminder supplies no new goal or authorization.'}
    if result and result.get('decision') == 'block':
        turn = stop_turn(payload)
        claimed = claim_notice(payload, 'delivery-recheck', turn) if turn is not None else None
        if claimed is False:
            result = None
        elif claimed is None:
            result = {'systemMessage': 'Delivery recheck skipped: user turn or attempt state is unavailable. '
                      'This advisory check does not prevent stopping or establish completion or authority.'}
    later = checked_midtask_note(payload, summary)
    if not later:
        return result
    # Bounded by its own per-message claim, so it needs no per-turn claim and can
    # join a reminder that has one. It shares that reminder's one continuation.
    if result and result.get('decision') == 'block':
        return {'decision': 'block', 'reason': later + ' ' + result['reason']}
    blocked = midtask_block(later)
    return dict(blocked, systemMessage=result['systemMessage']) if result else blocked


def delivery_reminder(payload):
    final = payload.get('last_assistant_message')
    if not isinstance(final, str) or not final.strip() or machine_artifact(final):
        return None
    values = handoff_values(final)
    actionable = handoff(final, actionable_only=True)
    if values and not actionable:
        if waits_on_user(values) or asks_permission(final):
            return DECISION_RECHECK
        if not (announces_steps(final) or hands_back(final)):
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
            'authorized and runnable, execute it now instead of waiting for another continue message. '
            'For unrun, failed or inconclusive checks, continue available diagnosis, research, safe repair '
            'and retesting; a report alone does not complete implementation. Respect explicit stop, '
            'planning-only and status-only requests. Relabelling the stop proposed-next: none — status only '
            'does not discharge this action: status-only is a request the user makes, not a label for ending '
            'the turn. ' + SCOPE_LIMIT + NOT_BLOCKERS +
            'If a user decision or missing authority/resource '
            'prevents action, report the concrete blocker; do not invent work or bypass a failed gate. '
            'This reminder supplies no new goal or authorization.' + (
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
                return DECISION_RECHECK
            # A complete recent context can establish eligibility, but cannot
            # disprove evidence in the omitted session prefix.
            raise
    if decision_due(final, summary, cwd):
        return DECISION_RECHECK
    if not delivery_eligible(summary, cwd):
        return None
    return {'decision': 'block', 'reason': (
        'Delivery handoff reminder: repair one proposed-next: line with the next action and scope, '
        'or proposed-next: none — status only when there is no authorized next action. '
        'Preserve the active original goal, current user stop and requested output format. '
        'Do not invent work or authority, and do not ask the user to repair formatting. '
        'If already-authorized work remains and can be completed now, finish it instead of ending prematurely. '
        'An input you can look up yourself, or a choice you are already authorized to make and the evidence '
        'settles, is not a blocker; approval, access or a material tradeoff still is. '
        'This reminder supplies no new goal or authorization.')}


def main():
    if sys.argv[1] == 'paths':
        value = json.load(sys.stdin)
        print(json.dumps(paths(value if isinstance(value, dict) else {})))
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
    elif sys.argv[1] in ('proposed-next', 'extraction-overflow'):
        payload = {}
        try:
            raw = sys.stdin.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise ValueError('oversized input')
            payload = json.loads(raw)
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
