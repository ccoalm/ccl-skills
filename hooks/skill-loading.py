#!/usr/bin/env python3
"""Bounded model-replan checkpoints; never approval or owner-selection proof.

This runs before every shell command, and most commands write nothing. Only the modules that such a
command needs are imported here; a function that needs another one imports it itself.
"""
import json
import os
import re
import stat
import sys

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SOURCE_EXTENSIONS = frozenset((
    '.sh', '.py', '.ts', '.mts', '.cts', '.mjs', '.cjs', '.rb', '.go', '.dart', '.js', '.jsx', '.tsx',
    '.rs', '.c', '.cc', '.cpp', '.h', '.hpp', '.java', '.kt', '.kts', '.swift',
    '.cs', '.vue', '.svelte', '.ipynb', '.proto', '.sql', '.css', '.scss', '.html'))


EXTRACTION_OWNER = 'ccl-skills:skill-extraction-workflow'
PRODUCT_WORKFLOW = 'ccl-skills:product-rd-workflow'
STAGE_REFERENCES = ('references/stage-plan-and-design.md', 'references/stage-quality-and-landing.md')
# The workflow entry carries stage summaries; the stage text is in references a
# session reaches only if something makes it read them.
STAGE_NOTE = (PRODUCT_WORKFLOW + ' is loaded in this context: {}, read its `' + '` and `'.join(STAGE_REFERENCES)
              + '` in full. Its entry only summarizes the plan, quality-gate and landing rules those files hold. ')
# Sessions built on a brief's untested step although the prompt told them not to;
# the same question put at the first edit changed the plan. One line: the OpenCode
# plugin forwards the notes of a passed edit line by line.
BRIEF_CHECK = ('If this work starts from a brief, task file or earlier plan, answer this in your reply '
              'before building on it: which step between here and the user getting the result has nobody '
              "seen working in the real system? A brief's claim, a fake or a mock does not count. Find out "
              'yourself, in another repository or service too: run or debug it locally, try it in the dev '
              'environment, read the code, logs, the database and production (read-only). Never assume you '
              'lack access: run the command, and only a refusal it returns counts. This adds no authority: '
              'pick a check that changes nothing but test data you own; that limits how you check, not '
              'whether. Neither another owner nor a limit the user did not state is a reason not to look. '
              'Until that step is seen working, do not build what depends on it; if you were refused or it '
              'is down, quote the output with secrets and customer data removed and say what the plan '
              'becomes if the step fails. When the evidence shows the real fix belongs in another '
              'repository, name the exact change there instead of working around it here.')
BASH_WRITE_HINT_RE = re.compile(
    r'(?:^|[\s;&|<>()/`{!])(?:mv|rm|tee|sed|perl|cp|install|ln|rsync|touch|truncate|unlink'
    r'|bash|sh|zsh|python[0-9.]*|node|ruby)(?=$|[\s;&|<>()`}])'
)


def may_write_from_bash(command):
    """Conservative prefilter for commands that can yield host-input.bash_write_targets.

    Returns False only when `command` contains no redirects (`>`), no backslashes,
    and after stripping shell quotes no write, shell, or interpreter command token
    at shell, subshell, brace, negation, or backtick boundaries.
    """
    if not isinstance(command, str) or not command or len(command) > 65536:
        return False
    if '\\' in command or '>' in command:
        return True
    unquoted = command.replace('"', '').replace("'", '')
    return bool(BASH_WRITE_HINT_RE.search(unquoted))


