#!/usr/bin/env python3
"""Host boundary regressions; all repositories and transcripts are synthetic."""
import importlib.util
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


HOST_INPUT_PARTS = ('host_input_paths.py', 'host_input_prose.py', 'host_input_records.py')


class StandaloneHostInputTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.runtime = self.root / 'installed'
        self.foreign = self.root / 'foreign'
        self.runtime.mkdir()
        self.foreign.mkdir()
        self.entry = self.runtime / 'host-input.py'
        hooks = ROOT / 'hooks'
        shutil.copy2(hooks / self.entry.name, self.entry)
        for name in HOST_INPUT_PARTS:
            if (hooks / name).exists():  # Also admit the monolith as a RED control.
                shutil.copy2(hooks / name, self.runtime)
            (self.foreign / name).write_text('raise RuntimeError("foreign module must not run")\n')
        self.payload = {'tool_name': 'apply_patch', 'cwd': str(self.foreign),
                        'tool_input': {'command': '*** Begin Patch\n*** Delete File: file.py\n*** End Patch'}}
        self.expected = {'paths': [str(self.foreign / 'file.py')], 'malformed_patch': False}
        self.env = dict(os.environ, PYTHONPATH=str(self.foreign))

    def run_cli(self, entry):
        return subprocess.run([sys.executable, str(entry), 'paths'], input=json.dumps(self.payload),
                              text=True, capture_output=True, cwd=self.foreign, env=self.env, timeout=5)

    def test_standalone_cli_and_import_ignore_foreign_modules(self):
        alias = self.foreign / self.entry.name
        alias.symlink_to(self.entry)
        cli = self.run_cli(alias)
        self.assertEqual((cli.returncode, cli.stderr), (0, ''))
        self.assertEqual(json.loads(cli.stdout), self.expected)
        script = """import importlib.util, json, sys
before = list(sys.path)
spec = importlib.util.spec_from_file_location('isolated_normalizer', sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
assert sys.path == before
print(json.dumps(module.paths(json.load(sys.stdin))))
"""
        imported = subprocess.run([sys.executable, '-c', script, str(alias)],
                                  input=json.dumps(self.payload), text=True, capture_output=True,
                                  cwd=self.foreign, env=self.env, timeout=5)
        self.assertEqual((imported.returncode, imported.stderr), (0, ''))
        self.assertEqual(json.loads(imported.stdout), self.expected)
        self.assertFalse((self.runtime / '__pycache__').exists())

    def test_missing_sibling_exits_without_a_verdict(self):
        self.assertEqual(self.run_cli(self.entry).returncode, 0)
        for name in HOST_INPUT_PARTS:
            with self.subTest(module=name):
                part = self.runtime / name
                saved = part.read_bytes() if part.exists() else None
                part.unlink(missing_ok=True)
                try:
                    run = self.run_cli(self.entry)
                    self.assertEqual((run.returncode, run.stdout, run.stderr), (1, '', ''))
                finally:
                    if saved is not None:
                        part.write_bytes(saved)



class HostInputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.env = dict(os.environ, TMPDIR=str(self.root), GIT_CONFIG_GLOBAL='/dev/null',
                        GIT_CONFIG_SYSTEM='/dev/null')
        for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_COMMON_DIR'):
            self.env.pop(key, None)
        self.repo = self.root / 'primary'
        self.git('init', '-q', '-b', 'main', str(self.repo), cwd=self.root)
        (self.repo / '.worktree-only').touch()
        (self.repo / 'src').mkdir()
        (self.repo / 'src/file.py').write_text('before\n')
        (self.repo / '.owner-dispatch.json').write_text(json.dumps({
            'enabled': True, 'strict': True, 'product_globs': ['src/**']}))
        self.git('add', '.')
        self.git('-c', 'user.email=test@example.invalid', '-c', 'user.name=Test',
                 'commit', '-qm', 'fixture')
        self.wt = self.root / 'linked'
        self.git('worktree', 'add', '-q', '-b', 'feature', str(self.wt))

    def git(self, *args, cwd=None):
        return subprocess.run(['git', *args], cwd=cwd or self.repo, env=self.env,
                              check=True, capture_output=True)

    def run_hook(self, name, payload, *args):
        result = subprocess.run(['bash', str(ROOT / name), *args], input=json.dumps(payload),
                                text=True, capture_output=True, cwd=self.root, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        return json.loads(result.stdout) if result.stdout else {}

    def patch(self, text, cwd=None):
        return {'tool_name': 'apply_patch', 'tool_input': {'command': text},
                'cwd': str(cwd or self.repo), 'session_id': 'synthetic'}

    def decision(self, result):
        return result.get('hookSpecificOutput', {}).get('permissionDecision')

    def test_patch_targets_receive_isolation_policy(self):
        outside = self.root / 'outside-target.txt'
        outside.write_text('outside\n')
        (self.repo / 'src/out_link.txt').symlink_to(outside)
        (self.wt / 'wt_out_link.txt').symlink_to(outside)
        cases = [
            ('delete-primary-symlink-to-outside', '*** Delete File: src/out_link.txt', self.repo, 'deny'),
            ('delete-worktree-symlink-to-outside', '*** Delete File: wt_out_link.txt', self.wt, None),
            ('add', '*** Add File: new/file.py\n+new', self.repo, 'deny'),
            ('delete', '*** Delete File: src/file.py', self.repo, 'deny'),
            ('update', '*** Update File: src/file.py\n@@\n-before\n+after', self.repo, 'deny'),
            ('linked', '*** Add File: new.py\n+new', self.wt, None),
            ('multi', f'*** Add File: safe.py\n+new\n*** Delete File: {self.repo}/src/file.py', self.wt, 'deny'),
            ('move-destination', f'*** Update File: src/file.py\n*** Move to: {self.repo}/new.py\n@@\n-before\n+after', self.wt, 'deny'),
        ]
        for label, body, cwd, expected in cases:
            with self.subTest(label=label):
                value = self.run_hook('hooks/guard-edit-isolation.sh', self.patch(
                    '*** Begin Patch\n' + body + '\n*** End Patch', cwd))
                self.assertEqual(self.decision(value), expected)

    def test_unparseable_patch_denies_and_patch_text_is_never_executed(self):
        for patch_text in ('not a patch', '*** Begin Patch\n*** Add File: \n+x\n*** End Patch',
                           '*** Begin Patch\n*** Delete File: src/file.py'):
            with self.subTest(patch=patch_text):
                self.assertEqual(self.decision(self.run_hook('hooks/guard-edit-isolation.sh',
                                                            self.patch(patch_text))), 'deny')
        marker = self.root / 'executed'
        body = f'*** Begin Patch\n*** Add File: $(touch {marker})\n+x\n*** End Patch'
        self.run_hook('hooks/guard-edit-isolation.sh', self.patch(body))
        self.assertFalse(marker.exists())

    def test_owner_dispatch_checks_later_patch_targets(self):
        payload = self.patch('*** Begin Patch\n*** Add File: README.md\n+x\n'
                             '*** Delete File: src/file.py\n*** End Patch')
        self.assertEqual(self.decision(self.run_hook('scripts/owner-dispatch/owner-dispatch.sh',
                                                    payload, 'pretool')), 'deny')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Test')
        subprocess.run(['bash', str(ROOT / 'scripts/owner-dispatch/owner-dispatch.sh'),
                        'record', '--owners', 'testing-strategy'], cwd=self.repo,
                       env=self.env, check=True, capture_output=True)
        self.assertEqual(self.run_hook('scripts/owner-dispatch/owner-dispatch.sh', payload, 'pretool'), {})

    def transcript(self, events):
        path = self.root / 'transcript.jsonl'
        path.write_text(''.join(json.dumps(event) + '\n' for event in events))
        return str(path)

    def call(self, name, args, call_id='load'):
        return {'type': 'response_item', 'payload': {'type': 'function_call',
                'name': name, 'arguments': json.dumps(args), 'call_id': call_id}}

    def output(self, output, call_id='load'):
        return {'type': 'response_item', 'payload': {'type': 'function_call_output',
                'call_id': call_id, 'output': output}}

    def runtime_for_skill(self, skill):
        # A synthetic canonical source belongs to an isolated helper/runtime,
        # never to an arbitrary same-named file in the tested project.
        runtime = self.root / 'runtime'
        shutil.copytree(ROOT / 'hooks', runtime / 'hooks')
        shutil.copytree(ROOT / 'scripts/owner-dispatch', runtime / 'scripts/owner-dispatch')
        shutil.copytree(ROOT / 'agent-context', runtime / 'agent-context')
        canonical = runtime / 'skills' / skill.parent.name / 'SKILL.md'
        canonical.parent.mkdir(parents=True)
        canonical.write_bytes(skill.read_bytes())
        return runtime

    def test_codex_dispatch_replans_once_and_completed_read_satisfies_it(self):
        skill = self.repo / 'skills/multi-agent-delegation/SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_text('---\nname: multi-agent-delegation\n---\n# Loaded owner\n')
        runtime = self.runtime_for_skill(skill)
        request = self.call('exec_command', {'cmd': f'cat {skill}'})
        for label, events, expect_context in [
            ('cold', [], True), ('pending', [request], True),
            ('failed', [request, self.output('Process exited with code 1\nOutput:\nfailed')], True),
            ('mismatch', [request, self.output('Process exited with code 0\nOutput:\n' + skill.read_text(), 'other')], True),
            ('empty', [request, self.output('Process exited with code 0\nOutput:\n')], True),
            ('unrelated-output', [request, self.output('Process exited with code 0\nOutput:\nhello')], True),
            ('truncated', [request, self.output('Process exited with code 0\nOutput:\nWarning: truncated output\n' + skill.read_text().replace('Loaded', '...'))], True),
            ('completed', [request, self.output('Process exited with code 0\nOutput:\n' + skill.read_text())], False),
        ]:
            with self.subTest(label=label):
                payload = {'hook_event_name': 'PreToolUse', 'tool_name': 'spawn_agent', 'session_id': label,
                           'transcript_path': self.transcript(events)}
                value = self.run_hook(runtime / 'hooks/guard-delegation-owner.sh', payload)
                specific = value.get('hookSpecificOutput', {})
                self.assertEqual(specific.get('permissionDecision'), 'deny' if expect_context else None)
                self.assertEqual(self.run_hook(runtime / 'hooks/guard-delegation-owner.sh', payload), {})

    def test_codex_patch_transcript_triggers_extraction_backstop(self):
        marker = self.repo / 'skills/skill-extraction-workflow/SKILL.md'
        marker.parent.mkdir(parents=True)
        marker.write_text('---\nname: skill-extraction-workflow\n---\n# Extraction\n')
        patch = f'*** Begin Patch\n*** Add File: {self.repo}/hooks/new.sh\n+echo x\n*** End Patch'
        event = {'type': 'response_item', 'payload': {'type': 'custom_tool_call',
                 'name': 'apply_patch', 'call_id': 'patch', 'input': patch}}
        value = self.run_hook('hooks/skill-extraction-gate-stop.sh', {
            'session_id': 'stop-patch', 'cwd': str(self.repo),
            'transcript_path': self.transcript([event])})
        self.assertEqual(value.get('decision'), 'block')

    def test_owner_dispatch_codex_completed_read_evidence(self):
        skill = self.repo / 'skills/testing-strategy/SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_text('---\nname: testing-strategy\n---\n# Owner\n')
        runtime = self.runtime_for_skill(skill)
        request = self.call('exec_command', {'cmd': f'cat {skill}'})
        for completed, expected in ((False, 3), (True, 0)):
            events = [request]
            if completed:
                events.append(self.output('Process exited with code 0\nOutput:\n' + skill.read_text()))
            path = self.transcript(events)
            result = subprocess.run(['bash', str(runtime / 'scripts/owner-dispatch/owner-dispatch.sh'),
                                     'verify-invocations', '--owners', 'testing-strategy',
                                     '--transcript', path, '--empty-is-missing'],
                                    env=self.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, expected, result.stdout + result.stderr)

    def test_owner_patch_move_destination_and_advisory_output(self):
        patch = self.patch('*** Begin Patch\n*** Update File: README.md\n'
                           '*** Move to: src/new.py\n@@\n-before\n+after\n*** End Patch')
        self.assertEqual(self.decision(self.run_hook('scripts/owner-dispatch/owner-dispatch.sh', patch, 'pretool')), 'deny')
        config = self.repo / '.owner-dispatch.json'
        value = json.loads(config.read_text())
        value['strict'] = False
        config.write_text(json.dumps(value))
        result = self.run_hook('scripts/owner-dispatch/owner-dispatch.sh', patch, 'pretool')
        self.assertNotIn('permissionDecision', result['hookSpecificOutput'])
        self.assertIn('additionalContext', result['hookSpecificOutput'])

    def test_owner_patch_deny_wins_over_an_earlier_advisory(self):
        config = self.wt / '.owner-dispatch.json'
        value = json.loads(config.read_text())
        value['strict'] = False
        config.write_text(json.dumps(value))
        soft = f'*** Add File: {self.wt}/src/soft.py\n+new'
        hard = f'*** Delete File: {self.repo}/src/file.py'
        advisory = self.run_hook('scripts/owner-dispatch/owner-dispatch.sh', self.patch(
            f'*** Begin Patch\n{soft}\n*** End Patch'), 'pretool')
        self.assertIn('additionalContext', advisory['hookSpecificOutput'])
        self.assertEqual(self.decision(self.run_hook('scripts/owner-dispatch/owner-dispatch.sh',
                         self.patch(f'*** Begin Patch\n{hard}\n*** End Patch'), 'pretool')), 'deny')
        for first, second in ((soft, hard), (hard, soft)):
            with self.subTest(first=first):
                result = self.run_hook('scripts/owner-dispatch/owner-dispatch.sh', self.patch(
                    f'*** Begin Patch\n{first}\n{second}\n*** End Patch'), 'pretool')
                self.assertEqual(self.decision(result), 'deny')

    def test_claude_isolation_survives_missing_python_or_helper(self):
        isolated = self.root / 'isolated'
        isolated.mkdir()
        copy = isolated / 'guard-edit-isolation.sh'
        copy.write_text((ROOT / 'hooks/guard-edit-isolation.sh').read_text())
        commands = self.root / 'no-python'
        commands.mkdir()
        for command in ('bash', 'cat', 'dirname', 'jq', 'git', 'awk', 'realpath'):
            (commands / command).symlink_to(shutil.which(command))
        original_path = self.env['PATH']
        for mode in ('missing-helper', 'missing-python'):
            hook = str(copy) if mode == 'missing-helper' else 'hooks/guard-edit-isolation.sh'
            self.env['PATH'] = original_path if mode == 'missing-helper' else str(commands)
            try:
                for tool, field in (('Edit', 'file_path'), ('Write', 'file_path'),
                                    ('MultiEdit', 'file_path'), ('NotebookEdit', 'notebook_path')):
                    for cwd, expected in ((self.repo, 'deny'), (self.wt, None)):
                        for path in (str(cwd / 'src/file.py'), 'src/file.py'):
                            with self.subTest(mode=mode, tool=tool, cwd=cwd, path=path):
                                payload = {'tool_name': tool, 'cwd': str(cwd),
                                           'tool_input': {field: path}}
                                value = self.run_hook(hook, payload)
                                self.assertEqual(self.decision(value), expected)
                                if expected is None:
                                    self.assertEqual(value, {})
            finally:
                self.env['PATH'] = original_path

    def test_completed_extraction_read_allows_and_prose_does_not(self):
        skill = self.repo / 'skills/skill-extraction-workflow/SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_text('---\nname: skill-extraction-workflow\n---\n# Owner\n')
        runtime = self.runtime_for_skill(skill)
        edit = self.call('apply_patch', {'command': '*** Begin Patch\n*** Add File: hooks/new.sh\n+x\n*** End Patch'}, 'patch')
        request = self.call('exec_command', {'cmd': f'cat {skill}'})
        for name, extra, expected in [
            ('prose', [{'type': 'response_item', 'payload': {'type': 'message', 'role': 'assistant', 'content': [
                {'type': 'output_text', 'text': 'Launching skill: ccl-skills:skill-extraction-workflow'}]}}], 'block'),
            ('pending', [request], 'block'),
            ('loaded', [request, self.output('Process exited with code 0\nOutput:\n' + skill.read_text())], None),
        ]:
            with self.subTest(name=name):
                result = self.run_hook(runtime / 'hooks/skill-extraction-gate-stop.sh', {
                    'session_id': name, 'cwd': str(self.repo),
                    'transcript_path': self.transcript([edit, *extra])})
                self.assertEqual(result.get('decision'), expected)

    def test_relative_symlink_patch_target_and_missing_normalizer(self):
        for link_name in ('protected', 'protected\u0085target'):
            link = self.wt / link_name
            link.symlink_to(self.repo, target_is_directory=True)
            patch = self.patch(f'*** Begin Patch\n*** Add File: {link_name}/new/file.py\n+x\n*** End Patch', self.wt)
            self.assertEqual(self.decision(self.run_hook('hooks/guard-edit-isolation.sh', patch)), 'deny')
        isolated_hooks = self.root / 'isolated-hooks'
        isolated_hooks.mkdir()
        for name in ('guard-edit-isolation.sh', 'guard-delegation-owner.sh', 'skill-extraction-gate-stop.sh'):
            (isolated_hooks / name).write_text((ROOT / 'hooks' / name).read_text())
        self.assertEqual(self.decision(self.run_hook(str(isolated_hooks / 'guard-edit-isolation.sh'), patch)), 'deny')
        payload = {'tool_name': 'spawn_agent', 'session_id': 'missing',
                   'transcript_path': self.transcript([])}
        for name in ('guard-delegation-owner.sh', 'skill-extraction-gate-stop.sh'):
            result = self.run_hook(str(isolated_hooks / name), payload)
            self.assertIn('unavailable', result['systemMessage'])

    def test_claude_extraction_invocation_semantics_are_preserved(self):
        skill = self.repo / 'skills/skill-extraction-workflow/SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_text('# Owner\n')
        edit = {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Edit',
                 'input': {'file_path': str(self.repo / 'hooks/new.sh')}}]}}
        invoke = {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Skill',
                   'input': {'skill': 'ccl-skills:skill-extraction-workflow'}}]}}
        for label, events, expected in [('missing', [edit], 'block'), ('invoked', [invoke, edit], None)]:
            result = self.run_hook('hooks/skill-extraction-gate-stop.sh', {
                'session_id': label, 'transcript_path': self.transcript(events)})
            self.assertEqual(result.get('decision'), expected)

    def test_extraction_backstop_scope_checks_every_path_component(self):
        checkout = self.root / 'skills' / 'ccl'
        marker = checkout / 'skills/skill-extraction-workflow/SKILL.md'
        marker.parent.mkdir(parents=True)
        marker.write_text('# Owner\n')
        edit = {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Edit',
                 'input': {'file_path': str(checkout / 'skills/sample-owner/SKILL.md')}}]}}
        result = self.run_hook('hooks/skill-extraction-gate-stop.sh', {
            'session_id': 'ancestor', 'cwd': str(checkout), 'transcript_path': self.transcript([edit])})
        self.assertEqual(result.get('decision'), 'block')

    def test_truncated_transcripts_never_supply_partial_verification(self):
        marker = self.repo / 'skills/skill-extraction-workflow/SKILL.md'
        marker.parent.mkdir(parents=True)
        marker.write_text('# Synthetic extraction owner\n')
        leading = [
            {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'id': 'owner',
             'name': 'Skill', 'input': {'skill': 'ccl-skills:product-rd-workflow'}}]}},
            {'type': 'user', 'message': {'content': [{'type': 'tool_result',
             'tool_use_id': 'owner', 'content': 'Loaded'}]}}]
        edit = {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Edit',
                'input': {'file_path': str(self.repo / 'hooks/late.sh')}}]}}
        for label, padding in (
                ('events', [{'type': 'ignored'}] * 20000),
                ('one entry', [{'type': 'ignored', 'text': 'x' * (16 * 1024 * 1024)}]),
                ('bytes', [{'type': 'ignored', 'text': 'x' * 900000}] * 20)):
            path = self.transcript(leading + padding + [edit])
            with self.subTest(limit=label, consumer='helper'):
                result = subprocess.run(['python3', str(ROOT / 'hooks/host-input.py'),
                                         'transcript', path, str(self.repo)],
                                        capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                summary = json.loads(result.stdout)
                self.assertFalse(summary['verifiable'])
                self.assertTrue(summary['truncated'])
                self.assertEqual(summary['completed_skills'], [])
                self.assertEqual(summary['edit_paths'], [])
            for hook in ('skill-extraction-gate-stop.sh', 'proposed-next-stop.sh'):
                with self.subTest(limit=label, consumer=hook):
                    result = self.run_hook('hooks/' + hook, {
                        'session_id': 'limit-' + label, 'cwd': str(self.repo),
                        'transcript_path': path, 'hook_event_name': 'Stop',
                        'stop_hook_active': False, 'last_assistant_message': 'Synthetic private status.'})
                    if hook == 'skill-extraction-gate-stop.sh':
                        message = result.get('systemMessage', '')
                        self.assertIn('history is too large', message)
                        self.assertIn('check is incomplete', message)
                        self.assertIn('does not block your task', message)
                        self.assertNotIn('backstop', message)
                    else:
                        self.assertIn('unverified', result.get('systemMessage', '').lower())
                    self.assertNotIn('decision', result)
                    self.assertNotIn('Synthetic private status', json.dumps(result))
                    repeat = self.run_hook('hooks/' + hook, {
                        'session_id': 'limit-' + label, 'cwd': str(self.repo),
                        'transcript_path': path, 'hook_event_name': 'Stop',
                        'stop_hook_active': False, 'last_assistant_message': 'Synthetic private status.'})
                    self.assertEqual(repeat, {}, 'unchanged incomplete checks must not repeat notices')

    def test_large_image_does_not_hide_the_session_from_the_end_of_turn_check(self):
        skill = self.repo / 'skills/skill-extraction-workflow/SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_text('# Owner\n')
        image = {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': 'shot', 'content': [
            {'type': 'image', 'source': {'type': 'base64', 'data': 'A' * (5 * 1024 * 1024)}}]}]}}
        edit = {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Edit',
                 'input': {'file_path': str(self.repo / 'hooks/new.sh')}}]}}
        invoke = {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Skill',
                   'input': {'skill': 'ccl-skills:skill-extraction-workflow'}}]}}
        for label, events, expected in (('missing', [image, edit], 'block'), ('invoked', [invoke, image, edit], None),
                                        ('no edit', [image], None)):
            with self.subTest(session=label):
                result = self.run_hook('hooks/skill-extraction-gate-stop.sh', {
                    'session_id': 'image-' + label, 'transcript_path': self.transcript(events)})
                self.assertEqual(result.get('decision'), expected)
                self.assertNotIn('systemMessage', result)

    def test_long_history_recovers_positive_evidence_after_compaction(self):
        for owner, hook, expected in (
                ('skill-extraction-workflow', 'skill-extraction-gate-stop.sh', {}),
                ('product-rd-workflow', 'proposed-next-stop.sh', {'decision': 'block'})):
            skill = self.repo / 'skills' / owner / 'SKILL.md'
            skill.parent.mkdir(parents=True, exist_ok=True)
            skill.write_text(f'---\nname: {owner}\n---\n# Synthetic owner\n')
            runtime = self.root / owner
            shutil.copytree(ROOT / 'hooks', runtime / 'hooks')
            canonical = runtime / 'skills' / owner / 'SKILL.md'
            canonical.parent.mkdir(parents=True)
            shutil.copy2(skill, canonical)
            hosts = ('claude', 'codex')
            if owner == 'skill-extraction-workflow':
                hosts += ('claude-pending', 'claude-failed')
            for host in hosts:
                with self.subTest(owner=owner, host=host):
                    boundaries = {'claude': {'type': 'system', 'subtype': 'compact_boundary'},
                                  'codex': {'type': 'compacted', 'payload': {}}}
                    loads = {
                        'claude': [
                            {'type': 'assistant', 'message': {'content': [{'type': 'tool_use',
                             'id': 'load', 'name': 'Skill', 'input': {'skill': 'ccl-skills:' + owner}}]}},
                            {'type': 'user', 'message': {'content': [{'type': 'tool_result',
                             'tool_use_id': 'load', 'content': 'Loaded'}]}}],
                        'codex': [self.call('exec_command', {'cmd': f'cat {skill}'}),
                                  self.output('Process exited with code 0\nOutput:\n' + skill.read_text())]}
                    family = host.split('-')[0]
                    invocation = loads[family]
                    if host == 'claude-pending':
                        invocation = invocation[:1]
                    elif host == 'claude-failed':
                        invocation[1]['message']['content'][0]['is_error'] = True
                    events = [{'type': 'ignored'}] * 20001 + [boundaries[family]] + invocation
                    result = self.run_hook(runtime / 'hooks' / hook, {
                        'session_id': owner + host, 'turn_id': owner + host, 'cwd': str(self.repo),
                        'transcript_path': self.transcript(events), 'hook_event_name': 'Stop',
                        'stop_hook_active': False, 'last_assistant_message': 'Checks recorded.'})
                    self.assertEqual({k: v for k, v in result.items() if k != 'reason'}, expected)

    def test_notice_does_not_suppress_checks_or_other_sessions(self):
        path = self.transcript([{'type': 'ignored'}] * 20001)
        agent_path = self.root / 'agent.jsonl'
        agent_path.write_text('{}\n')
        payload = {'session_id': 'first', 'cwd': str(self.repo), 'transcript_path': path,
                   'agent_transcript_path': str(agent_path),
                   'hook_event_name': 'Stop', 'stop_hook_active': False,
                   'last_assistant_message': 'Checks recorded.'}
        for hook in ('skill-extraction-gate-stop.sh', 'proposed-next-stop.sh'):
            with self.subTest(hook=hook):
                self.assertIn('systemMessage', self.run_hook('hooks/' + hook, payload))
                self.assertEqual(self.run_hook('hooks/' + hook, payload), {})
                self.assertIn('systemMessage', self.run_hook('hooks/' + hook,
                              dict(payload, session_id='second')))
                self.assertIn('systemMessage', self.run_hook('hooks/' + hook,
                              dict(payload, agent_id='sibling')))
        replacement = self.root / 'replacement.jsonl'
        replacement.write_bytes(Path(path).read_bytes())
        replacement.replace(path)
        self.assertIn('systemMessage', self.run_hook('hooks/proposed-next-stop.sh', payload))
        self.assertEqual(self.run_hook('hooks/proposed-next-stop.sh', payload), {})
        with Path(path).open('a') as stream:
            stream.write(json.dumps({'type': 'system', 'subtype': 'compact_boundary'}) + '\n')
            stream.write(json.dumps({'type': 'assistant', 'message': {'content': [
                {'type': 'text', 'text': 'proposed-next: run local checks'}]}}) + '\n')
        active = dict(payload, turn_id='recovered-turn')
        self.assertEqual(self.run_hook('hooks/proposed-next-stop.sh', active).get('decision'), 'block')
        self.assertEqual(self.run_hook('hooks/proposed-next-stop.sh', active), {})
        self.assertEqual(self.run_hook('hooks/proposed-next-stop.sh',
                                     dict(active, stop_hook_active=True)), {})

    def test_concurrent_incomplete_notice_is_claimed_once(self):
        payload = {'session_id': 'parallel', 'cwd': str(self.repo),
                   'transcript_path': self.transcript([{'type': 'ignored'}] * 20001),
                   'hook_event_name': 'Stop', 'stop_hook_active': False,
                   'last_assistant_message': 'Checks recorded.'}
        for hook in ('skill-extraction-gate-stop.sh', 'proposed-next-stop.sh'):
            with self.subTest(hook=hook), ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(lambda _: self.run_hook('hooks/' + hook, payload), range(4)))
                self.assertEqual(sum('systemMessage' in result for result in results), 1)
                self.assertTrue(all('decision' not in result for result in results))

    def test_unavailable_notice_state_keeps_truthful_output(self):
        payload = {'session_id': 'unsafe-state', 'cwd': str(self.repo),
                   'transcript_path': self.transcript([{'type': 'ignored'}] * 20001),
                   'hook_event_name': 'Stop', 'stop_hook_active': False,
                   'last_assistant_message': 'Checks recorded.'}
        victim = self.root / 'untouched'
        victim.mkdir()
        (self.root / ('ccl-skill-loading-' + str(os.getuid()))).symlink_to(victim)
        for hook in ('skill-extraction-gate-stop.sh', 'proposed-next-stop.sh'):
            for identity in ({}, {'session_id': None}):
                with self.subTest(hook=hook, identity=identity):
                    for _ in range(2):
                        result = self.run_hook('hooks/' + hook, dict(payload, **identity))
                        self.assertIn('systemMessage', result)
                        self.assertNotIn('decision', result)
        self.assertEqual(list(victim.iterdir()), [])
        runtime = self.root / 'minimal-hooks'
        runtime.mkdir()
        for name in ('host-input.py', *HOST_INPUT_PARTS, 'proposed-next-stop.sh', 'skill-extraction-gate-stop.sh'):
            shutil.copy2(ROOT / 'hooks' / name, runtime / name)
        for body in (None, 'raise RuntimeError("synthetic-private-detail")\n', 'invalid syntax !\n'):
            helper = runtime / 'skill-loading.py'
            if body is not None:
                helper.write_text(body)
            for hook, text in (('skill-extraction-gate-stop.sh', 'check is incomplete'),
                               ('proposed-next-stop.sh', 'unverified: transcript scan')):
                with self.subTest(optional_helper=body, hook=hook):
                    for _ in range(2):
                        result = self.run_hook(runtime / hook, payload)
                        self.assertIn(text, result.get('systemMessage', ''))
                        self.assertNotIn('synthetic-private-detail', json.dumps(result))
                        self.assertNotIn('decision', result)

    def test_long_history_without_positive_current_evidence_stays_unknown(self):
        marker = {'type': 'system', 'subtype': 'compact_boundary'}
        request = {'type': 'assistant', 'message': {'content': [{'type': 'tool_use',
                   'id': 'load', 'name': 'Skill', 'input': {'skill': 'ccl-skills:product-rd-workflow'}}]}}
        failed = {'type': 'user', 'message': {'content': [{'type': 'tool_result',
                  'tool_use_id': 'load', 'is_error': True, 'content': 'Failed'}]}}
        success = {'type': 'user', 'message': {'content': [{'type': 'tool_result',
                   'tool_use_id': 'load', 'content': 'Loaded'}]}}
        for label, tail in [('empty-context', [marker]), ('pending-owner', [marker, request]),
                            ('failed-owner', [marker, request, failed]),
                            ('no-boundary', [request]),
                            ('completed-without-boundary', [request, success]),
                            # A next-step reminder in a large session still takes a call, not a restored text.
                            ('owner-put-back-by-the-host', [marker, self.restored('product-rd-workflow')]),
                            ('invalid-context', [marker, None])]:
            for check, text in (('extraction-overflow', 'too large for the skill workflow check'),
                                ('proposed-next', 'unverified: transcript scan')):
                with self.subTest(label=label, check=check):
                    result = self.ask(check, label, tail)
                    self.assertIn(text, result.get('systemMessage', ''))
                    self.assertNotIn('decision', result)

    def ask(self, check, session, tail):
        """The answer of an end-of-turn check in a session that is too large to read from its start.

        Asks the check itself: a shell wrapper hides a crash and may show the same notice for it.
        """
        result = subprocess.run(['python3', str(ROOT / 'hooks/host-input.py'), check], input=json.dumps({
            'session_id': session, 'turn_id': session, 'cwd': str(self.repo),
            'transcript_path': self.transcript([{'type': 'ignored'}] * 20001 + tail),
            'hook_event_name': 'Stop', 'stop_hook_active': False,
            'last_assistant_message': 'Checks recorded.'}),
            text=True, capture_output=True, cwd=self.root, env=self.env)
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        return json.loads(result.stdout) if result.stdout else {}

    def restored(self, name, ending=''):
        """The record Claude Code writes when it puts a loaded skill back after a compaction."""
        return {'type': 'attachment', 'attachment': {'type': 'invoked_skills', 'skills': [
            {'name': 'ccl-skills:' + name, 'path': 'plugin:' + name, 'content': '# Rules' + ending}]}}

    def test_large_session_shows_no_size_notice_when_the_host_put_the_workflow_back(self):
        # The question is whether the session loaded the workflow, so a cut text answers it too.
        cut = '\n\n[... skill content truncated for compaction; use Read on the skill path]'
        for name, ending, quiet in (('skill-extraction-workflow', '', True),
                                    ('skill-extraction-workflow', cut, True), ('tighten-doc', '', False)):
            with self.subTest(name=name, ending=ending):
                result = self.ask('extraction-overflow', name + ending[:4], [
                    {'type': 'system', 'subtype': 'compact_boundary'}, self.restored(name, ending)])
                if quiet:
                    self.assertEqual(result, {})
                else:
                    self.assertIn('too large for the skill workflow check', result.get('systemMessage', ''))

    def test_large_session_is_rejected_before_parsing_records(self):
        path = self.root / 'large.jsonl'
        with path.open('wb') as stream:
            stream.write(b'{}\n')
            stream.truncate(17 * 1024 * 1024)
        spec = importlib.util.spec_from_file_location('bounded_probe', ROOT / 'hooks/host-input.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.object(module.json, 'loads', side_effect=AssertionError('record parsed')):
            with self.assertRaises(module.TranscriptTruncated):
                module.transcript(str(path), str(self.repo))

    def test_extraction_helper_failures_explain_task_impact_without_private_details(self):
        for invalid in ('null', '{', '[]'):
            with self.subTest(input=invalid):
                result = subprocess.run(['python3', str(ROOT / 'hooks/host-input.py'),
                                         'extraction-overflow'], input=invalid,
                                        text=True, capture_output=True, env=self.env)
                self.assertEqual(result.returncode, 0, result.stderr)
                message = json.loads(result.stdout)['systemMessage']
                self.assertIn('Skill workflow check incomplete', message)
                self.assertNotIn('Delivery handoff', message)
        runtime = self.root / 'runtime'
        runtime.mkdir()
        hook = runtime / 'skill-extraction-gate-stop.sh'
        shutil.copy2(ROOT / 'hooks/skill-extraction-gate-stop.sh', hook)
        helper = runtime / 'host-input.py'
        payload = {'session_id': 'helper-failure', 'cwd': str(self.repo),
                   'transcript_path': self.transcript([])}
        for label, body, explanation in (
                ('read-failure', 'raise OSError("synthetic-private-detail")\n',
                 'conversation history could not be read'),
                ('missing-helper', None, 'local helper is unavailable')):
            with self.subTest(label=label):
                if body is None:
                    helper.unlink(missing_ok=True)
                else:
                    helper.write_text(body)
                result = self.run_hook(hook, payload)
                message = result.get('systemMessage', '')
                self.assertIn(explanation, message)
                self.assertIn('does not block your task', message)
                self.assertNotIn('history is too large', message)
                self.assertNotIn('synthetic-private-detail', message)
                self.assertNotIn(str(self.root), message)
                self.assertNotIn('decision', result)


class QuestionContextTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = dict(os.environ, XDG_CONFIG_HOME=str(Path(self.tmp.name) / 'xdg'))

    def ask(self, tool, *questions):
        payload = {'hook_event_name': 'PreToolUse', 'tool_name': tool,
                   'tool_input': {'questions': [{'question': q, 'options': []} for q in questions]}}
        result = subprocess.run(['bash', str(ROOT / 'hooks/guard-question-context.sh')],
                                input=json.dumps(payload), text=True, capture_output=True,
                                env=self.env, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else {}

    def test_a_bare_ask_is_denied_on_both_question_tools(self):
        for tool in ('AskUserQuestion', 'question'):
            for text in ('前端框架怎么搭？', 'Which option?', 'Merge now?',
                         'Background done.', '方案一还是方案二', 'Choose one: merge or wait?',
                         'Note: Which option?', '注意：选哪个方案？', '注意；选哪个方案？',
                         'Which option?\nA or B', 'Should we\nmerge this now?', 'Note; Which option?',
                         '要现在合并，还是等明天？', '选方案一，或者方案二？',
                         'Should we release at 5 a.m. or 8 p.m.?',
                         'Should we pick e.g. Postgres or SQLite?'):
                with self.subTest(tool=tool, text=text):
                    output = self.ask(tool, text)['hookSpecificOutput']
                    self.assertEqual(output['permissionDecision'], 'deny')
                    self.assertIn('one sentence of current state', output['permissionDecisionReason'])

    def test_a_question_with_current_state_passes(self):
        for text in ('前端是 800 行手写 JS，要交给别人维护。前端框架怎么搭？',
                     'Tests pass and the PR is open. Should I merge it?',
                     'Status: the build is green.\nWhich release channel?',
                     '现状：评审两轮都通过；是否现在合并？', '构建已通过，是否现在合并？',
                     '构建通过。是否合并？', '测试全绿，要现在合并，还是等明天？', 'CI OK. Merge?',
                     "The dialog now reads 'Save?'. Ship it?",
                     "It's ready and the PR's checks pass. Ship it?",
                     '提示写着「确认覆盖？」；是否继续执行？'):
            with self.subTest(text=text):
                self.assertEqual(self.ask('AskUserQuestion', text), {})

    def test_every_question_must_carry_its_state(self):
        output = self.ask('AskUserQuestion', 'The build is green. Ship it?', 'Which channel?')
        reason = output['hookSpecificOutput']['permissionDecisionReason']
        self.assertIn('question 2 is only the ask', reason)
        self.assertNotIn('Which channel?', reason)  # popup text is not echoed into the denial

    def test_other_tools_malformed_input_and_own_style_stay_quiet(self):
        self.assertEqual(self.ask('Bash', 'Which option?'), {})
        for raw in ('not json', '{"tool_name": "AskUserQuestion", "tool_input": {"questions": "x"}}',
                    '{"tool_name": "AskUserQuestion"}'):
            with self.subTest(raw=raw):
                result = subprocess.run(['bash', str(ROOT / 'hooks/guard-question-context.sh')], input=raw,
                                        text=True, capture_output=True, env=self.env, timeout=10)
                self.assertEqual((result.returncode, result.stdout), (0, ''))
        style = Path(self.tmp.name) / 'xdg/ccl-skills/handoff-style.md'
        style.parent.mkdir(parents=True)
        style.write_text('Ask in one line.\n', encoding='utf-8')
        self.assertEqual(self.ask('AskUserQuestion', 'Which option?'), {})

    def test_unclosed_quote_and_comma_runs_stay_linear(self):
        import time
        started = time.monotonic()
        output = self.ask('AskUserQuestion', '「' * 100000 + '？')
        self.assertEqual(output['hookSpecificOutput']['permissionDecision'], 'deny')
        output2 = self.ask('AskUserQuestion', '，还是' * 30000 + '？')
        self.assertEqual(output2['hookSpecificOutput']['permissionDecision'], 'deny')
        self.assertLess(time.monotonic() - started, 2.0)


class ContextTranscriptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        module_path = self.root / 'hooks/host-input.py'
        module_path.parent.mkdir()
        for name in (module_path.name, *HOST_INPUT_PARTS):
            shutil.copy2(ROOT / 'hooks' / name, module_path.parent)
        spec = importlib.util.spec_from_file_location('host_input', module_path)
        self.helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.helper)
        self.skill = self.root / 'skills/example-owner/SKILL.md'
        self.skill.parent.mkdir(parents=True)
        self.source = '---\nname: example-owner\ndescription: Synthetic owner\n---\n# Owner\n\nRead all rules.\nLast required rule.\n'
        self.skill.write_text(self.source)
        self.path = self.root / 'transcript.jsonl'
        self.path.touch()

    def append(self, *events):
        with self.path.open('a') as stream:
            for event in events:
                stream.write(json.dumps(event) + '\n')

    def call(self, command=None, call_id='read'):
        return {'type': 'response_item', 'payload': {'type': 'function_call',
                'name': 'exec_command', 'call_id': call_id,
                'arguments': json.dumps({'cmd': command or f'cat {self.skill}'})}}

    def output(self, body=None, call_id='read', code=0):
        return {'type': 'response_item', 'payload': {'type': 'function_call_output',
                'call_id': call_id, 'output': f'Process exited with code {code}\nOutput:\n' +
                (self.source if body is None else body)}}

    def claude(self, call_id='owner'):
        return ({'type': 'assistant', 'message': {'content': [{'type': 'tool_use',
                 'id': call_id, 'name': 'Skill', 'input': {'skill': 'ccl-skills:example-owner'}}]}},
                {'type': 'user', 'message': {'content': [{'type': 'tool_result',
                 'tool_use_id': call_id, 'content': 'Loaded'}]}})

    def summary(self, offset=0):
        return self.helper.context_transcript(str(self.path), str(self.root), offset)

    def test_audit_requires_full_current_body_not_name_or_frontmatter(self):
        for output in ('name: example-owner\n', ''.join(self.source.splitlines(True)[:4]), self.source):
            with self.subTest(output=output):
                self.path.write_text('')
                self.append(self.call(), self.output(output))
                summary = self.helper.transcript(str(self.path), str(self.root))
                self.assertEqual(summary['completed_skills'],
                                 ['ccl-skills:example-owner'] if output == self.source else [])

    def test_foreign_short_skill_cannot_claim_canonical_owner(self):
        canonical = self.root / 'skills/multi-agent-delegation/SKILL.md'
        canonical.parent.mkdir()
        canonical.write_text(self.source.replace('example-owner', 'multi-agent-delegation'))
        foreign = self.root / 'project/skills/multi-agent-delegation/SKILL.md'
        foreign.parent.mkdir(parents=True)
        foreign.write_text('---\nname: multi-agent-delegation\n---\n# loaded\n')
        self.append(self.call('cat skills/multi-agent-delegation/SKILL.md'), self.output(foreign.read_text()))
        project = str(foreign.parents[2])
        with patch.dict(os.environ, {'CLAUDE_PLUGIN_ROOT': project}):
            for summary in (self.helper.context_transcript(str(self.path), project),
                            self.helper.transcript(str(self.path), project)):
                self.assertEqual(summary['completed_skills'], [])
                self.assertTrue(summary['unverifiable_reads'])

    def test_identical_copy_preserves_full_and_chunked_source_evidence(self):
        copy = self.root / 'project/skills/example-owner/SKILL.md'
        copy.parent.mkdir(parents=True)
        copy.write_bytes(self.skill.read_bytes())
        self.append(self.call(f'cat {copy}'), self.output())
        self.assertEqual(self.summary()['completed_skills'], ['ccl-skills:example-owner'])
        self.path.write_text('')
        for first, last in ((1, 4), (5, 8)):
            self.append(self.call(f"sed -n '{first},{last}p' {copy}", str(first)),
                        self.output(''.join(self.source.splitlines(True)[first - 1:last]), str(first)))
        self.assertEqual(self.summary()['completed_skills'], ['ccl-skills:example-owner'])
        self.skill.write_text(self.source + 'New canonical requirement.\n')
        self.assertEqual(self.summary()['completed_skills'], [])

    def test_missing_canonical_source_cannot_be_replaced_by_project_file(self):
        foreign = self.root / 'project/skills/example-owner/SKILL.md'
        foreign.parent.mkdir(parents=True)
        foreign.write_bytes(self.skill.read_bytes())
        self.skill.unlink()
        self.append(self.call(f'cat {foreign}'), self.output())
        self.assertEqual(self.summary()['completed_skills'], [])

    def test_native_boundaries_reset_current_evidence_but_preserve_audit(self):
        for boundary in ({'type': 'system', 'subtype': 'compact_boundary'},
                         {'type': 'compacted', 'payload': {'message': 'Synthetic summary'}}):
            with self.subTest(boundary=boundary):
                self.path.write_text('')
                self.append(*self.claude())
                before = self.summary()
                self.append(boundary)
                after = self.summary()
                self.assertTrue(after['context_complete'])
                self.assertTrue(after['verifiable'])
                self.assertEqual(after['completed_skills'], [])
                self.assertNotEqual(before['context_id'], after['context_id'])
                self.assertEqual(self.helper.transcript(str(self.path), str(self.root))['completed_skills'],
                                 ['ccl-skills:example-owner'])
                self.append(*self.claude('fresh'))
                fresh = self.summary()
                self.assertEqual(fresh['context_id'], after['context_id'])
                self.assertEqual(fresh['completed_skills'], ['ccl-skills:example-owner'])

    def test_pending_requests_never_pair_across_either_boundary(self):
        for boundary in ({'type': 'system', 'subtype': 'compact_boundary'},
                         {'type': 'compacted', 'payload': {}}):
            for request, result in (self.claude(), (self.call(), self.output())):
                with self.subTest(boundary=boundary, host=request['type']):
                    self.path.write_text('')
                    self.append(request, boundary, result)
                    self.assertEqual(self.summary()['completed_skills'], [])
                    self.assertEqual(self.helper.transcript(str(self.path), str(self.root))['completed_skills'], [])

    def test_only_native_top_level_boundary_resets_context(self):
        self.append(*self.claude())
        first = self.summary()
        self.append({'type': 'system', 'subtype': 'compact_boundary', 'isSidechain': True},
                    {'type': 'assistant', 'message': {'content': [{'type': 'text',
                     'text': json.dumps({'type': 'compacted', 'payload': {}})}]}},
                    {'type': 'compacted', 'payload': 'unsupported'})
        self.assertEqual(self.summary()['context_id'], first['context_id'])
        self.assertEqual(self.summary()['completed_skills'], first['completed_skills'])

    def test_current_full_read_and_disjoint_literal_sed_coverage(self):
        chunks = [(5, 8), (1, 2), (3, 4)]
        for index, (first, last) in enumerate(chunks):
            self.append(self.call(f"sed -n '{first},{last}p' {self.skill}", str(index)),
                        self.output(''.join(self.source.splitlines(True)[first - 1:last]), str(index)))
            self.assertEqual(self.summary()['completed_skills'],
                             ['ccl-skills:example-owner'] if index == 2 else [])
        self.assertEqual(self.helper.transcript(str(self.path), str(self.root))['completed_skills'],
                         ['ccl-skills:example-owner'])

    def test_sed_counts_lf_lines_and_preserves_unicode_body(self):
        self.source = self.source.replace('Read all rules.', 'Read all\u2028rules.')
        self.skill.write_text(self.source)
        self.append(self.call(f"sed -n '1,8p' {self.skill}"), self.output())
        self.assertEqual(self.summary()['completed_skills'], ['ccl-skills:example-owner'])

    def test_literal_cat_multiple_files_and_relative_workdir(self):
        second = self.root / 'skills/second-owner/SKILL.md'
        second.parent.mkdir()
        second_source = self.source.replace('example-owner', 'second-owner')
        second.write_text(second_source)
        request = self.call()
        request['payload']['arguments'] = json.dumps({
            'cmd': 'cat -- example-owner/SKILL.md second-owner/SKILL.md', 'workdir': 'skills'})
        self.append(request, self.output(self.source + second_source))
        self.assertEqual(self.summary()['completed_skills'],
                         ['ccl-skills:example-owner', 'ccl-skills:second-owner'])

    def test_failed_claude_completion_consumes_request(self):
        request, result = self.claude()
        failed = json.loads(json.dumps(result))
        failed['message']['content'][0]['is_error'] = True
        self.append(request, failed, result)
        self.assertEqual(self.summary()['completed_skills'], [])

    def test_large_entry_is_read_and_older_damage_can_be_discarded(self):
        # A large image is a normal entry. Only the budget for the whole record bounds it.
        self.append({'type': 'ignored', 'text': 'x' * (5 * 1024 * 1024)}, self.call(), self.output())
        self.assertTrue(self.summary()['context_complete'])
        self.assertEqual(self.summary()['completed_skills'], ['ccl-skills:example-owner'])
        # What a large entry says counts too: this one opens a new context.
        self.append({'type': 'compacted', 'payload': {'message': 'x' * (2 * 1024 * 1024)}})
        self.assertTrue(self.summary()['context_complete'])
        self.assertEqual(self.summary()['completed_skills'], [])
        self.append({'type': 'ignored', 'text': 'x' * (16 * 1024 * 1024)}, self.call(), self.output())
        self.assertFalse(self.summary()['context_complete'])
        self.assertEqual(self.summary()['completed_skills'], [])
        self.append({'type': 'system', 'subtype': 'compact_boundary'}, *self.claude(),
                    {'type': 'ignored', 'text': 'x' * (5 * 1024 * 1024)})
        self.assertTrue(self.summary()['context_complete'])
        self.assertEqual(self.summary()['completed_skills'], ['ccl-skills:example-owner'])

    def test_a_damaged_entry_counts_only_until_a_later_compaction(self):
        with self.path.open('a') as stream:
            stream.write('{damaged\n')
        self.append(*self.claude())
        self.assertFalse(self.summary()['context_complete'])
        self.append({'type': 'system', 'subtype': 'compact_boundary'}, *self.claude())
        self.assertTrue(self.summary()['context_complete'])
        self.assertEqual(self.summary()['completed_skills'], ['ccl-skills:example-owner'])

    def test_a_record_that_grows_past_the_budget_while_it_is_read_is_truncated(self):
        self.path.write_text('')
        empty = os.stat(self.path)
        for sizes in ((16,), (9, 9)):
            with self.subTest(sizes=sizes):
                self.path.write_text('')
                self.append(*({'type': 'ignored', 'text': 'x' * (size * 1024 * 1024)} for size in sizes))
                with patch.object(self.helper.os, 'fstat', return_value=empty), \
                        self.assertRaises(self.helper.TranscriptTruncated):
                    list(self.helper.transcript_lines(str(self.path)))

    def test_partial_failed_truncated_and_mismatched_reads_never_complete(self):
        # A failed or cut output counts only for the lines that it still has.
        for variant in ('partial', 'failed', 'truncated', 'mismatch', 'pending'):
            with self.subTest(variant=variant):
                self.path.write_text('')
                self.append(self.call(f"sed -n '1,4p' {self.skill}", 'first'),
                            self.output(''.join(self.source.splitlines(True)[:4]), 'first'))
                self.append(self.call(f"sed -n '5,8p' {self.skill}", 'second'))
                body = ''.join(self.source.splitlines(True)[4:])
                if variant == 'partial':
                    body = body.splitlines(True)[0]
                elif variant == 'failed':
                    body = 'sed: read error\n'
                elif variant == 'truncated':
                    body = 'Warning: truncated output\n' + body.splitlines(True)[-1]
                elif variant == 'mismatch':
                    body = 'different body\n'
                if variant != 'pending':
                    self.append(self.output(body, 'second', 1 if variant == 'failed' else 0))
                self.assertEqual(self.summary()['completed_skills'], [])

    def test_chunk_coverage_does_not_cross_compaction_or_file_revision(self):
        self.append(self.call(f"sed -n '1,4p' {self.skill}", 'first'),
                    self.output(''.join(self.source.splitlines(True)[:4]), 'first'),
                    {'type': 'compacted', 'payload': {}},
                    self.call(f"sed -n '5,8p' {self.skill}", 'second'),
                    self.output(''.join(self.source.splitlines(True)[4:]), 'second'))
        self.assertEqual(self.summary()['completed_skills'], [])
        self.assertEqual(self.helper.transcript(str(self.path), str(self.root))['completed_skills'], [])
        self.path.write_text('')
        self.append(self.call(), self.output())
        self.skill.write_text(self.source + 'New required rule.\n')
        self.assertEqual(self.summary()['completed_skills'], [])

    def test_compound_skill_reads_are_explicitly_unverifiable_and_never_executed(self):
        marker = self.root / 'executed'
        self.append(self.call(f'cat {self.skill}; touch {marker}'), self.output(self.source[:-20]))
        summary = self.summary()
        self.assertEqual(summary['completed_skills'], [])
        self.assertFalse(summary['verifiable'])
        self.assertTrue(summary['unverifiable_reads'])
        self.assertFalse(marker.exists())
        self.append(self.call(call_id='repair'), self.output(call_id='repair'))
        repaired = self.summary()
        self.assertTrue(repaired['context_complete'])
        self.assertTrue(repaired['unverifiable_reads'])
        self.assertEqual(repaired['completed_skills'], ['ccl-skills:example-owner'])

    def script(self, *texts, call_id='script', listed=True):
        """A code-mode script and the texts that the model received from it."""
        shown = [{'type': 'input_text', 'text': text} for text in ('Script completed\nOutput:\n', *texts)]
        return ({'type': 'response_item', 'payload': {'type': 'custom_tool_call', 'name': 'exec', 'call_id': call_id,
                 'input': f'text(await tools.exec_command({{cmd: "for s in x; do cat {self.skill}; done"}}))'}},
                {'type': 'response_item', 'payload': {'type': 'custom_tool_call_output', 'call_id': call_id,
                 'output': shown if listed else '\n'.join(texts)}})

    def test_a_skill_counts_when_the_model_received_all_of_its_text(self):
        other = self.root / 'skills/second-owner/SKILL.md'
        other.parent.mkdir()
        other.write_text(self.source.replace('example-owner', 'second-owner'))
        self.source = self.source.replace('# Owner\n', '# Owner\nOutput:\n')
        self.skill.write_text(self.source)
        both = ['ccl-skills:example-owner', 'ccl-skills:second-owner']
        loop = f'== one\n{self.source}\n== two\n{other.read_text()}'
        # The cuts leave long and short pieces of a line. No line is longer than a slice.
        slices = [self.source[at:at + 30] for at in range(0, len(self.source), 30)]

        def apart(*texts):
            """All but the `---` lines, then each text from a call of its own."""
            return [event for index, text in enumerate((self.source.replace('---\n', ''), *texts))
                    for event in self.script(text, call_id=str(index))]
        for case, events, expected in (
                ('loop in a shell command', (self.call('for s in x; do cat $s; done'), self.output(loop)), both),
                ('loop in a script', self.script(loop), both),
                ('output as one string', self.script(loop, listed=False), both),
                ('printed as JSON', self.script(json.dumps({'exit_code': 0, 'output': self.source})), both[:1]),
                ('JSON in a list', self.script(json.dumps([['example', 8, self.source]])), both[:1]),
                ('slices in one script', self.script(*slices), both[:1]),
                ('slices over several calls', [event for index, part in enumerate(slices)
                                               for event in self.script(part, call_id=str(index))], both[:1]),
                ('slices of plain commands', [event for index, part in enumerate(slices) for event in (
                    self.call('tail -c +1 x | head -c 30', str(index)), self.output(part, str(index)))], both[:1]),
                ('JSON from a plain command', (self.call('python3 x'), self.output(json.dumps({'a': self.source}))), both[:1]),
                ('results of commands with their header in a script', self.script(
                    *(f'Process exited with code 0\nOutput:\n{part}' for part in slices)), both[:1]),
                ('the skill has a line like the header', self.script(json.dumps({'a': self.source})), both[:1]),
                ('text of a header after the skill', self.script(self.source + '\nOutput:\nx', listed=False), both[:1]),
                ('a short piece alone, later as the end of a cut line', apart(json.dumps(['-']), 'x\n--', '-\nx'), both[:1]),
                ('the command failed later', (self.call('cat x; false'), self.output(self.source, code=1)), both[:1])):
            with self.subTest(case=case):
                self.path.write_text('')
                self.append(*events)
                summary = self.summary()
                self.assertEqual(summary['completed_skills'], expected)
                self.assertEqual(summary['requested_skills'], expected)
                self.assertEqual(self.helper.transcript(str(self.path), str(self.root))['completed_skills'], expected)

    def test_a_skill_does_not_count_when_the_model_received_only_a_part(self):
        lines = self.source.splitlines(True)
        half = len(self.source) // 2
        returned = {'type': 'event_msg', 'payload': {'type': 'item_completed', 'item': {
            'type': 'CommandExecution', 'status': 'completed', 'exit_code': 0, 'aggregated_output': self.source,
            'command': ['/bin/bash', '-lc', f'for s in x; do cat {self.skill}; done']}}}
        for case, events in (
                ('one line is missing', self.script(''.join(lines[:-2] + lines[-1:]))),
                ('the middle of a line is missing', self.script(''.join(lines[:-1]) + 'Last req', 'uired rule.\n'[3:])),
                ('the command returned it, the script printed a part', (returned, *self.script(''.join(lines[:5])))),
                ('a header stands between two pieces', self.script(''.join(lines[:-1]) + 'Last req\nOutput:\nuired rule.\n')),
                ('one piece is not both ends of a line', self.script(
                    self.source.replace('---\n', ''), json.dumps(['--']))),
                ('a compaction in between', (*self.script(self.source[:half], call_id='1'),
                                             {'type': 'compacted', 'payload': {}},
                                             *self.script(self.source[half:], call_id='2'))),
                ('half a line before a compaction, all the rest after it', (
                    *self.script('Last req', call_id='1'), {'type': 'compacted', 'payload': {}},
                    *self.script(''.join(lines[:-1]), 'uired rule.\n', call_id='2'))),
                ('the call began before a compaction', (self.script()[0], {'type': 'compacted', 'payload': {}},
                                                        self.script(self.source)[1])),
                ('another text under the same name', self.script(self.source.replace('all rules', 'some rules'))),
                ('only sent, not received', (self.call("cat > copy <<'E'\n" + self.source + 'E'), self.output('')))):
            with self.subTest(case=case):
                self.path.write_text('')
                self.append(*events)
                self.assertEqual(self.summary()['completed_skills'], [])
                self.assertEqual(self.helper.transcript(str(self.path), str(self.root))['completed_skills'], [])

    def test_many_outputs_that_end_in_the_same_short_piece_stay_cheap(self):
        self.skill.write_text(''.join(f'- rule {number}\n' for number in range(4000)))
        received = self.helper.ReceivedSkills()
        received.start('read')
        started = time.process_time()
        for _ in range(8000):
            received.add('read', 'x\n- ')
        self.assertLess(time.process_time() - started, 2)

    def test_the_number_of_items_in_one_context_is_bounded(self):
        received = self.helper.ReceivedSkills()
        received.MAX_ITEMS = 5
        for unrelated, expected in ((4, []), (3, ['ccl-skills:example-owner'])):
            received.reset()
            received.start('read')
            self.assertEqual(received.add('read', [1] * unrelated), [])
            self.assertEqual(received.add('read', self.source), expected)

    def test_recent_native_context_survives_large_omitted_prefix(self):
        for padding in ([{'type': 'ignored'}] * 20010,
                        [{'type': 'ignored', 'text': 'x' * 900000}] * 20):
            with self.subTest(padding_count=len(padding)):
                self.path.write_text('')
                self.append(*padding, {'type': 'compacted', 'payload': {}}, self.call(), self.output())
                summary = self.summary()
                self.assertTrue(summary['context_complete'])
                self.assertTrue(summary['verifiable'])
                self.assertEqual(summary['completed_skills'], ['ccl-skills:example-owner'])

    def test_truncated_unknown_prefix_or_malformed_current_record_is_not_verified(self):
        self.append(*([{'type': 'ignored'}] * 20001), self.call(), self.output())
        summary = self.summary()
        self.assertFalse(summary['context_complete'])
        self.assertFalse(summary['verifiable'])
        self.assertIsNone(summary['context_id'])
        self.assertEqual(summary['completed_skills'], [])
        self.path.write_text('')
        self.append({'type': 'compacted', 'payload': {}}, self.call(), self.output())
        with self.path.open('a') as stream:
            stream.write('{incomplete')
        self.assertFalse(self.summary()['context_complete'])
        self.assertFalse(self.summary()['verifiable'])
        self.assertEqual(self.summary()['completed_skills'], [])

    def test_postcompact_high_watermark_handles_late_boundary_flush(self):
        self.append(self.call(call_id='old'))
        offset = self.path.stat().st_size
        self.append(self.output(call_id='old'), self.call(call_id='new'), self.output(call_id='new'))
        summary = self.summary(offset)
        self.assertTrue(summary['context_complete'])
        self.assertTrue(summary['verifiable'])
        self.assertEqual(summary['completed_skills'], ['ccl-skills:example-owner'])
        self.assertEqual(summary['context_id'], f'offset:{offset}')
        self.path.write_text('')
        self.append(self.call(call_id='old'))
        offset = self.path.stat().st_size
        self.append(self.output(call_id='old'))
        self.assertEqual(self.summary(offset)['completed_skills'], [])
        self.append({'type': 'compacted', 'payload': {}})
        native = self.summary(offset)
        self.assertNotEqual(native['context_id'], f'offset:{offset}')
        self.append(*self.claude())
        self.assertEqual(self.summary(offset)['context_id'], native['context_id'])

    def test_invalid_offset_or_nonregular_file_is_unknown(self):
        for offset in (-1, True, '0', 1):
            with self.subTest(offset=offset):
                self.assertFalse(self.summary(offset)['context_complete'])
        self.path.unlink()
        os.mkfifo(self.path)
        self.assertFalse(self.summary()['context_complete'])
        self.path.unlink()
        self.assertFalse(self.summary()['context_complete'])

    def test_deeply_nested_current_record_cannot_escape_as_parser_exception(self):
        self.path.write_text('{"type":"ignored","payload":' + '[' * 2000 + '0' + ']' * 2000 + '}\n')
        summary = self.summary()
        # Older Python JSON decoders reject this depth; newer iterative decoders
        # can parse it. Both must return a bounded summary with no skill proof.
        self.assertIsInstance(summary['context_complete'], bool)
        self.assertEqual(summary['completed_skills'], [])


if __name__ == '__main__':
    unittest.main()
