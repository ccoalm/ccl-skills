#!/usr/bin/env python3
"""Session merge grants: one timeline per session, quoted from the user's own words.

Usage: merge-guard-grant.py record|guard < hook-payload.json

`record` runs from merge-authorization-prompt.sh. It appends what the user typed
(UserPromptSubmit) or answered in a question popup (PostToolUse) to the session's
timeline, and a revocation when the whole message is a stop phrase.

`guard` runs from guard-merge-authorization.sh. It answers `ccl-merge-grant
add|revoke|list`, which is a command shape rather than a program: the guard does
the work and returns the result as a deny, so nothing runs and no host asks for
approval. For any other command it decides one platform merge. Exit 3 means the
command is not a `ccl-merge-grant` call and, without --merge, needs no decision.

Timeline: $TMPDIR/ccl-skills-merge-auth-<uid>/<session>.jsonl, append-only. `at` is
UTC milliseconds when the hook ran.
  {"at", "kind": "say", "text"}                  what the user typed
  {"at", "kind": "choice", "question", "text"}   one answer from a question popup
  {"at", "kind": "grant", "said_at", "project", "scope", "value"}
  {"at", "kind": "revoke", "project"}            "*" covers every project
A grant holds while the sentence at said_at is still in the timeline and no
covering revocation follows that sentence. The order of the lines decides, so a
clock that is set back changes nothing, and there is no lock and no epoch.

A grant proves that the user said the quoted sentence, not that the sentence is
about this merge. Writing the timeline by hand is deliberate circumvention, out of
scope like the obfuscation listed in guard-merge-authorization.sh.
"""
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import time
import unicodedata

KEEP_SECONDS = 7 * 24 * 3600
MAX_SAY_BYTES = 16 * 1024
MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_CALL_CHARS = 20_000  # room for the longest quote; shlex is quadratic on a crafted one
PLATFORM_SECONDS = 3
SESSION = re.compile(r'(?!\.)[A-Za-z0-9._-]{1,200}\Z')
PROJECT = re.compile(r'[A-Za-z0-9.-]+(?::[0-9]{1,5})?(?:/[A-Za-z0-9_][A-Za-z0-9._-]*){2,}\Z')
NUMBER = re.compile(r'[1-9][0-9]{0,8}\Z')
BRANCH = re.compile(r'(?![-/.])[A-Za-z0-9._/-]{1,200}(?<![/.])\Z')
SHA = re.compile(r'(?:[0-9a-f]{40}|[0-9a-f]{64})\Z')
RECOMMENDED = re.compile(r'\s*[(（](?:recommended|推荐)[)）]\s*\Z', re.I)  # a mark hosts add to an option label
# "!7" is a GitLab MR number and "1.5" a number, not the end of a sentence.
SENTENCE_END = re.compile(r'[。！？?；;\r\n]|!(?!\d)|\.(?=\s|\Z)')
STOP = re.compile(r'(?:停|停一下|停止|不要合并|别合并|取消合并|撤销合并授权|stop|pause|cancel\s+merge'
                  r'|revoke\s+merge\s+authorization)[。.!！]*\Z', re.I)
# Text a host delivers through the prompt channel although nobody typed it.
NOT_TYPED = re.compile(r'<(?:task-notification|cross-session-message)\b')
NOT_THE_USERS_WORDS = (
    re.compile(r'<pasted_content\b([^>]*)>.*?(?:</pasted_content\1>|\Z)', re.S),
    re.compile(r'<system-reminder\b[^>]*>.*?(?:</system-reminder>|\Z)', re.S),
    re.compile(r'^(?:[ \t]*| {0,3}(?:[-*+]|\d+[.)])[ \t]+)(`{3,}|~{3,}).*?(?:^[ \t]*\1[`~]*[ \t]*$|\Z)', re.S | re.M),
    re.compile(r'^(?:[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+)*>| {4}| {0,3}\t).*$', re.M),
)
QUESTION_TOOLS = ('AskUserQuestion', 'request_user_input', 'ask_question', 'question')
GRANT_CALL = re.compile(r'\s*ccl-merge-grant(?:\s|\Z)')
SCOPES = {'--mr': 'mr', '--pr': 'mr', '--all': 'all',
          '--target-branch': 'target', '--source-branch': 'source'}