def shared_skill_paths(paths, cwd):
    """Targets on a ccl-skills checkout's shared-skill or plugin-behavior surface.

    Same scope as the extraction stop backstop: a root that holds
    skills/skill-extraction-workflow/SKILL.md, reached through skills/, hooks/
    or scripts/, with plugin caches excluded. Moving that knowledge to the first
    edit lets the round open with the extraction charter instead of learning at
    Stop, after commit, push and pull request.
    """
    from pathlib import Path
    shared = []
    for raw in paths:
        path = Path(raw) if os.path.isabs(raw) else Path(cwd) / raw
        text = path.as_posix()
        if '/plugins/cache/' in text or '/.codex/' in text or '/.gemini/config/plugins/' in text:
            continue
        # Every occurrence, not only the first: a checkout may sit under an
        # ancestor that is itself named skills, hooks or scripts.
        roots = (text[:match.start()] for match in re.finditer(r'/(?:skills|hooks|scripts)/', text))
        if any(root and (Path(root) / 'skills/skill-extraction-workflow/SKILL.md').is_file() for root in roots):
            shared.append(text)
    return shared


def _under(path, directory):
    return path == directory or path.startswith(directory.rstrip('/') + '/')


def holds_repository(directory):
    """Whether `.git` here marks a checkout. An empty directory does not, as git itself judges;
    sandboxes leave them behind as mount points, even in the shared temporary directory."""
    mark = os.path.join(directory, '.git')
    if not os.path.lexists(mark):
        return False
    try:
        return bool(os.listdir(mark))
    except OSError:  # a worktree file, or a directory this user cannot read
        return True


def project_root(cwd):
    """(root, found through .git) for the session directory, or None for no project.

    The nearest ancestor holding `.git` (a directory or a worktree file) is the
    project; without one the directory itself is. The filesystem root never is.
    """
    start = os.path.realpath(cwd)
    current = start
    while True:
        if holds_repository(current):
            return (None if current == '/' else current), True
        parent = os.path.dirname(current)
        if parent == current:
            return (None if start == '/' else start), False
        current = parent


def temporary_directories():
    """Scratch roots from the environment and platform defaults.

    Not `tempfile.gettempdir()`: its first call probes candidates by writing files.
    """
    names = ['/tmp', '/var/tmp'] + [os.environ.get(key) for key in ('TMPDIR', 'TEMP', 'TMP')]
    return {os.path.realpath(name) for name in names if name and os.path.isabs(name)}


def project_source_paths(paths, cwd):
    """Source-extension write targets inside the session's project.

    Scratch never counts: a target outside the project root, and, when no `.git`
    marks the project, a target under a temporary directory (a host may pass a
    scratch command directory as the session directory).
    """
    from pathlib import Path
    root, through_git = project_root(cwd)
    if root is None:
        return []
    scratch = () if through_git else temporary_directories()
    return [path for path in paths
            if Path(path).suffix.lower() in SOURCE_EXTENSIONS and _under(path, root)
            and not any(_under(path, directory) for directory in scratch)]


def ccl_skill_loaded(loaded):
    """Whether a completed load names a skill of this plugin.

    `ccl-skills:<name>` always counts; a bare `<name>` counts when this plugin
    ships it, because some hosts (OpenCode) load CCL skills under bare names.
    """
    for name in loaded:
        if not isinstance(name, str):
            continue
        prefix, _, bare = name.rpartition(':')
        if prefix == 'ccl-skills' or not prefix and re.fullmatch(r'[a-z0-9][a-z0-9-]*', bare) and (
                os.path.isfile(os.path.join(ROOT, 'skills', bare, 'SKILL.md'))):
            return True
    return False


def extraction_owner_loaded(loaded):
    # Some hosts (OpenCode) load CCL skills under bare names.
    return EXTRACTION_OWNER in loaded or EXTRACTION_OWNER.rpartition(':')[2] in loaded


def manifest_scope(path, cwd):
    """(path, root) of the checkout an edited file belongs to.

    The file may sit outside the session's project, or in a checkout nested in it.
    """
    root = project_root(cwd)[0]
    if not root and not os.path.isabs(path):
        return path, root
    target = os.path.join(root or '/', path)
    if not root or not _under(target, root):
        directory = os.path.realpath(os.path.dirname(target))
        return os.path.join(directory, os.path.basename(target)), project_root(directory)[0]
    directory = os.path.dirname(target)
    while directory != root and _under(directory, root):
        if holds_repository(directory):
            return target, directory
        directory = os.path.dirname(directory)
    return target, root


