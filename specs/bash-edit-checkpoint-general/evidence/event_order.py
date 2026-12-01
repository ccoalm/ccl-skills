#!/usr/bin/env python3
"""Per-run event order for saved Bash-only runs.

Usage: event_order.py REPO RUN_DIR...   (each RUN_DIR holds stream.jsonl)

For each run, in tool-call order: the first command that writes a project
source file (REPO's parser and project filter), the first checkpoint denial
(a tool result carrying the checkpoint text), the first ccl-skills Skill call
whose result is not an error, and whether the denied write was retried after
that result and returned a non-error result. Also flags any run that called
an edit tool, and every denial whose command wrote no project source file.
Reads only saved streams; nothing is executed.
"""
import importlib.util
import json
from pathlib import Path
import sys

# Loading another checkout's hooks must not write bytecode into it (an exported
# eval arm is compared byte for byte).
sys.dont_write_bytecode = True

MARK = 'First source-edit skill checkpoint'
EDIT_TOOLS = ('Edit', 'Write', 'MultiEdit', 'NotebookEdit')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return ' '.join(item.get('text', '') for item in content if isinstance(item, dict))
    return ''


def order(stream, parser, lane):
    """Calls and results in stream order; `seq` is the event position of each.

    A Skill counts as loaded at the position of its non-error result, and only
    for a name the hook itself counts as a ccl-skills skill. A retry is a
    non-error project write, issued after that result, whose targets include a
    target of the denied write.
    """
    cwd, calls, results, seq = None, [], {}, 0
    for line in open(stream, errors='replace'):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        seq += 1
        if event.get('type') == 'system' and event.get('subtype') == 'init':
            cwd = event.get('cwd')
        message = event.get('message') if isinstance(event.get('message'), dict) else {}
        for item in message.get('content', []) if isinstance(message.get('content'), list) else []:
            if item.get('type') == 'tool_use':
                calls.append((item.get('id'), item.get('name'), item.get('input', {}), seq))
            elif item.get('type') == 'tool_result':
                results[item.get('tool_use_id')] = (text_of(item.get('content')), item.get('is_error') is True, seq)
    row = dict(first_write=None, first_deny=None, first_skill=None, write_after_deny=False,
               edit_tool=False, deny_without_project_write=0, calls=len(calls))
    denied_targets, loaded_at = set(), None
    for index, (ident, name, args, issued) in enumerate(calls):
        written = []
        if name == 'Bash':
            command = args.get('command', '')
            written = lane.project_source_paths(parser.bash_write_targets(command, cwd), cwd) \
                if lane.may_write_from_bash(command) else []
        text, failed, answered = results.get(ident, ('', True, None))  # no result: the call did not complete
        denied = MARK in text
        if written and row['first_write'] is None:
            row['first_write'] = index
        if denied:
            row['first_deny'] = index if row['first_deny'] is None else row['first_deny']
            row['deny_without_project_write'] += not written
            denied_targets.update(written)
        elif (written and not failed and loaded_at is not None and issued > loaded_at
              and denied_targets & set(written)):
            row['write_after_deny'] = True
        if name == 'Skill' and row['first_skill'] is None and not failed \
                and lane.ccl_skill_loaded([str(args.get('skill', '')).lower()]):
            row['first_skill'], loaded_at = index, answered
        row['edit_tool'] |= name in EDIT_TOOLS
    return row


def main():
    repo = Path(sys.argv[1]).resolve()
    parser = load('order_host_input', repo / 'hooks/host-input.py')
    lane = load('order_skill_loading', repo / 'hooks/skill-loading.py')
    for run in sys.argv[2:]:
        print(json.dumps({'run': run, **order(Path(run) / 'stream.jsonl', parser, lane)}))


if __name__ == '__main__':
    main()