USAGE = ("ccl-merge-grant add --project host/owner/repo (--mr N | --all | --target-branch B | "
         "--source-branch B) --quote '<whole sentence the user typed>'; ccl-merge-grant revoke [--project host/owner/repo]; "
         "ccl-merge-grant list. The command may contain only this one call.")


class Refused(Exception):
    """A reason to show the agent."""


class ExpiredTimeline(OSError):
    """A failed sweep left an expired file in place."""


# --- timeline --------------------------------------------------------------

def store(create=False):
    base = Path(os.environ.get('TMPDIR') or '/tmp') / f'ccl-skills-merge-auth-{os.getuid()}'
    if create:
        os.makedirs(base, mode=0o700, exist_ok=True)
    info = os.lstat(base)
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise OSError('merge grant directory is not a private directory of this user')
    if info.st_mode & 0o077:
        os.chmod(base, 0o700)
    return base


def timeline_path(payload, create=False):
    session = payload.get('session_id')
    if not isinstance(session, str) or not SESSION.match(session):
        raise OSError('no usable session id')
    directory = store(create)
    if create:
        sweep(directory)  # before any write, so an expired timeline cannot come back
    return directory / f'{session}.jsonl'


def append(path, *events):
    """One write per call. A torn earlier line cannot swallow this one."""
    data = ''.join('\n' + json.dumps(event, ensure_ascii=False) + '\n' for event in events)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
            raise OSError('merge grant timeline is not a private file of this user')
        # A failed sweep can leave the file writable. Appending would refresh its mtime.
        if time.time() - info.st_mtime > KEEP_SECONDS:
            raise ExpiredTimeline
        raw = data.encode('utf-8', 'replace')
        if os.write(descriptor, raw) != len(raw):
            raise OSError('short write to the merge grant timeline')
    finally:
        os.close(descriptor)


def revoke(path, *events):
    """Append events that revoke. When that fails, dropping the timeline revokes everything."""
    try:
        append(path, *events)
    except ExpiredTimeline:
        return  # already inactive
    except OSError:
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass


def load(path):
    """The session's events. Nothing before an unreadable line counts: it may have been a revocation."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return []
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_size > MAX_FILE_BYTES:
            raise OSError('merge grant timeline cannot be read')
        if time.time() - info.st_mtime > KEEP_SECONDS:
            return []
        data = stream.read()
    events = []
    for line in data.split(b'\n'):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
            if not isinstance(event['at'], int) or event['kind'] not in ('say', 'choice', 'grant', 'revoke'):
                raise ValueError(line)
            if event['kind'] in ('grant', 'revoke') and not isinstance(event['project'], str):
                raise ValueError(line)
            if event['kind'] == 'grant' and not isinstance(event['said_at'], int):
                raise ValueError(line)
        except (ValueError, KeyError, TypeError):
            events = []
            continue
        events.append(event)
    return events


def sweep(directory):
    """Drop timelines idle for a week, and whatever older versions left here."""
    for entry in os.scandir(directory):
        try:
            if time.time() - entry.stat(follow_symlinks=False).st_mtime <= KEEP_SECONDS:
                continue
            os.rmdir(entry.path) if entry.is_dir(follow_symlinks=False) else os.unlink(entry.path)
        except OSError:
            pass


def now():
    return time.time_ns() // 1_000_000


def held(events):
    said, revoked = {}, {}  # line numbers: of each sentence, of the last revocation per project
    for line, event in enumerate(events):
        if event['kind'] in ('say', 'choice'):
            said.setdefault(event['at'], line)
        elif event['kind'] == 'revoke':
            revoked[event['project']] = line
    return [event for event in events if event['kind'] == 'grant' and said.get(event['said_at'], -1)
            > max(revoked.get('*', -1), revoked.get(event['project'], -1))]


# --- what the user said ----------------------------------------------------

def typed(text):
    for pattern in NOT_THE_USERS_WORDS:
        text = pattern.sub('\n', text)
    return text.strip()


def normal(text):
    """Letters, digits and emoji only; "1, 2" does not become "12"."""
    marked = ''.join(ch if ch.isalnum() or unicodedata.category(ch) == 'So' else '\0'
                     for ch in unicodedata.normalize('NFKC', text).casefold())
    return re.sub(r'(?<=\d)\0+(?=\d)', ' ', marked).replace('\0', '')


def bounded(text):
    raw = text.encode('utf-8', 'replace')
    if len(raw) <= MAX_SAY_BYTES:
        return text
    # Keep complete sentences only, so a cut sentence cannot pass for a whole one.
    kept = len(raw[:MAX_SAY_BYTES].decode('utf-8', 'ignore'))
    return text[:max((match.end() for match in SENTENCE_END.finditer(text) if match.end() <= kept), default=0)]


def said_at(events, quote):
    """When the user last said this: a whole message or sentence, or a whole popup answer."""
    wanted = normal(quote)
    if not wanted:
        return None
    for event in reversed(events):
        text = event.get('text')
        if event['kind'] not in ('say', 'choice') or not isinstance(text, str):
            continue
        parts = [text] + (SENTENCE_END.split(text) if event['kind'] == 'say' else [RECOMMENDED.sub('', text)])
        if any(normal(part) == wanted for part in parts):
            return event['at']
    return None


def answers(payload):
    """(question, answer, offered) from a popup result, one per chosen option; offered means an option label.

    Claude Code: {"answers": {question: "label, label"}}, plus free-text notes.
    Codex: {"answers": {id: {"answers": [label]}}}. The OpenCode and Antigravity
    adapters send one answer per question, in order: {"answers": [[label] or "label, label"]}.
    """
    response = payload.get('tool_response')
    if isinstance(response, str):
        try:
            response = json.loads(response)
        except ValueError:
            return []
    given = response.get('answers') if isinstance(response, dict) else None
    asked = (payload.get('tool_input') or {}).get('questions')
    asked = [question if isinstance(question, dict) else {} for question in (asked if isinstance(asked, list) else [])]
    if isinstance(given, list):
        pairs = [(question.get('question'), question, answer) for question, answer in zip(asked, given) if question]
    elif isinstance(given, dict):
        pairs = [(name, next((question for question in asked if name in (question.get('question'), question.get('id'))), {}),
                  answer) for name, answer in given.items()]
    else:
        return []
    found = []
    for question, details, answer in pairs:
        options = details.get('options')
        offered = [option.get('label') if isinstance(option, dict) else option
                   for option in (options if isinstance(options, list) else [])]
        offered = [name for name in offered if isinstance(name, str) and name]
        split = not isinstance(answer, (dict, list))
        if isinstance(answer, dict):
            answer = answer.get('answers')
        for text in answer if isinstance(answer, list) else [answer]:
            if not isinstance(text, str) or not text.strip():
                continue
            found.append((question, text, text in offered))
            if not split or text in offered:
                continue
            rest, parts = text, []
            while True:  # "label, label" of a multi-select, split only where every part is an option
                part = next((name for name in sorted(offered, key=len, reverse=True)
                             if rest == name or rest.startswith(name + ', ')), None)
                if part is None:
                    break
                parts.append(part)
                if rest == part:
                    found.extend((question, name, True) for name in parts)
                    break
                rest = rest[len(part) + 2:]
    notes = response.get('annotations')
    for question, note in (notes.items() if isinstance(notes, dict) else ()):
        if isinstance(note, dict) and isinstance(note.get('notes'), str) and note['notes'].strip():
            found.append((question, note['notes'], False))
    return found


def record(payload):
    at = now()
    if payload.get('hook_event_name') == 'PostToolUse':
        if payload.get('tool_name') not in QUESTION_TOOLS:
            return
        given = [(question, text.strip(), offered) for question, text, offered in answers(payload)]
        # Declining an offered option answers that question only; a stop phrase typed by the user revokes.
        stop = any(STOP.match(text) and not offered for _, text, offered in given)
        events = [{'at': at, 'kind': 'choice', 'question': str(question)[:500], 'text': text}
                  for question, text, _ in given if len(text.encode('utf-8', 'replace')) <= MAX_SAY_BYTES]
    else:
        prompt = payload.get('prompt')
        if not isinstance(prompt, str) or payload.get('agent_id'):
            return
        text = typed(prompt)
        if not text or NOT_TYPED.search(text):
            return
        stop = bool(STOP.match(text))
        events = [{'at': at, 'kind': 'say', 'text': bounded(text)}]
    if not events:
        return
    try:
        path = timeline_path(payload, create=True)
        if not stop:
            append(path, *events)
            return
    except ExpiredTimeline:
        print(json.dumps({'systemMessage': 'The merge authorization record has expired and could not be removed, so this '
                                           'message was not recorded. Check the permissions of the temporary directory '
                                           'and try again.'}, ensure_ascii=False))
        return
    except OSError:
        return  # nothing recorded means nothing to quote; the user can say it again
    try:
        revoke(path, *events, {'at': at, 'kind': 'revoke', 'project': '*'})
    except OSError:
        print(json.dumps({'systemMessage': '⚠️ The merge authorization could not be revoked, because its file can be '
                                           'neither written nor deleted. Delete it by hand: ' + str(path)}, ensure_ascii=False))


# --- ccl-merge-grant -------------------------------------------------------

def project_of(text):
    text = text.strip()
    if text.startswith('https://'):
        text = text[len('https://'):]
    text = text[:-len('.git')] if text.endswith('.git') else text
    text = re.sub(r'\A([^/:]+):443/', r'\1/', text)
    if not PROJECT.match(text) or '..' in text:
        raise Refused('--project needs the full host/owner/repo, for example github.com/owner/repo.')
    return text.casefold()


def grant_words(command):
    """The arguments of a `ccl-merge-grant` call."""
    if len(command) > MAX_CALL_CHARS:
        raise Refused('The registration command is too long. Usage: ' + USAGE)
    lexer = shlex.shlex(command, posix=True, punctuation_chars='();<>|&\n')
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = ' \t\r', True, ''
    try:
        words = list(lexer)
    except ValueError:
        raise Refused('The command has an unmatched quote. Usage: ' + USAGE) from None
    while words and not words[-1].strip('\n'):
        words.pop()
    if any(word and not word.strip('();<>|&\n') for word in words):
        raise Refused('Run the registration command on its own, not joined with other commands. Usage: ' + USAGE)
    return words[1:]


def describe(grant):
    scope, value = grant['scope'], grant['value']
    covered = {'mr': f'PR/MR {value}', 'all': 'every PR/MR',
               'target': f'PRs/MRs into {value}', 'source': f'PRs/MRs from {value}'}[scope]
    return f"{grant['project']}: {covered}"


def options(words):
    found = {}
    words = list(words)
    while words:
        word = words.pop(0)
        name, equals, value = word.partition('=')
        if name not in SCOPES and name not in ('--project', '--quote'):
            raise Refused(f'Unknown option {name[:40]}. Usage: {USAGE}')
        if name == '--all':
            if equals:
                raise Refused('--all takes no value. Usage: ' + USAGE)
        elif not equals:
            if not words:
                raise Refused(f'{name} needs a value. Usage: {USAGE}')
            value = words.pop(0)
        key = SCOPES.get(name, name)
        if key in found:
            raise Refused(f'{name} is given twice. Usage: {USAGE}')
        found[key] = value
    return found


def grant_call(words, payload):
    if not words or words[0] not in ('add', 'revoke', 'list'):
        raise Refused('Usage: ' + USAGE)
    path, given = timeline_path(payload, create=True), options(words[1:])
    project = project_of(given.pop('--project')) if '--project' in given else None
    if words[0] == 'list':
        if given or project:
            raise Refused('list takes no arguments.')
        grants = list(dict.fromkeys(describe(grant) for grant in held(load(path))))
        return 'Merge authorizations in effect:\n' + '\n'.join(f'- {line}' for line in grants) if grants else 'No merge authorization is in effect.'
    if words[0] == 'revoke':
        if given:
            raise Refused('revoke accepts only --project. Usage: ' + USAGE)
        revoke(path, {'at': now(), 'kind': 'revoke', 'project': project or '*'})
        return f"Merge authorization revoked: {project or 'all repositories'}."
    quote = given.pop('--quote', None)
    if project is None or quote is None or len(given) != 1:
        raise Refused('add needs --project, --quote and one scope option. Usage: ' + USAGE)
    (scope, value), = given.items()
    if scope == 'mr' and not NUMBER.match(value):
        raise Refused('--mr needs one PR/MR number, for example --mr 12; register several numbers one at a time.')
    if scope in ('target', 'source') and (not BRANCH.match(value) or '..' in value):
        raise Refused('The branch name is not valid; wildcards are not supported.')
    moment = said_at(load(path), quote)
    if moment is None:
        raise Refused('The user has not said this exact sentence in this session. --quote must be, word for word, one whole '
                      'sentence the user typed or one whole answer from a dialog. Pasted text, code blocks and quoted '
                      'lines do not count. If the user never said it, ask them; do not reword the quote and try again.')
    grant = {'at': now(), 'kind': 'grant', 'said_at': moment, 'project': project, 'scope': scope, 'value': value}
    append(path, grant)
    if grant not in held(load(path)):  # read back: the user may have revoked while this ran
        raise Refused('The authorization was revoked after the user said this. Ask the user again.')
    return (f'Merge authorization registered: {describe(grant)}. It lasts for this session, and the user can revoke '
            'it at any time. Tell the user what it covers, then run the merge command again.')


# --- one platform merge ----------------------------------------------------

def merge_target(command):
    """(cli, number, project) of a single direct merge with an explicit repository, or Refused.

    A closed grammar: shell composition, API calls and unknown flags leave the target
    unproven, however the scanner classified them.
    """
    refuse = Refused(
        'The guard could not verify what this command would merge. The authorization still stands. Run one merge on its '
        'own, with the number and the repository: gh pr merge <number> --repo host/owner/repo --squash (or '
        '--merge, --rebase), optionally with --match-head-commit <full SHA> and --delete-branch; or glab mr merge '
        '<number> --repo https://host/group/repo --auto-merge=false --yes, optionally with --sha <full SHA>, --squash, '
        '--rebase and --remove-source-branch. API merges, joined commands and other options are not accepted.')
    command = command.rstrip('\n')
    if not re.match(r'[A-Za-z0-9./:_= -]+\Z', command):
        raise refuse
    words = command.split()
    if len(words) < 4 or not NUMBER.match(words[3]):
        raise refuse
    if words[:3] == ['gh', 'pr', 'merge']:
        flags = {'--merge': 'strategy', '--squash': 'strategy', '--rebase': 'strategy', '--delete-branch': 'delete'}
        valued, required = {'--repo', '--match-head-commit'}, {'--repo', 'strategy'}
    elif words[:2] == ['glab', 'mr'] and words[2] in ('merge', 'accept'):
        flags = {'--squash': 'strategy', '--rebase': 'strategy', '--auto-merge=false': 'immediate', '--yes': 'yes',
                 '--remove-source-branch': 'delete'}
        valued, required = {'--repo', '--sha'}, {'--repo', 'immediate', 'yes'}
    else:
        raise refuse
    seen, rest = {}, words[4:]
    while rest:
        word = rest.pop(0)
        key = word if word in valued else flags.get(word)
        if key is None or key in seen or (word in valued and not rest):
            raise refuse
        seen[key] = rest.pop(0) if word in valued else word
    if not required <= set(seen):
        raise refuse
    sha = seen.get('--match-head-commit') or seen.get('--sha')
    if sha and not SHA.match(sha):
        raise refuse
    repository = seen['--repo']
    # glab reads a bare path as a namespace on its default host, so it needs the full URL.
    if (words[0] == 'glab') != repository.startswith('https://'):
        raise refuse
    try:
        return words[0], words[3], project_of(repository), repository
    except Refused:
        raise refuse from None


def branches(cli, number, repository, cwd):
    """(source, target) of the PR/MR; source is empty when it comes from another repository."""
    command = (['gh', 'pr', 'view', number, '--repo', repository, '--json', 'headRefName,baseRefName,isCrossRepository']
               if cli == 'gh' else ['glab', 'mr', 'view', number, '--repo', repository, '--output', 'json'])
    try:
        done = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              timeout=PLATFORM_SECONDS, check=True)
        found = json.loads(done.stdout)
        if cli == 'gh':
            source, target, foreign = found['headRefName'], found['baseRefName'], found['isCrossRepository']
        else:
            source, target = found['source_branch'], found['target_branch']
            projects = found['source_project_id'], found['target_project_id']
            foreign = projects[0] != projects[1] if all(type(number) is int for number in projects) else None
        if not isinstance(source, str) or not isinstance(target, str) or not target or not isinstance(foreign, bool):
            raise ValueError(found)
        return ('' if foreign else source), target
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        raise Refused('The authorization is for a branch, but the platform did not return the branches of this PR/MR, so '
                      'the merge was not allowed. The authorization still stands. Check that the command-line tool is '
                      'logged in and the number is right, then retry.') from None


def merge_call(command, payload):
    cli, number, project, repository = merge_target(command)
    missing = Refused(
        f'No merge authorization in this session covers {project} number {number}. If the user has already asked for '
        f"this merge, register it and retry: ccl-merge-grant add --project {project} --mr {number} --quote "
        "'<whole sentence the user typed>'. If they authorized the whole repository or a branch, use --all, "
        '--target-branch or --source-branch instead of --mr. If they have not said so, ask: name the repository, the '
        'number, the source branch and the target branch, and register their answer. Do not write the authorization '
        'file yourself or reword the command to get past the guard.')
    try:
        path = timeline_path(payload)
    except FileNotFoundError:
        raise missing from None

    def match(scopes):
        return next((grant for grant in held(load(path))
                     if grant['project'] == project and (grant['scope'], grant['value']) in scopes), None)
    found = match({('mr', number), ('all', '')})
    if found is None:
        if not any(grant['project'] == project and grant['scope'] in ('target', 'source')
                   for grant in held(load(path))):
            raise missing
        cwd = payload.get('cwd')
        source, target = branches(cli, number, repository, cwd if isinstance(cwd, str) and os.path.isdir(cwd) else None)
        # Read again after the query: the user may have revoked while it ran.
        found = match({('target', target), ('source', source)} - {('source', '')})
        if found is None:
            raise missing
    return f'✅ Merge-authorization guard: {project} number {number} is covered by an authorization in this session ({describe(found)}).'


def claude_host(payload):
    """Claude Code alone accepts "allow". A Codex started inside Claude inherits CLAUDECODE, so ask for both signs."""
    codex = ('CODEX_THREAD_ID', 'CODEX_SANDBOX', 'CODEX_CI', 'CODEX_MANAGED_BY_NPM', 'CODEX_HOME')
    return (os.environ.get('CLAUDECODE') == '1' and not any(os.environ.get(name) for name in codex)
            and '/.claude/' in str(payload.get('transcript_path') or ''))


def registration(command, payload):
    try:
        done = grant_call(grant_words(command), payload)
    except Refused as error:
        return f'Not registered: {error}'
    except OSError:
        failed = 'Not revoked' if command.split()[1:2] == ['revoke'] else 'Not registered'
        return failed + ': the session authorization file could not be read or written, or the host gave no session ID.'
    return done + ' (The guard handles this command itself and never runs it, so seeing it as denied is normal.)'


def guard(payload, merge):
    command = payload['tool_input']['command']
    decision = 'deny'
    if GRANT_CALL.match(command):
        text = registration(command, payload)
    elif merge:
        try:
            decision, text = 'allow', merge_call(command, payload)
        except Refused as error:
            text = f'Merge-authorization guard: {error}'
    else:
        return 3
    if decision == 'deny' or claude_host(payload):
        output = {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': decision,
                                         'permissionDecisionReason': text}}
        if decision == 'allow':
            output['systemMessage'] = text
    else:
        output = {'systemMessage': text + ' (This host continues with its own approval flow.)'}
    print(json.dumps(output, ensure_ascii=False, separators=(',', ':')))
    return 0


def main(argv):
    payload = json.loads(sys.stdin.buffer.read().decode('utf-8', 'replace'))
    if argv[1:] == ['record']:
        record(payload)
        return 0
    if argv[1:2] == ['guard'] and argv[2:] in ([], ['--merge']):
        return guard(payload, argv[2:] == ['--merge'])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