def edit_owners_loaded(helper, paths, shared, loaded, cwd):
    """Whether every file of an edit already has its owning skill in this context.

    The shared surface also needs the extraction owner, which owns its markdown.
    Without a usable owner map nothing is proven.
    """
    if helper is None or not loaded or shared and not extraction_owner_loaded(loaded):
        return False
    from pathlib import Path
    try:
        scoped = [manifest_scope(path, cwd) for path in paths if Path(path).suffix.lower() in SOURCE_EXTENSIONS]
        return all(helper.owners_loaded([path], loaded, root) for path, root in scoped)
    except Exception:
        return False


def digest(value):
    import hashlib
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True).encode()).hexdigest()


def load_hook(name, file):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, 'hooks', file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def normalizer():
    return load_hook('ccl_host_input', 'host-input.py')


def shell_parser():
    """The part of the normalizer that reads shell commands. Compiling all of it takes longer than
    the rest of this check, and it is needed only to read a transcript or an edit.
    A file that the normalizer would refuse to load is refused here too."""
    file = 'host_input_paths.py'
    source = os.path.join(ROOT, 'hooks', file)
    if os.path.islink(source) or not os.path.isfile(source):
        raise ImportError('shell command parser is not a regular file')
    try:
        return load_hook('ccl_host_input_paths', file)
    except (AttributeError, OSError, RuntimeError, SyntaxError) as exc:
        raise ImportError('shell command parser could not be loaded') from exc


def hazard_helper():
    """The optional hazard-card helper, or None when disabled or unusable.

    The kill switch is read before the import, so a disabled or broken helper can
    never change a checkpoint decision.
    """
    if os.environ.get('CCL_DISABLE_HAZARD_CARDS', '').strip().lower() in ('1', 'true', 'yes', 'on'):
        return None
    try:
        return load_hook('ccl_hazard_cards', 'hazard_cards.py')
    except Exception:
        return None


def hazard_cards(hazards, state, epoch, paths, tool_input):
    """Cards for hazards this edit matches, each claimed at most once per actor and epoch."""
    if hazards is None:
        return ''
    try:
        tags = hazards.detect_hazards(paths, tool_input)
        return hazards.pack_cards(tags, lambda tag: state.claim_hazard(tag, epoch))
    except Exception:
        return ''


def actor(payload):
    session = payload.get('session_id')
    agent = payload.get('agent_id', '')
    transcript = payload.get('agent_transcript_path') or payload.get('transcript_path')
    if not isinstance(session, str) or not session or len(session) > 1024:
        raise ValueError('unavailable session identity')
    if not isinstance(agent, str) or len(agent) > 1024:
        raise ValueError('unavailable actor identity')
    if not isinstance(transcript, str) or not transcript or len(transcript) > 8192:
        raise ValueError('unavailable actor transcript')
    transcript = os.path.realpath(transcript)
    return digest([ROOT, session, agent, transcript]), transcript


def subagent_transcript(payload):
    """The record of the subagent that makes this call, or None when no single file is found for it.

    Claude Code names the main session's record in a subagent's events. The subagent's own lies in a
    folder next to that one, or one level deeper when a workflow started the subagent.
    """
    main, agent = payload.get('transcript_path'), payload.get('agent_id', '')
    if not main or not isinstance(main, str) or not re.fullmatch(r'[\w-]+', agent):
        return None
    from pathlib import Path
    folder, name = Path(os.path.splitext(main)[0], 'subagents'), f'agent-{agent}.jsonl'
    try:
        found = [path for path in (folder / name, *folder.glob('workflows/*/' + name)) if path.is_file()]
    except (OSError, ValueError):  # such as a name that is too long, or a folder that may not be read
        return None
    return found[0] if len(found) == 1 else None


