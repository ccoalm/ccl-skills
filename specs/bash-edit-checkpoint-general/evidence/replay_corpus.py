#!/usr/bin/env python3
"""Replay saved paired-eval runs through the general shell lane.

Usage: replay_corpus.py REPO BATCH_DIR...

For every saved run (runs/<task>/<arm>/<n>/stream.jsonl) it feeds each Bash
command, in order, through REPO's write-target parser and project filter, the
same calls `hooks/skill-loading.py` makes, and reports:

- the first command the lane would flag, versus the run's first Skill load;
- every command flagged, with its targets, for hand classification.

It reads only the saved streams; nothing is executed. Paths in the output are
relative to each run's world directory.
"""
import importlib.util
import json
import os
from pathlib import Path
import sys


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def calls(stream):
    cwd, out = None, []
    with open(stream, errors='replace') as handle:
        for line in handle:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get('type') == 'system' and event.get('subtype') == 'init':
                cwd = event.get('cwd')
            if event.get('type') == 'assistant':
                for item in event['message'].get('content', []):
                    if item.get('type') == 'tool_use':
                        out.append((item['name'], item.get('input', {})))
    return cwd, out


def main():
    repo = Path(sys.argv[1]).resolve()
    parser = load('replay_host_input', repo / 'hooks/host-input.py')
    lane = load('replay_skill_loading', repo / 'hooks/skill-loading.py')
    runs = sorted(stream for batch in sys.argv[2:] for stream in Path(batch).glob('runs/*/*/*/stream.jsonl'))
    totals = dict(runs=0, bash=0, flagged=0, no_load=0, no_load_caught=0, fires_live=0, bash_only=0)
    flagged_rows, no_load_rows, live_rows = [], [], []
    for stream in runs:
        cwd, items = calls(stream)
        world = str(stream.parent / 'world')
        label = '/'.join(stream.parts[-6:-1])
        totals['runs'] += 1
        first_skill = next((i for i, (name, _) in enumerate(items) if name == 'Skill'), None)
        edit_tool = any(name in ('Edit', 'Write', 'MultiEdit', 'NotebookEdit') for name, _ in items)
        totals['bash_only'] += not edit_tool
        first_flag = None
        for index, (name, args) in enumerate(items):
            if name != 'Bash':
                continue
            totals['bash'] += 1
            command = args.get('command', '')
            if not lane.may_write_from_bash(command):
                continue
            written = parser.bash_write_targets(command, cwd)
            project = lane.project_source_paths(written, cwd)
            if not project:
                continue
            totals['flagged'] += 1
            first_flag = index if first_flag is None else first_flag
            flagged_rows.append((label, index, [os.path.relpath(p, world) for p in project],
                                 command.splitlines()[0][:100]))
        if first_skill is None:
            totals['no_load'] += 1
            totals['no_load_caught'] += first_flag is not None
            no_load_rows.append((label, first_flag))
        if first_flag is not None and (first_skill is None or first_flag < first_skill):
            totals['fires_live'] += 1
            live_rows.append((label, first_flag, first_skill))
    print(json.dumps(totals))
    print('NO-LOAD', json.dumps(no_load_rows))
    print('FIRES-BEFORE-FIRST-LOAD', json.dumps(live_rows))
    for row in flagged_rows:
        print('FLAGGED', json.dumps(row, ensure_ascii=False))


if __name__ == '__main__':
    main()
