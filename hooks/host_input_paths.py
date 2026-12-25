"""Normalize edit paths and infer literal write targets without executing text."""
import itertools
import os
import re
import shlex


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


def paths(payload, *, lexical=False):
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
    if lexical:
        # Canonicalize only the session anchor, never the untrusted target parents.
        anchor = os.path.realpath(cwd)
        prefix = cwd.rstrip(os.sep) + os.sep
        return [os.path.join(anchor, p[len(prefix):] if p.startswith(prefix) else p) for p in found]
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


def _walk(command, cwd, depth=0, partial=False):
    """(words, folder, write targets) of each simple command in shell text; never evaluates it.

    The folder is where the command starts, None when a `cd` before it leads
    somewhere this parser cannot follow. Yields nothing for text that shlex
    cannot tokenize; with `partial`, what comes before the unreadable part.
    """
    if not isinstance(command, str) or not command or len(command) > 65536:
        return
    text, bodies = _heredocs(command)
    lexer = shlex.shlex(_shell_text(text), posix=True, punctuation_chars=_METACHARACTERS)
    lexer.whitespace_split = True
    lexer.commenters = ''
    tokens = []
    try:
        tokens.extend(lexer)
    except ValueError:
        if not partial:
            return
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
    segment, saved, piped, variables = [], [], False, {}
    for token in tokens + [';']:
        if not (token and set(token) <= SHELL_SEPARATORS):
            segment.append(token)
            continue
        pipe = '|' in token.replace('||', '')
        subshell = piped or pipe
        targets, moved = _segment(segment, cwd, bodies, depth, dict(variables) if subshell else variables)
        yield [word.translate(_SHOW) for word in segment], cwd, targets
        if not subshell:
            cwd = moved
        piped, segment = pipe, []
        for char in token:
            if char == '(':
                saved.append((cwd, dict(variables)))
            elif char == ')' and saved:
                cwd, variables = saved.pop()


def bash_write_targets(command, cwd, depth=0):
    """Literal files a shell command would write; never evaluates the command.

    Best effort on the quiet side: unrecognised forms, words carrying `$` or
    backticks, and anything shlex cannot tokenize yield no target.
    """
    found = []
    for _, _, targets in _walk(command, cwd, depth):
        found += targets
        if len(found) >= MAX_TARGETS:
            break
    return list(dict.fromkeys(path for path in found if path))[:MAX_TARGETS]


def command_directory(command, cwd, pattern):
    """Folder in which the first simple command that matches `pattern` starts.

    None when no command matches or its folder is unknown. `pattern` is matched
    against the words joined by single spaces. A word with white space or a shell
    operator in it was quoted: it is data, such as a title, so it cannot supply
    or break the match. Text after the match may be unreadable: it cannot change
    the folder.
    """
    for words, folder, _ in _walk(command, cwd, partial=True):
        text = ' '.join('QUOTED' if re.search(r'[\s;&|<>()]', word) else word for word in words)
        if re.search(pattern, text) and not {'-h', '--help'} & set(words):
            return folder
    return None