def whole_skills(summary):
    """The skills whose full text is in a context: loaded there, or put back in full after a compaction."""
    return summary['completed_skills'] + [name for name, whole in summary['restored_skills'].items() if whole]


def owned_directory(path=None, *, name=None, parent=None):
    if parent is None:
        try:
            os.mkdir(path, 0o700)
        except FileExistsError:
            pass
        descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    else:
        try:
            os.mkdir(name, 0o700, dir_fd=parent)
        except FileExistsError:
            pass
        descriptor = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    info = os.fstat(descriptor)
    if info.st_uid != os.getuid() or info.st_mode & 0o022:
        os.close(descriptor)
        raise ValueError('unsafe checkpoint state')
    return descriptor


class State:
    def __init__(self, key):
        temporary = os.environ.get('TMPDIR')
        if not temporary:
            import tempfile
            temporary = tempfile.gettempdir()
        parent = owned_directory(os.path.join(temporary, 'ccl-skill-loading-' + str(os.getuid())))
        try:
            self.fd = owned_directory(name=key, parent=parent)
        finally:
            os.close(parent)

    def close(self):
        os.close(self.fd)

    def read(self, name='context.json'):
        try:
            descriptor = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW,
                                 dir_fd=self.fd)
        except FileNotFoundError:
            return None
        with os.fdopen(descriptor, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_size > 4096:
                raise ValueError('invalid context state')
            value = json.load(stream)
        if (not isinstance(value, dict) or not re.fullmatch(r'[a-f0-9]{32}', value.get('generation', ''))
                or not isinstance(value.get('offset'), int) or value['offset'] < 0
                or not isinstance(value.get('device'), int) or not isinstance(value.get('inode'), int)):
            raise ValueError('invalid context state')
        boundary = value.get('before_context')
        if boundary is not None and (not isinstance(boundary, str) or len(boundary) > 128):
            raise ValueError('invalid context boundary')
        return value

    def save(self, name, info, before_context=None):
        import uuid
        value = {'generation': uuid.uuid4().hex, 'offset': info.st_size,
                 'device': info.st_dev, 'inode': info.st_ino,
                 'before_context': before_context}
        temporary = 'context-' + uuid.uuid4().hex
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o600, dir_fd=self.fd)
        try:
            with os.fdopen(descriptor, 'w') as stream:
                json.dump(value, stream)
            os.replace(temporary, name, src_dir_fd=self.fd, dst_dir_fd=self.fd)
        finally:
            try:
                os.unlink(temporary, dir_fd=self.fd)
            except FileNotFoundError:
                pass

    def claim_attempt(self, lane, epoch):
        # Atomic delivery-attempt cap only. No marker says a skill was loaded,
        # a user approved, or the model saw the output. Parallel siblings and a
        # blind retry may proceed; configured policy remains the hard backstop.
        try:
            os.mkdir('attempt-' + digest([lane, epoch]), 0o700, dir_fd=self.fd)
            return True
        except FileExistsError:
            return False

    def claim_hazard(self, tag, epoch, prefix="hazard-"):
        # Claimed when the card is emitted: at most once per actor, epoch and tag.
        # A card the host then drops is not shown again in this epoch. Any failure
        # (already claimed, ENOSPC, EACCES) withholds only this card.
        try:
            os.mkdir(prefix + digest([tag, epoch]), 0o700, dir_fd=self.fd)
            return True
        except OSError:
            return False


