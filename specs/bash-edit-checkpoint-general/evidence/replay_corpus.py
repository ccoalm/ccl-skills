#!/usr/bin/env python3
"""Replay saved paired-eval runs through the production checkpoint decision.

Usage: replay_corpus.py REPO BATCH_DIR...

For every saved run (runs/<task>/<arm>/<n>/stream.jsonl) it rebuilds the
session transcript event by event and, at each `Bash` call, runs REPO's
`hooks/skill-loading.py` on a PreToolUse payload whose transcript holds every
event recorded up to and including that call. Each run gets its own empty
checkpoint state directory, so the once-per-context attempt behaves as live.
The decision therefore uses the hook's own completed-skill evidence, project
detection and attempt state.

It reports per run the first denied call and the first Skill call, and for
every denial whether REPO's parser finds a project source write in it. Saved
commands are only parsed, never executed. Output is counts and run labels.
"""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

# Loading another checkout's hooks must not write bytecode into it (an exported
# eval arm is compared byte for byte).
sys.dont_write_bytecode = True
import tempfile


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def events(stream):
    with open(stream, errors='replace') as handle:
        for line in handle:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                yield line if line.endswith('\n') else line + '\n', event


def replay(repo, stream, parser, lane):
    label = '/'.join(stream.parts[-6:-1])
    row = dict(run=label, bash=0, denies=0, first_deny=None, first_skill=None,
               deny_without_project_write=0, edit_tool=False)
    # A Skill counts for the cohort only when its result is not an error and the
    # hook itself would count the name as a ccl-skills skill.
    failed = {item.get('tool_use_id'): item.get('is_error') is True
              for _, event in events(stream) if event.get('type') == 'user'
              for item in (event.get('message', {}).get('content') or [])
              if isinstance(item, dict) and item.get('type') == 'tool_result'}
    with tempfile.TemporaryDirectory() as state:
        transcript = Path(state) / 'transcript.jsonl'
        cwd, index = None, 0
        env = dict(os.environ, TMPDIR=state, CLAUDE_PLUGIN_ROOT=str(repo))
        with transcript.open('w') as log:
            for line, event in events(stream):
                if event.get('type') == 'system' and event.get('subtype') == 'init':
                    cwd = event.get('cwd')
                if event.get('type') in ('assistant', 'user'):
                    log.write(line)
                    log.flush()
                if event.get('type') != 'assistant':
                    continue
                for item in event.get('message', {}).get('content', []):
                    if item.get('type') != 'tool_use':
                        continue
                    name, args = item.get('name'), item.get('input', {})
                    if (name == 'Skill' and row['first_skill'] is None and failed.get(item.get('id')) is False
                            and lane.ccl_skill_loaded([str(args.get('skill', '')).lower()])):
                        row['first_skill'] = index
                    row['edit_tool'] |= name in ('Edit', 'Write', 'MultiEdit', 'NotebookEdit')
                    if name == 'Bash':
                        row['bash'] += 1
                        payload = {'hook_event_name': 'PreToolUse', 'tool_name': 'Bash', 'tool_input': args,
                                   'session_id': 'replay', 'transcript_path': str(transcript), 'cwd': cwd}
                        result = subprocess.run([sys.executable, '-I', str(repo / 'hooks/skill-loading.py'), '{}'],
                                                input=json.dumps(payload), text=True, capture_output=True,
                                                env=env, timeout=60)
                        decision = (json.loads(result.stdout) if result.stdout.strip() else {}) \
                            .get('hookSpecificOutput', {}).get('permissionDecision')
                        if decision == 'deny':
                            row['denies'] += 1
                            row['first_deny'] = index if row['first_deny'] is None else row['first_deny']
                            command = args.get('command', '')
                            # A baseline checkout without the general lane still replays (its denials
                            # are then all counted as without a project write).
                            written = lane.project_source_paths(parser.bash_write_targets(command, cwd), cwd) \
                                if hasattr(lane, 'project_source_paths') else []
                            row['deny_without_project_write'] += not written
                    index += 1
    return row


def main():
    repo = Path(sys.argv[1]).resolve()
    parser = load('replay_host_input', repo / 'hooks/host-input.py')
    lane = load('replay_skill_loading', repo / 'hooks/skill-loading.py')
    runs = sorted(stream for batch in sys.argv[2:] for stream in Path(batch).glob('runs/*/*/*/stream.jsonl'))
    rows = [replay(repo, stream, parser, lane) for stream in runs]
    no_load = [row for row in rows if row['first_skill'] is None]
    totals = dict(
        runs=len(rows), bash=sum(row['bash'] for row in rows),
        runs_denied=sum(1 for row in rows if row['denies']),
        denies=sum(row['denies'] for row in rows),
        denies_without_project_write=sum(row['deny_without_project_write'] for row in rows),
        no_load_runs=len(no_load), no_load_denied=sum(1 for row in no_load if row['denies']),
        denied_after_a_skill_call=sum(1 for row in rows if row['denies'] and row['first_skill'] is not None
                                      and row['first_skill'] < row['first_deny']),
        bash_only_runs=sum(1 for row in rows if not row['edit_tool']))
    print(json.dumps(totals))
    for row in rows:
        if row['denies'] or row['first_skill'] is None:
            print('RUN', json.dumps(row))


if __name__ == '__main__':
    main()
