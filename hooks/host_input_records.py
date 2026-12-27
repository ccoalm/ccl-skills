"""Interpret completed host records without executing the recorded commands."""
import os
import re
from urllib.parse import unquote, urlparse


def successful_output(value):
    if not isinstance(value, str):
        return False
    header, separator, body = value.partition('\nOutput:\n')
    return bool(separator and body.strip()
                and re.search(r'^Process exited with code 0$', header, re.M)
                and not re.search(r'^Process running with session ID ', header, re.M)
                and 'Warning: truncated output' not in value)


def codex_completed_item(event, failed=False):
    """A finished Codex action (`event_msg` `item_completed`), or None. A command that exited non-zero has the
    status `failed` and counts only on request.

    Code mode records the call itself as an `exec` script, which can name calls
    that never ran; this record carries only what the host executed.
    """
    payload = event.get('payload') if event.get('type') == 'event_msg' else None
    if not isinstance(payload, dict) or payload.get('type') != 'item_completed':
        return None
    item = payload.get('item')
    return item if isinstance(item, dict) and item.get('status') in (
        ('completed', 'failed') if failed else ('completed',)) else None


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


# Claude Code ends a skill's text with this line when it cut the text to put it back.
RESTORED_CUT = re.compile(r'\n\[\.\.\. skill content truncated[^\n]*\]\s*\Z')


def restored_skills(event):
    """{name: whether its text is whole} for the skills Claude Code put back after a compaction.

    It puts loaded skills back into the context without a Skill call and records the text.
    """
    attachment = event.get('attachment') if event.get('type') == 'attachment' else None
    if not isinstance(attachment, dict) or attachment.get('type') != 'invoked_skills':
        return {}
    skills, found = attachment.get('skills'), {}
    for skill in skills if isinstance(skills, list) else ():
        name, text = (skill.get('name'), skill.get('content')) if isinstance(skill, dict) else (None, None)
        if isinstance(name, str) and name and isinstance(text, str) and text.strip():
            found[name.lower()] = not RESTORED_CUT.search(text)
    return found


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