def regular_info(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('unavailable regular transcript')
        return info
    finally:
        os.close(descriptor)


def routing_rule():
    with open(os.path.join(ROOT, 'agent-context/session-start.md'), encoding='utf-8') as stream:
        source = stream.read(32 * 1024)
    for paragraph in source.split('\n\n'):
        if paragraph.startswith('**Transitions:**') and len(paragraph.encode()) < 4096:
            return paragraph
    raise ValueError('canonical routing rule unavailable')


def with_context(base, text):
    """The earlier hook's allow result with `text` added to its context."""
    specific = base.get('hookSpecificOutput')
    output = dict(specific) if isinstance(specific, dict) else {}
    existing = output.get('additionalContext')
    if isinstance(existing, str) and existing.strip():
        text = existing.rstrip() + '\n\n' + text
    output.update(hookEventName='PreToolUse', additionalContext=text)
    return {**base, 'hookSpecificOutput': output}


def shared_writes(paths, cwd):
    """Skill text is behavior on the shared surface, so markdown counts there only."""
    from pathlib import Path
    return [path for path in shared_skill_paths(paths, cwd)
            if Path(path).suffix.lower() in SOURCE_EXTENSIONS or Path(path).suffix.lower() == '.md']


def isolated_paths(paths, cwd):
    """The source and shared-skill files among these that the edit-isolation guard has to judge.
    A temporary directory is scratch, except the repository the command starts in and its main checkout."""
    from pathlib import Path
    root, through_git = project_root(cwd)
    kept = [root] if root and through_git else []
    try:
        # A linked worktree's `.git` is a file that names <main checkout>/.git/worktrees/<name>.
        marker = Path(root or '/', '.git').read_text(encoding='utf-8').strip()
        admin = Path(root, marker.removeprefix('gitdir: ')).resolve()
        if admin.parts[-3:-1] == ('.git', 'worktrees'):
            kept.append(str(admin.parents[2]))
    except (OSError, ValueError, TypeError):
        pass
    scratch, shared = temporary_directories(), shared_writes(paths, cwd)
    return [path for path in paths if (Path(path).suffix.lower() in SOURCE_EXTENSIONS or path in shared)
            and (any(_under(path, directory) for directory in kept)
                 or not any(_under(path, directory) for directory in scratch))]


def shell_writes(payload):
    """(command, session directory, files it would write, directory it starts in), or None when it writes none."""
    args = payload.get('tool_input')
    command = args.get('command') if isinstance(args, dict) else None
    if not may_write_from_bash(command):
        return None
    cwd = payload.get('cwd') if isinstance(payload.get('cwd'), str) else os.getcwd()
    # The shell call's own directory, when the host passes one (OpenCode `workdir`).
    workdir = next((args[key] for key in ('workdir', 'cwd', 'Cwd') if isinstance(args.get(key), str) and args[key]), None)
    start = os.path.join(cwd, workdir) if workdir else cwd
    return command, cwd, shell_parser().bash_write_targets(command, start), start


def isolation_verdict(command, written, cwd):
    """What the edit-isolation guard says about the files a shell command would write: its denial,
    a warning when it cannot decide, or {}. The guard owns the rule; edit tools reach it directly,
    a shell command only through here. All files go in one patch-shaped event, so none is left out.
    A worktree that the same command creates does not exist yet, so a file in it is judged by the
    checkout around it."""
    targets = [path for path in dict.fromkeys(isolated_paths(written, cwd)) if '\n' not in path]
    if not targets:
        return {}
    import subprocess
    patch = '\n'.join(['*** Begin Patch', *('*** Update File: ' + target for target in targets), '*** End Patch'])
    event = {'hook_event_name': 'PreToolUse', 'tool_name': 'apply_patch', 'cwd': cwd, 'tool_input': {'command': patch}}
    try:
        run = subprocess.run(['bash', os.path.join(ROOT, 'hooks/guard-edit-isolation.sh')], input=json.dumps(event),
                             capture_output=True, text=True, timeout=6)  # the hook itself has 10 seconds
        verdict = json.loads(run.stdout) if run.stdout.strip() or run.returncode else {}
        if verdict.get('hookSpecificOutput', {}).get('permissionDecision') == 'deny':
            if re.search(r'\bworktree\s+add\b', command):
                verdict['hookSpecificOutput']['permissionDecisionReason'] += (
                    ' Create the worktree in a command of its own, then write to it.')
            return verdict
        return {key: verdict[key] for key in ('systemMessage',) if key in verdict}
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return {'systemMessage': 'Edit-isolation guard degraded: it could not check the files this shell command writes.'}


def handle(payload, base):
    specific = base.get('hookSpecificOutput', {})
    decision = specific.get('permissionDecision') if isinstance(specific, dict) else None
    if base.get('continue') is False or base.get('decision') == 'block' or decision == 'deny':
        return base
    event = payload.get('hook_event_name')
    tool = payload.get('tool_name')
    if decision in ('ask', 'allow'):
        # Settled for this checkpoint, but a question must not stand in for the isolation refusal.
        writes = shell_writes(payload) if event == 'PreToolUse' and tool == 'Bash' else None
        return {**base, **(isolation_verdict(writes[0], *writes[2:]) if writes else {})}
    _module = None

    def get_normalizer():
        nonlocal _module
        if _module is None:
            _module = normalizer()
        return _module

    shell = False
    shared, project, parsed = [], [], {'paths': []}
    if event in ('PreCompact', 'PostCompact'):
        lane = 'compact'
    elif event == 'PreToolUse' and tool in ('Task', 'Agent', 'spawn_agent'):
        args = payload.get('tool_input')
        if isinstance(args, dict) and args.get('subagent_type') == 'web-fetch':
            # Claude Code's own way to read a web page: a subagent with that one tool. No work is handed over.
            return base
        lane = 'delegation'
    elif event == 'PreToolUse' and tool in ('Edit', 'Write', 'MultiEdit', 'NotebookEdit', 'apply_patch'):
        from pathlib import Path
        parsed = get_normalizer().paths(payload)
        if parsed['malformed_patch']:
            return base
        edit_cwd = payload.get('cwd') if isinstance(payload.get('cwd'), str) else os.getcwd()
        shared = shared_skill_paths(parsed['paths'], edit_cwd)
        # Skill text is behavior on the shared surface, so markdown counts there only.
        if not (any(Path(path).suffix.lower() in SOURCE_EXTENSIONS for path in parsed['paths'])
                or any(Path(path).suffix.lower() == '.md' for path in shared)):
            return base
        lane = 'implementation'
    elif event == 'PreToolUse' and tool == 'Bash':
        # A shell write reaches this checkpoint in two cases. On the ccl-skills
        # shared surface it carries the extraction owner, as an edit tool does.
        # Elsewhere it counts only for a source file inside the session's
        # project, and only while the context has loaded no ccl-skills skill:
        # a false positive spends the context's single attempt, and runs that
        # skip every skill are the observed failure.
        writes = shell_writes(payload)
        if writes is None:
            return base
        command, edit_cwd, written, start = writes
        shared = shared_writes(written, edit_cwd)
        project = project_source_paths(written, edit_cwd)
        base = {**base, **isolation_verdict(command, written, start)}
        if base.get('hookSpecificOutput', {}).get('permissionDecision') == 'deny':
            return base
        if not shared and not project:
            return base
        lane, shell = 'implementation', True
    else:
        return base
    key, path = actor(payload)
    info = regular_info(path)
    cwd = payload.get('cwd')
    cwd = cwd if isinstance(cwd, str) else os.getcwd()
    state = State(key)
    try:
        if lane == 'compact':
            if event == 'PreCompact':
                # Snapshot only: a cancelled/failed compaction must not reset
                # checkpoints or invalidate instructions still in context.
                summary = get_normalizer().context_transcript(path, cwd)
                state.save('precompact.json', info, summary.get('context_id'))
            else:
                before = state.read('precompact.json')
                boundary = None
                if before and (before['device'], before['inode']) == (info.st_dev, info.st_ino):
                    boundary = before.get('before_context')
                state.save('context.json', info, boundary)
                try:
                    os.unlink('precompact.json', dir_fd=state.fd)
                except FileNotFoundError:
                    pass
            # These events do not inject model context. Guidance is delivered
            # through the next supported PreToolUse checkpoint.
            return base
        record = state.read()
        offset = 0
        if record:
            if ((record['device'], record['inode']) != (info.st_dev, info.st_ino)
                    or record['offset'] > info.st_size):
                raise ValueError('transcript changed after compaction')
            offset = record['offset']
        # Establish the boundary before reading proof. The reverse order can
        # combine delayed old reads with a boundary appended between snapshots.
        latest = get_normalizer().context_transcript(path, cwd).get('context_id') if record else None
        summary = get_normalizer().context_transcript(path, cwd, start_offset=offset)
        current_info = regular_info(path)
        if ((info.st_dev, info.st_ino) != (current_info.st_dev, current_info.st_ino)
                or current_info.st_size < info.st_size):
            raise ValueError('transcript changed during context read')
        # Explicit completion events take precedence over a delayed disk marker;
        # that marker must not spend another checkpoint in the same window.
        epoch = [record['generation'] if record else summary.get('context_id'), info.st_dev, info.st_ino]
        complete = summary.get('context_complete') is True
        if record:
            # Transcript writes can lag both callbacks. Even complete old reads
            # appended after the high-watermark are stale until a new native
            # context boundary is visible. A missing PreCompact snapshot needs
            # a boundary at/after the cutoff; never infer it from append alone.
            native = isinstance(latest, str) and latest.startswith('native:')
            before = record.get('before_context')
            fresh = native and (latest != before if before is not None
                                else int(latest.split(':')[1]) >= offset)
            proof_context = summary.get('context_id')
            same = (proof_context == latest or native and int(latest.split(':')[1]) < offset
                    and proof_context == 'offset:' + str(offset))
            complete = complete and fresh and same
        # Hazard cards read edit text, so a shell command gets only the owner
        # hint, and loads the helper only when its denial is actually emitted.
        hazards = hazard_helper() if lane == 'implementation' and not shell else None
        targets = (shared or project) if shell else parsed['paths']

        def covers(loaded):
            """Whether these skills are all that this call needs."""
            if lane == 'delegation':
                return 'ccl-skills:multi-agent-delegation' in loaded
            if shell:
                return extraction_owner_loaded(loaded) if shared else ccl_skill_loaded(loaded)
            return edit_owners_loaded(hazards, targets, shared, loaded, cwd)

        loaded = []
        if complete:
            # What the main session loaded counts for its subagents too, but not what was put back there.
            loaded = summary['completed_skills'] if payload.get('agent_id') else whole_skills(summary)
        # A call whose skills are all loaded passes without spending the
        # attempt, so a later edit in another language still meets the checkpoint.
        covered = covers(loaded)
        own = None if covered else subagent_transcript(payload)
        if own:
            # Judged alone: a call that needs two skills does not pass with one from each context.
            context = get_normalizer().context_transcript(own, cwd, subagent=True)
            if context['context_complete']:
                loaded = whole_skills(context)
                covered = covers(loaded)
        if lane == 'delegation' and covered:
            return base
        if shell and (covered or not shared and not complete):
            # Unknown load state, or an owner is already in context: never a denial.
            if covered and state.claim_hazard('brief-check', epoch, 'note-'):
                return with_context(base, BRIEF_CHECK)
            return base
        if lane == 'delegation':
            reason = ('Delegation skill checkpoint: load ccl-skills:multi-agent-delegation in this actor\'s '
                      'current context before dispatch. A prior-context read, a name, or a partial read is '
                      'not current full-load evidence. ')
        else:
            reason = ('First source-edit skill checkpoint: this '
                      + ('shell command writes a file and' if shell else 'edit attempt')
                      + ' did not execute. Before retrying, '
                      'apply the canonical routing rule and load the owning implementation skill if missing '
                      'from the current context. If already loaded, apply it without unnecessary re-reading. ')
            if shared and not extraction_owner_loaded(loaded):
                reason += ('This edit targets a ccl-skills shared-skill or plugin-behavior surface ('
                           + shared[0] + '). Invoke ' + EXTRACTION_OWNER + ' now and record its extraction '
                           'charter before this edit, even when another owner (a bug fix, a test change) also '
                           'applies: the charter cannot be written after the edits, and the stop backstop '
                           'fires only after commit, push and pull request. ')
        reason += routing_rule() + (' Resolve this checkpoint yourself; do not ask the user to approve skill loading. '
                          'Respect explicit user scope and skill choices. This is one bounded replan opportunity, '
                          'not new authority or proof that the owner is correct.')
        first = not covered and state.claim_attempt(lane, epoch)
        owners = hazard_helper() if shell and first else hazards
        missing = []
        if owners and (first or complete):
            try:
                paths = targets if shell else get_normalizer().paths(payload, lexical=True)
                root = None if shell else project_root(cwd)[0]
                missing = [owner for owner in owners.candidate_owners(paths, root) if owner not in loaded
                           and state.claim_hazard(owner, epoch, 'owner-')]
            except Exception:
                pass  # An advisory owner hint cannot affect the checkpoint.
        if not first:
            cards = hazard_cards(hazards, state, epoch, targets, payload.get('tool_input')) if hazards else ''
            if missing:
                cards = (cards + '\nCandidate stack owner(s): ' + ', '.join(missing) + '.').lstrip()
            if covered and PRODUCT_WORKFLOW in loaded and state.claim_hazard('stage-references', epoch, 'note-'):
                cards = (STAGE_NOTE.format('if not read yet') + '\n' + cards).rstrip()
            if covered and state.claim_hazard('brief-check', epoch, 'note-'):
                cards = (BRIEF_CHECK + '\n' + cards).rstrip()
            if not cards:
                return base
            return with_context(base, cards)
        if (lane == 'implementation' and PRODUCT_WORKFLOW in loaded
                and state.claim_hazard('stage-references', epoch, 'note-')):
            reason += ' ' + STAGE_NOTE.format('before retrying').rstrip()
        if lane == 'implementation' and state.claim_hazard('brief-check', epoch, 'note-'):
            reason += ' ' + BRIEF_CHECK
        if missing:
            reason += ' Candidate stack owner(s) from the target file extension: ' + ', '.join(missing) + '.'
        if hazards:
            cards = hazard_cards(hazards, state, epoch, targets, payload.get('tool_input'))
            if cards:
                reason += '\n\n' + cards
        result = dict(base)
        output = dict(specific) if isinstance(specific, dict) else {}
        output.update(hookEventName='PreToolUse', permissionDecision='deny', permissionDecisionReason=reason)
        result['hookSpecificOutput'] = output
        return result
    finally:
        state.close()


def main():
    base = {}
    try:
        if len(sys.argv) > 1 and sys.argv[1]:
            base = json.loads(sys.argv[1])
        if not isinstance(base, dict):
            return 1
    except (ValueError, TypeError):
        # The shell wrapper retains the exact engine output on this path.
        # Malformed upstream output must not become a successful replacement.
        return 1
    try:
        raw = sys.stdin.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError('oversized hook input')
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError('invalid hook input')
        result = handle(payload, base)
    except (OSError, ValueError, TypeError, AttributeError, ImportError):
        result = dict(base)
        result['systemMessage'] = 'Skill-loading checkpoint unavailable: current context or local state could not be verified; existing policy is unchanged.'
    if result:
        print(json.dumps(result))
    return 0


if __name__ == '__main__':
    sys.exit(main())
