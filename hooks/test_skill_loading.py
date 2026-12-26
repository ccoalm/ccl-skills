#!/usr/bin/env python3
"""Bounded skill-loading checkpoints on synthetic host events and files."""
import ast
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


class HookFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.log = self.root / 'transcript.jsonl'
        self.log.write_text('')
        self.env = dict(os.environ, TMPDIR=str(self.root), CLAUDE_PLUGIN_ROOT=str(ROOT))
        for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_COMMON_DIR', 'GIT_INDEX_FILE'):
            self.env.pop(key, None)

    def payload(self, tool='Edit', **extra):
        return {'hook_event_name': 'PreToolUse', 'tool_name': tool,
                'tool_input': {'file_path': str(self.root / 'source.py')},
                'session_id': 'synthetic', 'transcript_path': str(self.log),
                'cwd': str(self.root), **extra}

    def run_hook(self, payload, name='owner-dispatch-guard.sh'):
        result = subprocess.run(['bash', str(ROOT / 'hooks' / name)],
                                input=json.dumps(payload), text=True, capture_output=True,
                                env=self.env, cwd=self.root, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        return json.loads(result.stdout) if result.stdout else {}

    def decision(self, value):
        return value.get('hookSpecificOutput', {}).get('permissionDecision')

    def assert_stopped(self, payload, hook='owner-dispatch-guard.sh'):
        result = self.run_hook(payload, hook)
        self.assertEqual(self.decision(result), 'deny')
        return result['hookSpecificOutput']['permissionDecisionReason']

    def assert_passes(self, payload):
        # Asks the check itself: when it crashes, the wrappers let the call through and drop the error.
        result = subprocess.run(['python3', str(ROOT / 'hooks/skill-loading.py')], input=json.dumps(payload),
                                text=True, capture_output=True, env=self.env, cwd=self.root, timeout=10)
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        answer = json.loads(result.stdout) if result.stdout else {}
        self.assertIsNone(self.decision(answer))
        # A check that could not decide lets the call through as well, but says so.
        self.assertNotIn('systemMessage', answer)

    def append(self, *events):
        with self.log.open('a') as stream:
            for event in events:
                stream.write(json.dumps(event) + '\n')

    def loaded(self, ident='load'):
        self.append({'type': 'assistant', 'message': {'content': [
            {'type': 'tool_use', 'id': ident, 'name': 'Skill',
             'input': {'skill': 'ccl-skills:multi-agent-delegation'}}]}},
            {'type': 'user', 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': ident, 'content': 'Loaded owner'}]}})

    def compact_event(self, event, **extra):
        return self.run_hook({'hook_event_name': event, 'session_id': 'synthetic',
                              'transcript_path': str(self.log), 'cwd': str(self.root), **extra},
                             'skill-context-compact.sh')

    def compact(self, **extra):
        self.assertEqual(self.compact_event('PreCompact', **extra), {})
        return self.compact_event('PostCompact', **extra)

    def boundary(self):
        self.append({'type': 'compacted', 'payload': {'message': 'summary'}})

    def attempts(self):
        return len(list(self.root.glob('ccl-skill-loading-*/*/attempt-*')))

    def ccl_checkout(self):
        root = self.root / 'ccl'
        (root / 'skills' / 'skill-extraction-workflow').mkdir(parents=True)
        (root / 'skills' / 'skill-extraction-workflow' / 'SKILL.md').write_text('marker')
        (root / 'skills' / 'sample-owner' / 'references').mkdir(parents=True)
        (root / 'hooks').mkdir()
        return root

    def extraction_loaded(self, ident='ext'):
        self.append({'type': 'assistant', 'message': {'content': [
            {'type': 'tool_use', 'id': ident, 'name': 'Skill',
             'input': {'skill': 'ccl-skills:skill-extraction-workflow'}}]}},
            {'type': 'user', 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': ident, 'content': 'Loaded owner'}]}})

    def load(self, name, ident='load'):
        return ({'type': 'assistant', 'message': {'content': [
            {'type': 'tool_use', 'id': ident, 'name': 'Skill', 'input': {'skill': name}}]}},
            {'type': 'user', 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': ident, 'content': 'Loaded owner'}]}})

    def skill_loaded(self, name, ident):
        self.append(*self.load(name, ident))


class SkillLoadingTests(HookFixture):
    def test_default_checkpoint_without_repo_opt_in_replans_once(self):
        result = self.run_hook(self.payload())
        self.assertEqual(self.decision(result), 'deny')
        reason = result['hookSpecificOutput']['permissionDecisionReason']
        self.assertIn('multi-agent-delegation', reason)
        self.assertIn('implementation', reason.lower())
        self.assertNotIn('permissionDecision":"ask', json.dumps(result))
        self.assertEqual(self.run_hook(self.payload()), {})

    def test_first_edit_with_the_product_workflow_loaded_names_its_stage_references(self):
        self.skill_loaded('ccl-skills:product-rd-workflow', 'rd')
        result = self.run_hook(self.payload())
        self.assertEqual(self.decision(result), 'deny')
        reason = result['hookSpecificOutput']['permissionDecisionReason']
        self.assertIn('references/stage-plan-and-design.md', reason)
        self.assertIn('references/stage-quality-and-landing.md', reason)
        for name in ('stage-plan-and-design.md', 'stage-quality-and-landing.md'):
            self.assertTrue((ROOT / 'skills/product-rd-workflow/references' / name).is_file(), name)

    def test_first_edit_without_the_product_workflow_does_not_name_its_stage_references(self):
        self.skill_loaded('ccl-skills:go-microservice-dev', 'go')
        result = self.run_hook(self.payload())
        self.assertEqual(self.decision(result), 'deny')
        self.assertNotIn('stage-plan-and-design', result['hookSpecificOutput']['permissionDecisionReason'])

    def test_shared_skill_edit_names_the_extraction_owner_at_the_first_edit(self):
        root = self.ccl_checkout()
        target = root / 'skills' / 'sample-owner' / 'scripts' / 'gate.sh'
        target.parent.mkdir(parents=True)
        result = self.run_hook(self.payload(tool_input={'file_path': str(target)}))
        self.assertEqual(self.decision(result), 'deny')
        reason = result['hookSpecificOutput']['permissionDecisionReason']
        self.assertIn('skill-extraction-workflow', reason)
        self.assertIn('charter', reason.lower())

    def test_shared_skill_markdown_edit_reaches_the_checkpoint(self):
        root = self.ccl_checkout()
        target = root / 'skills' / 'sample-owner' / 'references' / 'rule.md'
        result = self.run_hook(self.payload(tool_input={'file_path': str(target)}))
        self.assertEqual(self.decision(result), 'deny')
        self.assertIn('skill-extraction-workflow',
                      result['hookSpecificOutput']['permissionDecisionReason'])

    def test_markdown_outside_a_ccl_checkout_still_skips_the_checkpoint(self):
        outside = self.root / 'product' / 'skills' / 'thing' / 'notes.md'
        outside.parent.mkdir(parents=True)
        self.assertEqual(self.run_hook(self.payload(tool_input={'file_path': str(outside)})), {})
        cached = self.ccl_checkout() / 'skills' / 'sample-owner' / 'SKILL.md'
        # An installed plugin copy carries the same marker; only the cache exclusion skips it.
        cache_root = self.root / 'plugins' / 'cache' / 'ccl'
        (cache_root / 'skills' / 'skill-extraction-workflow').mkdir(parents=True)
        (cache_root / 'skills' / 'skill-extraction-workflow' / 'SKILL.md').write_text('marker')
        plugin_cache = cache_root / 'skills' / 'x' / 'SKILL.md'
        plugin_cache.parent.mkdir(parents=True)
        self.assertEqual(self.run_hook(self.payload(tool_input={'file_path': str(plugin_cache)})), {})
        # The checkpoint is still unspent for a real shared-skill edit.
        result = self.run_hook(self.payload(tool_input={'file_path': str(cached)}))
        self.assertEqual(self.decision(result), 'deny')

    def test_checkout_under_an_ancestor_named_like_a_surface_is_recognised(self):
        root = self.root / 'skills' / 'ccl'
        (root / 'skills' / 'skill-extraction-workflow').mkdir(parents=True)
        (root / 'skills' / 'skill-extraction-workflow' / 'SKILL.md').write_text('marker')
        target = root / 'skills' / 'sample-owner' / 'SKILL.md'
        target.parent.mkdir(parents=True)
        result = self.run_hook(self.payload(tool_input={'file_path': str(target)}))
        self.assertEqual(self.decision(result), 'deny')
        self.assertIn('skill-extraction-workflow',
                      result['hookSpecificOutput']['permissionDecisionReason'])

    def test_codex_install_copy_is_exempt_like_the_plugin_cache(self):
        install = self.root / '.codex' / 'ccl'
        (install / 'skills' / 'skill-extraction-workflow').mkdir(parents=True)
        (install / 'skills' / 'skill-extraction-workflow' / 'SKILL.md').write_text('marker')
        target = install / 'skills' / 'x' / 'SKILL.md'
        target.parent.mkdir(parents=True)
        self.assertEqual(self.run_hook(self.payload(tool_input={'file_path': str(target)})), {})
        self.assertEqual(self.decision(self.run_hook(self.payload())), 'deny')

    def test_shared_skill_edit_with_the_owner_loaded_keeps_the_generic_reason(self):
        root = self.ccl_checkout()
        self.extraction_loaded()
        target = root / 'hooks' / 'gate.sh'
        result = self.run_hook(self.payload(tool_input={'file_path': str(target)}))
        self.assertEqual(self.decision(result), 'deny')
        self.assertNotIn('charter', result['hookSpecificOutput']['permissionDecisionReason'].lower())

    def bash(self, command, cwd, session='synthetic'):
        return self.payload('Bash', tool_input={'command': command}, cwd=str(cwd), session_id=session)

    def shared_files(self):
        root = self.ccl_checkout()
        (root / 'skills' / 'sample-owner' / 'SKILL.md').write_text('a\n')
        (root / 'skills' / 'sample-owner' / 'references' / 'rule.md').write_text('a\n')
        (root / 'hooks' / 'gate.sh').write_text('a\n')
        return root

    def test_bash_write_to_the_shared_surface_reaches_the_checkpoint(self):
        root = self.shared_files()
        commands = [
            'printf x > skills/sample-owner/references/rule.md',
            'echo x >> hooks/gate.sh',
            'ls 2>/dev/null >|hooks/gate.py',
            "cat <<'EOF' > skills/sample-owner/SKILL.md\nit's > a body\nEOF",
            'printf x | tee -a hooks/gate.py',
            "sed -i '' 's/a/b/' skills/sample-owner/SKILL.md",
            "sed -i.bak -e 's/a/b/' hooks/gate.sh",
            "perl -pi -e 's/a/b/' hooks/gate.sh",
            'cp /tmp/draft.md skills/sample-owner/references/rule.md',
            'mv /tmp/draft.md skills/sample-owner/references/',
            'touch hooks/new.py',
            'rm -f skills/sample-owner/references/rule.md',
            "python3 -c \"open('skills/sample-owner/SKILL.md', 'w').write('x')\"",
            "python3 - <<'EOF'\nfrom pathlib import Path\nPath('hooks/gate.py').write_text('x')\nEOF",
            "node -e \"require('fs').writeFileSync('hooks/gate.mjs', 'x')\"",
            "bash -c 'echo x > hooks/gate.sh'",
            "cd skills/sample-owner && sed -i '' 's/a/b/' SKILL.md",
            'FOO=1 sudo tee hooks/gate.sh < /dev/null',
            'sudo -u root tee hooks/gate.sh',
            'printf x >skills/sample-owner/SKILL.md',
            'cat skills/sample-owner/SKILL.md;rm hooks/gate.sh',
            '# refresh the gate\necho x > hooks/gate.sh',
            'mv skills/sample-owner/references/rule.md /tmp/',
            'git mv skills/sample-owner/references/rule.md skills/sample-owner/references/moved.md',
            'git rm -q hooks/gate.sh',
            "python3 -c \"open('hooks/gate.py', mode='w').write('x')\"",
            "python3 -c \"from pathlib import Path; Path('hooks/gate.py').open('a').write('x')\"",
            '# <<EOF\nprintf x > hooks/gate.sh',
            "echo 'a <<EOF'\nprintf x > hooks/gate.sh",
            '(cd /tmp); printf x > hooks/gate.sh',
            'cd /tmp | true; printf x > hooks/gate.sh',
            "(cd skills/sample-owner && sed -i '' 's/a/b/' SKILL.md)",
            'rsync -t /tmp/draft.py hooks/gate.py',
            'rm -r hooks/gate.sh',
            'truncate -s 0 hooks/gate.sh',
            '(printf x)>hooks/gate.py',
            'printf x;>hooks/gate.py',
            "perl -pi -e's/a/b/' hooks/gate.sh",
            "sed -i -e's/a/b/' hooks/gate.sh",
            'git mv /tmp/draft.py hooks/',
            "python3 - <<'EOF'\nwith open(\n        'hooks/gate.py', 'w') as out:\n    out.write('x')\nEOF",
            'D=.; cd "$D"; touch hooks/gate.py',
            'cd -P . && touch hooks/gate.py',
        ]
        for index, command in enumerate(commands):
            with self.subTest(command=command):
                result = self.run_hook(self.bash(command, root, 'bash-%d' % index))
                self.assertEqual(self.decision(result), 'deny')
                reason = result['hookSpecificOutput']['permissionDecisionReason']
                self.assertIn('skill-extraction-workflow', reason)
                self.assertIn('charter', reason.lower())

    def test_absolute_bash_write_from_another_directory_reaches_the_checkpoint(self):
        root = self.shared_files()
        result = self.run_hook(self.bash('echo x > ' + str(root / 'hooks' / 'gate.sh'), self.root))
        self.assertEqual(self.decision(result), 'deny')

    def test_read_only_and_off_surface_bash_does_not_spend_the_checkpoint(self):
        root = self.shared_files()
        outside = self.root / 'product' / 'skills' / 'thing'
        outside.mkdir(parents=True)
        cache_root = self.root / 'plugins' / 'cache' / 'ccl'
        (cache_root / 'skills' / 'skill-extraction-workflow').mkdir(parents=True)
        (cache_root / 'skills' / 'skill-extraction-workflow' / 'SKILL.md').write_text('marker')
        commands = [
            'cat skills/sample-owner/SKILL.md',
            'grep -n x hooks/gate.sh > /tmp/out.txt',
            'sed -n 1,20p skills/sample-owner/SKILL.md',
            'git diff -- hooks/ 2>/dev/null',
            'ls skills >/dev/null 2>&1',
            'wc -l hooks/gate.sh 2>&1',
            "grep '>' skills/sample-owner/SKILL.md",
            'echo "a > hooks/gate.sh"',
            "git log --format='%H > %s' -- skills",
            "python3 -c \"print(open('skills/sample-owner/SKILL.md').read())\"",
            "python3 -c \"s = open('skills/sample-owner/SKILL.md').read(); open('/tmp/o.md', 'w').write(s)\"",
            "cat > /tmp/notes.md <<'EOF'\nsee skills/sample-owner/SKILL.md > old\nEOF",
            'cp skills/sample-owner/SKILL.md /tmp/copy.md',
            'echo {} > hooks/hooks.json',
            'echo x > ' + str(outside / 'notes.md'),
            'echo x > ' + str(cache_root / 'skills' / 'x.md'),
            'echo x > "$HOME/skills/x.md"',
            "echo 'unbalanced > hooks/gate.sh",
            'echo \\> hooks/gate.sh',
            "grep -c '>' skills/sample-owner/SKILL.md && grep -c '|' hooks/gate.sh",
            "python3 -c \"from pathlib import Path; Path('/tmp/o').write_text(Path('skills/sample-owner/SKILL.md').read_text())\"",
            "python3 - <<'EOF'\nwith open('skills/sample-owner/SKILL.md') as r, open('/tmp/o', 'w') as w:\n    w.write(r.read())\nEOF",
            "git commit -F - <<'EOF'\nRefresh the gate\n\n> see hooks/gate.sh\nEOF",
            'ls skills # then > hooks/gate.sh',
            "python3 -c \"# open('hooks/gate.py', 'w')\"",
            "node -e \"// require('fs').writeFileSync('hooks/gate.mjs', 'x')\"",
            'git rm -n -- hooks/gate.sh',
            'git mv --dry-run hooks/gate.sh hooks/moved.sh',
            'rsync -n /tmp/draft.py hooks/gate.py',
            'rsync -av --dry-run /tmp/draft.py hooks/gate.py',
            "python3 - <<'EOF'\nprint(\"open('hooks/gate.py', 'w')\")\nEOF",
            "bash -n -c 'echo x > hooks/gate.py'",
            'env -C /tmp touch hooks/gate.py',
            'env --chdir=/tmp touch hooks/gate.py',
            "python3 - <<'EOF'\nexample = \"\"\"\nopen('hooks/gate.py', 'w')\n\"\"\"\nprint(example)\nEOF",
            'echo x > /tmp/x.md ' + ' ' * 70000 + '> hooks/gate.sh',
        ]
        # A fresh actor per command: one false positive must not spend the
        # attempt that every later row would otherwise pass on vacuously.
        for index, command in enumerate(commands):
            with self.subTest(command=command):
                self.assertEqual(self.run_hook(self.bash(command, root, 'quiet-%d' % index)), {})
        self.assertEqual(self.attempts(), 0)
        self.assertEqual(self.decision(self.run_hook(self.payload())), 'deny')

    def test_one_command_yields_a_bounded_number_of_targets(self):
        spec = importlib.util.spec_from_file_location('ccl_host_input_bound', ROOT / 'hooks/host-input.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        operands = ' '.join('hooks/gate%d.py' % index for index in range(1000))
        code = "python3 -c \"" + ''.join("open('hooks/w%d.py', 'w'); " % index for index in range(1000)) + "\""
        redirects = 'echo x ' + ' '.join('>hooks/r%d.py' % index for index in range(1000))
        path_input = module._path_input
        resolve = path_input._target
        for command in ('touch ' + operands, code, redirects):
            with self.subTest(command=command[:20]):
                self.assertLess(len(command), 65536)
                calls = []
                # The bound is on path work, not only on the returned list.
                with patch.object(path_input, '_target', side_effect=lambda *a: calls.append(a) or resolve(*a)):
                    targets = module.bash_write_targets(command, str(self.root))
                self.assertLessEqual(len(calls), path_input.MAX_TARGETS)
                self.assertEqual(len(targets), path_input.MAX_TARGETS)
                self.assertTrue(targets[0].endswith(('gate0.py', 'w0.py', 'r0.py')))

    def test_bash_write_with_the_extraction_owner_loaded_is_not_checkpointed(self):
        root = self.shared_files()
        self.extraction_loaded()
        self.assertIsNone(self.decision(self.run_hook(self.bash('echo x > hooks/gate.sh', root))))
        self.assertEqual(self.attempts(), 0)

    def test_bash_write_after_an_edit_checkpoint_in_the_same_context_is_not_denied_again(self):
        root = self.shared_files()
        self.assertEqual(self.decision(self.run_hook(self.payload())), 'deny')
        self.assertEqual(self.run_hook(self.bash('echo x > hooks/gate.sh', root)), {})
        self.assertEqual(self.attempts(), 1)

    def test_native_patch_and_all_targets(self):
        patch = '*** Begin Patch\n*** Add File: README.md\n+doc\n*** Add File: src/new.ts\n+code\n*** End Patch'
        value = self.run_hook(self.payload('apply_patch', tool_input={'command': patch}))
        self.assertEqual(self.decision(value), 'deny')

    def test_read_only_document_and_unparseable_edits_do_not_consume_checkpoint(self):
        for tool, args in [('Read', {'file_path': 'source.py'}),
                           ('Bash', {'command': 'cat source.py'}),
                           ('Edit', {'file_path': 'README.md'}),
                           ('apply_patch', {'command': '*** Begin Patch\n*** Add File: README.md\n+doc\n*** End Patch'})]:
            with self.subTest(tool=tool, args=args):
                self.assertEqual(self.run_hook(self.payload(tool, tool_input=args)), {})
        self.assertEqual(self.decision(self.run_hook(self.payload())), 'deny')

    def test_existing_malformed_patch_denial_is_not_changed(self):
        result = self.run_hook(self.payload('apply_patch', tool_input={'command': 'invalid'}))
        self.assertEqual(self.decision(result), 'deny')
        self.assertIn('malformed', result['hookSpecificOutput']['permissionDecisionReason'])

    def test_session_actor_and_transcript_scopes_are_independent(self):
        self.assertEqual(self.decision(self.run_hook(self.payload())), 'deny')
        for extra in ({'session_id': 'other'}, {'agent_id': 'worker-a'}, {'agent_id': 'worker-b'}):
            with self.subTest(extra=extra):
                self.assertEqual(self.decision(self.run_hook(self.payload(**extra))), 'deny')
                self.assertEqual(self.run_hook(self.payload(**extra)), {})
        other = self.root / 'other.jsonl'
        other.write_text('')
        self.assertEqual(self.decision(self.run_hook(self.payload(transcript_path=str(other)))), 'deny')

    def test_native_compaction_boundary_rearms_without_erasing_old_audit(self):
        self.loaded()
        self.assertEqual(self.decision(self.run_hook(self.payload())), 'deny')
        self.append({'type': 'system', 'subtype': 'compact_boundary', 'compactMetadata': {'trigger': 'auto'}})
        self.assertEqual(self.decision(self.run_hook(self.payload())), 'deny')
        self.assertEqual(self.run_hook(self.payload()), {})
        self.append({'type': 'compacted', 'payload': {'message': 'summary'}})
        self.assertEqual(self.decision(self.run_hook(self.payload())), 'deny')

    def test_quoted_compaction_does_not_rearm(self):
        self.run_hook(self.payload())
        self.append({'type': 'user', 'message': {'content': [
            {'type': 'text', 'text': '{"type":"compacted","payload":{}}'}]}})
        self.assertEqual(self.run_hook(self.payload()), {})

    def test_postcompact_rearms_before_transcript_boundary_is_flushed(self):
        self.loaded()
        self.run_hook(self.payload())
        result = self.compact()
        self.assertEqual(result, {})
        self.assertEqual(self.decision(self.run_hook(self.payload())), 'deny')
        # A deferred boundary for the same completed compaction is not another
        # checkpoint. Only an actual later PostCompact event rearms this window.
        self.append({'type': 'compacted', 'payload': {'message': 'summary'}})
        self.assertEqual(self.run_hook(self.payload()), {})

    def test_missing_identity_and_unwritable_state_never_deny_forever(self):
        for payload in (self.payload(session_id=''), self.payload(transcript_path=None)):
            self.assertNotEqual(self.decision(self.run_hook(payload)), 'deny')
        self.env['TMPDIR'] = str(self.root / 'does-not-exist')
        self.assertNotEqual(self.decision(self.run_hook(self.payload())), 'deny')

    def test_existing_engine_deny_ask_and_advisory_are_preserved(self):
        plugin = self.root / 'plugin'
        engine = plugin / 'scripts/owner-dispatch/owner-dispatch.sh'
        engine.parent.mkdir(parents=True)
        self.env['CLAUDE_PLUGIN_ROOT'] = str(plugin)
        for decision in ('deny', 'ask'):
            value = {'hookSpecificOutput': {'hookEventName': 'PreToolUse',
                     'permissionDecision': decision, 'permissionDecisionReason': 'existing boundary'}}
            engine.write_text("#!/bin/sh\nprintf '%s\\n' '" + json.dumps(value) + "'\n")
            self.assertEqual(self.run_hook(self.payload()), value)
        advisory = {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'additionalContext': 'existing advisory'}}
        engine.write_text("#!/bin/sh\nprintf '%s\\n' '" + json.dumps(advisory) + "'\n")
        value = self.run_hook(self.payload())
        self.assertEqual(self.decision(value), 'deny')
        self.assertEqual(value['hookSpecificOutput']['additionalContext'], 'existing advisory')
        self.assertEqual(self.run_hook(self.payload()), advisory)

    def test_missing_routing_rule_does_not_spend_attempt(self):
        spec = importlib.util.spec_from_file_location('checkpoint_rule_test', ROOT / 'hooks/skill-loading.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.dict(os.environ, self.env), patch.object(module, 'routing_rule', side_effect=ValueError):
            with self.assertRaises(ValueError):
                module.handle(self.payload(), {})
        self.assertEqual(self.attempts(), 0)
        self.assertEqual(self.decision(self.run_hook(self.payload())), 'deny')

    def test_invalid_engine_output_falls_back_to_original_bytes(self):
        engine = self.root / 'plugin/scripts/owner-dispatch/owner-dispatch.sh'
        engine.parent.mkdir(parents=True)
        self.env['CLAUDE_PLUGIN_ROOT'] = str(self.root / 'plugin')
        for output in ('diagnostic\n{"decision":"block"}', '[]', '{"decision":"block"}\n{}'):
            with self.subTest(output=output):
                engine.write_text("#!/bin/sh\nprintf '%s' '" + output + "'\n")
                result = subprocess.run(['bash', str(ROOT / 'hooks/owner-dispatch-guard.sh')],
                                        input=json.dumps(self.payload()), text=True, capture_output=True,
                                        env=self.env, cwd=self.root, timeout=10)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stderr, '')
                self.assertEqual(result.stdout, output)
                self.assertEqual(self.attempts(), 0)

    def test_delegation_load_and_checkpoint_are_current_context_scoped(self):
        for tool in ('Agent', 'spawn_agent'):
            with self.subTest(tool=tool):
                payload = self.payload(tool, session_id=tool, tool_input={'prompt': 'synthetic task'})
                result = self.run_hook(payload, 'guard-delegation-owner.sh')
                self.assertEqual(self.decision(result), 'deny')
                self.assertEqual(self.run_hook(payload, 'guard-delegation-owner.sh'), {})
        self.loaded()
        warm = self.payload('spawn_agent', session_id='warm', tool_input={})
        self.assertEqual(self.run_hook(warm, 'guard-delegation-owner.sh'), {})
        self.append({'type': 'compacted', 'payload': {'message': 'summary'}})
        self.assertEqual(self.decision(self.run_hook(warm, 'guard-delegation-owner.sh')), 'deny')
        self.loaded('fresh')
        self.assertEqual(self.run_hook(warm, 'guard-delegation-owner.sh'), {})

    def test_postcompact_high_watermark_prevents_old_delegation_load_resurrection(self):
        self.loaded()
        payload = self.payload('spawn_agent', tool_input={})
        self.assertEqual(self.run_hook(payload, 'guard-delegation-owner.sh'), {})
        self.compact()
        self.assertEqual(self.decision(self.run_hook(payload, 'guard-delegation-owner.sh')), 'deny')
        self.loaded('after-event')
        self.assertEqual(self.run_hook(payload, 'guard-delegation-owner.sh'), {})

    def test_precompact_alone_preserves_warm_context_and_attempt_cap(self):
        self.loaded()
        self.run_hook(self.payload())
        self.assertEqual(self.compact_event('PreCompact'), {})
        self.assertEqual(self.run_hook(self.payload()), {})
        self.assertEqual(self.run_hook(self.payload('spawn_agent'), 'guard-delegation-owner.sh'), {})
        self.assertEqual(self.attempts(), 1)

    def test_delayed_old_read_after_postcompact_is_not_fresh_proof(self):
        self.boundary()
        self.compact()
        self.loaded('delayed-old-pair')
        value = self.run_hook(self.payload('spawn_agent'), 'guard-delegation-owner.sh')
        self.assertEqual(self.decision(value), 'deny')
        self.assertEqual(self.attempts(), 1)

    def test_new_boundary_and_full_load_after_postcompact_need_no_checkpoint(self):
        self.compact()
        self.boundary()
        self.loaded('fresh')
        self.assertEqual(self.run_hook(self.payload('spawn_agent'), 'guard-delegation-owner.sh'), {})
        self.assertEqual(self.attempts(), 0)

    def test_boundary_flushed_before_postcompact_is_compared_with_precompact(self):
        self.boundary()
        self.compact_event('PreCompact')
        self.boundary()
        self.compact_event('PostCompact')
        self.loaded('fresh')
        self.assertEqual(self.run_hook(self.payload('spawn_agent'), 'guard-delegation-owner.sh'), {})
        self.assertEqual(self.attempts(), 0)

    def test_missing_precompact_does_not_accept_existing_boundary(self):
        self.boundary()
        self.compact_event('PostCompact')
        self.loaded('delayed')
        value = self.run_hook(self.payload('spawn_agent'), 'guard-delegation-owner.sh')
        self.assertEqual(self.decision(value), 'deny')

    def test_replaced_or_shrunken_transcript_never_restores_old_proof(self):
        self.loaded()
        self.compact()
        self.log.rename(self.root / 'old.jsonl')
        self.loaded('replacement-old')
        value = self.run_hook(self.payload('spawn_agent'), 'guard-delegation-owner.sh')
        self.assertIn('unavailable', value.get('systemMessage', ''))
        self.assertEqual(self.attempts(), 0)
        self.compact()
        self.log.write_text('')
        value = self.run_hook(self.payload('spawn_agent'), 'guard-delegation-owner.sh')
        self.assertIn('unavailable', value.get('systemMessage', ''))

    def test_boundary_arriving_between_snapshots_cannot_upgrade_old_proof(self):
        spec = importlib.util.spec_from_file_location('checkpoint_test', ROOT / 'hooks/skill-loading.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        record = {'generation': 'a' * 32, 'offset': 100, 'device': 1, 'inode': 1,
                  'before_context': 'start:0'}
        state = SimpleNamespace(read=lambda: record, close=lambda: None,
                                claim_attempt=lambda *args: True)
        snapshots = iter([
            {'context_complete': True, 'context_id': 'offset:100',
             'completed_skills': ['ccl-skills:multi-agent-delegation']},
            {'context_complete': True, 'context_id': 'native:200:after', 'completed_skills': []}])
        reader = SimpleNamespace(context_transcript=lambda *a, **kw: next(snapshots))
        info = SimpleNamespace(st_dev=1, st_ino=1, st_size=1000)
        with patch.object(module, 'State', return_value=state), \
                patch.object(module, 'normalizer', return_value=reader), \
                patch.object(module, 'regular_info', return_value=info):
            self.assertEqual(self.decision(module.handle(self.payload('spawn_agent'), {})), 'deny')

    def test_non_write_bash_and_unhandled_events_do_not_load_normalizer(self):
        spec = importlib.util.spec_from_file_location('checkpoint_lazy_test', ROOT / 'hooks/skill-loading.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        real_normalizer = module.normalizer
        calls = []

        def spy_normalizer():
            calls.append(1)
            return real_normalizer()

        root = self.ccl_checkout()
        target = root / 'skills' / 'sample-owner' / 'SKILL.md'
        target.parent.mkdir(parents=True, exist_ok=True)
        with patch.object(module, 'normalizer', side_effect=spy_normalizer):
            for cmd in ('ls -la', 'pytest -q', 'git status --short', 'git diff origin/main',
                        'rg "pattern" skills/', 'gh pr checks 12'):
                with self.subTest(non_write=cmd):
                    calls.clear()
                    res = module.handle(self.payload('Bash', cwd=str(root), tool_input={'command': cmd}), {})
                    self.assertEqual(res, {})
                    self.assertEqual(len(calls), 0, f'normalizer() must not load for {cmd!r}')
            calls.clear()
            self.assertEqual(module.handle(self.payload('Read'), {}), {})
            self.assertEqual(len(calls), 0, 'unhandled tools must not load normalizer()')

            for idx, cmd in enumerate((
                f"r'm' {target}",
                f"/bin/cp /etc/hosts {target}",
                f"echo hi > {target}",
                f"\\rm {target}",
                f"python3<<'EOF'\nopen('{target}', 'w').write('x')\nEOF",
            )):
                with self.subTest(write_cmd=cmd):
                    calls.clear()
                    payload = self.payload('Bash', session_id=f'lazy-w-{idx}', cwd=str(root),
                                           tool_input={'command': cmd})
                    res = module.handle(payload, {})
                    self.assertEqual(len(calls), 1, f'normalizer() must load once for {cmd!r}')
                    self.assertEqual(self.decision(res), 'deny')

        # Boundary tokens (backticks, braces, negation) and every _segment write
        # family in host-input.bash_write_targets must satisfy may_write_from_bash.
        for boundary_cmd in (
            f"echo `rm {target}`",
            f"{{ rm {target}; }}",
            f"! rm {target}",
        ):
            self.assertTrue(module.may_write_from_bash(boundary_cmd), boundary_cmd)

        host_input = real_normalizer()
        other = root / 'skills' / 'sample-owner' / 'moved.md'
        for write_cmd in (
            f"echo x > {target}",
            f"echo x >> {target}",
            f"git mv {target} {other}",
            f"git rm {target}",
            f"tee {target}",
            f"sed -i 's/a/b/' {target}",
            f"perl -pi -e 's/a/b/' {target}",
            f"cp /etc/hosts {target}",
            f"mv {target} {other}",
            f"install -m 644 /etc/hosts {target}",
            f"ln -s /etc/hosts {target}",
            f"rsync -a /etc/hosts {target}",
            f"touch {target}",
            f"truncate -s 0 {target}",
            f"rm {target}",
            f"unlink {target}",
            f"sudo rm {target}",
            f"env FOO=1 cp /etc/hosts {target}",
            f"bash -c 'rm {target}'",
            f"python3 -c \"open('{target}', 'w')\"",
            f"node -e \"fs.writeFileSync('{target}', 'x')\"",
            f"ruby -e \"File.write('{target}', 'x')\"",
        ):
            targets = host_input.bash_write_targets(write_cmd, str(root))
            self.assertTrue(targets, f'fixture must produce bash_write_targets: {write_cmd!r}')
            self.assertTrue(module.may_write_from_bash(write_cmd),
                            f'may_write_from_bash missed {write_cmd!r} -> {targets}')

    def test_a_command_that_writes_no_project_file_loads_only_what_it_needs(self):
        def imported(*command):
            result = subprocess.run(['python3', '-X', 'importtime', *command], text=True, capture_output=True,
                                    input=json.dumps(self.payload('Bash', tool_input={'command': 'ls -la'})),
                                    env=self.env, cwd=self.root, timeout=10)
            self.assertEqual((result.returncode, result.stdout), (0, ''))
            return {line.rpartition('|')[2].strip() for line in result.stderr.splitlines()}

        # What the interpreter loads on its own differs between machines, so it is measured, not assumed.
        added = imported(str(ROOT / 'hooks/skill-loading.py')) - imported('-c', 'import json, re')
        self.assertEqual(added, set())
        module = load_module('checkpoint_parser_test', ROOT / 'hooks/skill-loading.py')
        with patch.object(module, 'normalizer', side_effect=AssertionError('loaded')):
            for command in ('ls 2>/dev/null', 'python3 --version', 'make test 2>&1 | tail -3'):
                with self.subTest(command=command):
                    self.assertEqual(module.handle(self.payload('Bash', tool_input={'command': command}), {}), {})

    def test_an_unusable_shell_parser_is_reported_and_decides_nothing(self):
        plugin = self.root / 'broken'
        shutil.copytree(ROOT / 'hooks', plugin / 'hooks', ignore=shutil.ignore_patterns('test_*', '__pycache__'))
        parser = plugin / 'hooks/host_input_paths.py'
        text = parser.read_text()
        elsewhere = self.root / 'elsewhere.py'
        elsewhere.write_text(text)
        for name, body in {'missing': None, 'linked': elsewhere, 'syntax': 'def (', 'raises': 'raise RuntimeError("x")',
                           'incomplete': 'x = 1'}.items():
            with self.subTest(name=name):
                parser.unlink(missing_ok=True)
                if body is elsewhere:
                    parser.symlink_to(elsewhere)
                elif body is not None:
                    parser.write_text(body)
                payload = self.payload('Bash', tool_input={'command': 'rm source.py'})
                result = subprocess.run(['python3', str(plugin / 'hooks/skill-loading.py')], input=json.dumps(payload),
                                        text=True, capture_output=True, env=self.env, cwd=self.root, timeout=10)
                self.assertEqual((result.returncode, result.stderr), (0, ''))
                self.assertEqual(list(json.loads(result.stdout)), ['systemMessage'])
                self.assertIn('unavailable', json.loads(result.stdout)['systemMessage'])


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BOUND_HEREDOC = ("python3 - <<'EOF'\np='src/x.tsx'\ns=open(p).read()\n"
                 "s=s.replace('a', 'b')\nopen(p,'w').write(s)\nEOF")


class GeneralShellLaneTests(HookFixture):
    """A Bash write to a project source file reaches the checkpoint when no ccl-skills skill is loaded."""

    def setUp(self):
        super().setUp()
        self.project = self.root / 'proj'
        (self.project / '.git').mkdir(parents=True)
        (self.project / '.git/HEAD').write_text('ref: refs/heads/main\n')
        (self.project / 'src').mkdir()
        (self.project / 'src' / 'x.tsx').write_text('a\n')
        self.scratch = self.root / 'scratch'
        self.scratch.mkdir()
        self.parser = load_module('ccl_host_input_general', ROOT / 'hooks/host-input.py')

    def bash(self, command, cwd=None, session='synthetic', **tool_input):
        cwd = self.project if cwd is None else cwd
        command = command.replace('SCRATCH', str(self.scratch))
        return self.payload('Bash', tool_input={'command': command, **tool_input}, cwd=str(cwd),
                            session_id=session)

    def targets(self, command, cwd=None):
        # SCRATCH stands for this test's own scratch directory, outside the project.
        command = command.replace('SCRATCH', str(self.scratch))
        return self.parser.bash_write_targets(command, str(self.project if cwd is None else cwd))

    def source(self):
        return str(self.project / 'src' / 'x.tsx')

    def repository(self, name='repo'):
        """A real repository with one commit; the class fixture's `.git` is a stub git rejects."""
        repo = self.root / name
        env = dict(self.env, GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_SYSTEM='/dev/null')
        def git(*args):
            subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', *args],
                           check=True, capture_output=True, env=env)
        (repo / 'src').mkdir(parents=True)
        (repo / 'src/x.py').write_text('a\n')
        git('init', '-q', '-b', 'main')
        git('add', '-A')
        git('commit', '-qm', 'init')
        return repo, git

    def isolation(self, value):
        reason = str(value.get('hookSpecificOutput', {}).get('permissionDecisionReason'))
        return self.decision(value) == 'deny' and 'Edit-isolation guard' in reason

    def test_shell_write_in_a_main_checkout_meets_the_isolation_guard_every_time(self):
        repo, _ = self.repository()
        for command in ("sed -i 's/a/b/' src/x.py", "cat > src/new.py <<'EOF'\nx\nEOF",
                        "python3 - <<'EOF'\np = 'src/x.py'\nopen(p, 'w').write('b')\nEOF",
                        "sed -i 's/a/b/' src/x.py",
                        "mkdir -p src/new && printf 'x' > src/new/module.py"):
            with self.subTest(command=command):
                value = self.run_hook(self.bash(command, cwd=repo))
                self.assertEqual(self.decision(value), 'deny')
                self.assertTrue(self.isolation(value), value)

    def test_no_shell_write_target_is_left_out_of_the_isolation_check(self):
        repo, git = self.repository()
        inside = repo / '.work/worktrees/fix'
        git('worktree', 'add', '-q', '-b', 'fix', str(inside))
        allowed = ' '.join('.work/worktrees/fix/src/%d.py' % n for n in range(6))
        shared = inside / 'skills/skill-extraction-workflow'
        shared.mkdir(parents=True)
        (shared / 'SKILL.md').write_text('x')
        skill = '.work/worktrees/fix/skills/skill-extraction-workflow/SKILL.md'
        for command in ('sed -i s/a/b/ ' + allowed + ' src/x.py', 'sed -i s/a/b/ ' + skill + ' src/x.py'):
            with self.subTest(command=command):
                self.assertTrue(self.isolation(self.run_hook(self.bash(command, cwd=repo))))
        self.assertFalse(self.isolation(self.run_hook(self.bash('sed -i s/a/b/ ' + allowed, cwd=repo))))

    def test_shell_write_isolation_allows_worktrees_and_reads(self):
        repo, git = self.repository()
        linked = self.root / 'linked'
        for command in ('cat src/x.py', "sed -n 1p src/x.py", 'echo hi > notes.txt'):
            with self.subTest(command=command):
                self.assertFalse(self.isolation(self.run_hook(self.bash(command, cwd=repo, session='read'))))
        git('worktree', 'add', '-q', '-b', 'fix', str(linked))
        self.assertFalse(self.isolation(self.run_hook(
            self.bash("sed -i 's/a/b/' src/x.py", cwd=linked, session='linked'))))
        # A host that passes the shell call's own directory (OpenCode `workdir`).
        inside = repo / '.work/worktrees/two'
        git('worktree', 'add', '-q', '-b', 'two', str(inside))
        self.assertFalse(self.isolation(self.run_hook(
            self.bash("sed -i 's/a/b/' src/x.py", cwd=repo, session='workdir', workdir=str(inside)))))

    def test_shell_write_from_a_worktree_into_the_main_checkout_is_refused(self):
        repo, git = self.repository()
        linked = repo / '.work/worktrees/fix'
        git('worktree', 'add', '-q', '-b', 'fix', str(linked))
        for command in ("sed -i 's/a/b/' %s/src/x.py" % repo, "cd %s && sed -i 's/a/b/' src/x.py" % repo):
            with self.subTest(command=command):
                self.assertTrue(self.isolation(self.run_hook(self.bash(command, cwd=linked))))
        # A scratch repository elsewhere in the temporary directory stays writable.
        scratch = self.root / 'scratch-repository'
        subprocess.run(['git', 'clone', '-q', str(repo), str(scratch)], check=True)
        self.assertFalse(self.isolation(self.run_hook(
            self.bash("sed -i 's/a/b/' %s/src/x.py" % scratch, cwd=linked, session='scratch'))))

    def test_a_question_from_the_owner_policy_does_not_replace_the_isolation_refusal(self):
        repo, _ = self.repository()
        module = load_module('isolation_before_ask', ROOT / 'hooks/skill-loading.py')
        for decision in ('ask', 'allow'):
            base = {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': decision}}
            with self.subTest(decision=decision):
                self.assertTrue(self.isolation(module.handle(self.bash('sed -i s/a/b/ src/x.py', cwd=repo), base)))
                self.assertEqual(module.handle(self.bash('cat src/x.py', cwd=repo), base), base)
        denied = {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny'}}
        self.assertEqual(module.handle(self.bash('sed -i s/a/b/ src/x.py', cwd=repo), denied), denied)

    def test_a_command_that_creates_a_worktree_gets_no_exception(self):
        repo, git = self.repository()
        write = "mkdir -p src/new && printf 'x' > src/new/mod.py"
        create = 'git worktree add -b fix .work/worktrees/fix'
        inside = 'sed -i s/a/b/ .work/worktrees/fix/src/x.py'
        for command in ('# git worktree add $WT\n' + write, create + ' && ' + write, create + ' && ' + inside):
            with self.subTest(command=command):
                value = self.run_hook(self.bash(command, cwd=repo))
                self.assertTrue(self.isolation(value), value)
                self.assertIn('Create the worktree in a command of its own',
                              value['hookSpecificOutput']['permissionDecisionReason'])
        self.assertNotIn('of its own', str(self.run_hook(self.bash(write, cwd=repo))))
        git('worktree', 'add', '-q', '-b', 'fix', str(repo / '.work/worktrees/fix'))
        self.assertFalse(self.isolation(self.run_hook(self.bash(inside, cwd=repo, session='after'))))
        # Where git ignores the place, the write cannot reach the main checkout's branch.
        ignoring, git = self.repository('ignoring')
        (ignoring / '.gitignore').write_text('.work/\n')
        self.assertFalse(self.isolation(self.run_hook(self.bash(create + ' && ' + inside, cwd=ignoring, session='ignored'))))

    def test_scratch_repositories_stay_writable_from_a_session_outside_any_repository(self):
        repo, git = self.repository()
        plain = self.root / 'no-repository'
        plain.mkdir()
        # A `.git` file that is not a linked worktree's says nothing about a main checkout.
        separate = self.root / 'separate'
        subprocess.run(['git', 'init', '-q', '--separate-git-dir', str(self.root / 'meta'), str(separate)], check=True)
        module = load_module('isolation_scratch', ROOT / 'hooks/skill-loading.py')
        inside = plain / 'fixture/src/x.py'
        with patch.object(module, 'temporary_directories', return_value={str(self.root)}):
            self.assertEqual(module.isolated_paths([str(inside)], str(plain)), [])
            self.assertEqual(module.isolated_paths([str(repo / 'src/x.py')], str(separate)), [])
            self.assertEqual(module.isolated_paths([str(repo / 'src/x.py')], str(repo)), [str(repo / 'src/x.py')])
            # A scratch copy of the shared skills is scratch too, seen from another repository.
            skill = repo / 'skills/skill-extraction-workflow/SKILL.md'
            skill.parent.mkdir(parents=True)
            skill.write_text('a')
            command = 'sed -i s/a/b/ %s' % skill
            self.assertEqual(module.isolation_verdict(command, [str(skill)], str(separate)), {})
            self.assertTrue(self.isolation(module.isolation_verdict(command, [str(skill)], str(repo))))

    def test_a_temporary_repository_is_checked_when_the_command_starts_in_it(self):
        repo, _ = self.repository()
        module = load_module('isolation_workdir', ROOT / 'hooks/skill-loading.py')
        asked = {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'ask'}}
        for base in ({}, asked):
            def refused(session, **directory):
                return self.isolation(module.handle(
                    self.bash('sed -i s/a/b/ %s/src/x.py' % repo, cwd=session, **directory), base))
            with self.subTest(base=base), patch.object(module, 'temporary_directories', return_value={str(self.root)}):
                self.assertTrue(refused(repo))
                self.assertTrue(refused('/', workdir=str(repo)))
                self.assertFalse(refused(repo, workdir='/'))

    def test_a_guard_that_cannot_decide_is_reported_and_never_an_allow(self):
        repo, _ = self.repository()
        module = load_module('isolation_degraded', ROOT / 'hooks/skill-loading.py')
        command = 'sed -i s/a/b/ src/x.py'
        def answer(stdout, code=0):
            return SimpleNamespace(stdout=stdout, stderr='', returncode=code)
        cases = {'timeout': subprocess.TimeoutExpired('bash', 6), 'missing': OSError('no bash'),
                 'crash': [answer('', 1)], 'malformed': [answer('{')], 'not an object': [answer('[]')],
                 'degraded': [answer('{"systemMessage": "guard degraded: jq not found"}')]}
        for name, effect in cases.items():
            with self.subTest(name=name), patch.object(subprocess, 'run', side_effect=effect):
                base = {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'ask'}}
                value = module.handle(self.bash(command, cwd=repo), base)
                self.assertEqual(self.decision(value), 'ask')
                self.assertIn('degraded', value.get('systemMessage', ''))

    def test_shared_skill_text_meets_the_guard_while_another_policy_asks(self):
        repo, _ = self.repository()
        skill = repo / 'skills/skill-extraction-workflow'
        skill.mkdir(parents=True)
        (skill / 'SKILL.md').write_text('a')
        module = load_module('isolation_shared_ask', ROOT / 'hooks/skill-loading.py')
        base = {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'ask'}}
        command = 'sed -i s/a/b/ skills/skill-extraction-workflow/SKILL.md'
        self.assertTrue(self.isolation(module.handle(self.bash(command, cwd=repo), base)))

    def test_parser_resolves_paths_bound_in_interpreter_code(self):
        tmp = str(self.scratch)
        cases = {
            BOUND_HEREDOC: [self.source()],
            "python3 - <<'EOF'\np = 'src/x.tsx'\nopen(p, mode='w').write('x')\nEOF": [self.source()],
            "python3 - <<'EOF'\nfrom pathlib import Path\np = Path('src/x.tsx')\np.write_text('x')\nEOF":
                [self.source()],
            "python3 - <<'EOF'\nfrom pathlib import Path\np = 'src/x.tsx'\nPath(p).open('w').write('x')\nEOF":
                [self.source()],
            "node -e \"const p = 'src/x.tsx'; require('fs').writeFileSync(p, 'x')\"": [self.source()],
            # In straight-line code the nearest binding decides; an earlier one is not the target.
            "python3 - <<'EOF'\np = 'src/x.tsx'\np = 'SCRATCH/y.tsx'\nopen(p, 'w')\nEOF": [tmp + '/y.tsx'],
            "python3 - <<'EOF'\np = 'SCRATCH/y.tsx'\np = 'src/x.tsx'\nopen(p, 'w')\nEOF": [self.source()],
            # A binding deeper than the call (a branch, a body) before it leaves the name unknown,
            # unless a later straight-line binding settles it; bindings after the call do not count.
            "python3 - <<'EOF'\np = 'src/x.tsx'\nif True:\n    p = 'SCRATCH/y.tsx'\nopen(p, 'w')\nEOF": [],
            "python3 - <<'EOF'\nif ready:\n    p = 'SCRATCH/y.tsx'\np = 'src/x.tsx'\nopen(p, 'w')\nEOF": [self.source()],
            "python3 - <<'EOF'\np = 'src/x.tsx'\nopen(p, 'w')\nif later:\n    p = 'SCRATCH/y.tsx'\nEOF": [self.source()],
            "python3 - <<'EOF'\nfrom pathlib import Path\nprint(Path('src/x.tsx').write_text)\nEOF": [],
            "python3 - <<'EOF'\nfrom pathlib import Path\nPath('src/x.tsx').write_text \\\n    ('x')\nEOF": [self.source()],
            "python3 - <<'EOF'\np = 'src/x.tsx'\np = make()\nopen(p, 'w')\nEOF": [],
            "python3 - <<'EOF'\np = 'src/x.tsx'\np += '.bak'\nopen(p, 'w')\nEOF": [],
            "python3 - <<'EOF'\np = 'src/x.tsx'\nfor p in names:\n    open(p, 'w')\nEOF": [],
            "python3 - <<'EOF'\nopen(p, 'w')\nEOF": [],
            "python3 - <<'EOF'\n# p = 'src/x.tsx'\nopen(p, 'w')\nEOF": [],
            "python3 - <<'EOF'\nprint(\"p = 'src/x.tsx'\")\nopen(p, 'w')\nEOF": [],
            "python3 - <<'EOF'\np = 'src/x.tsx'\nprint(open(p).read())\nEOF": [],
            # A str has no write_text: only a Path binding makes the method a write.
            "python3 - <<'EOF'\np = 'src/x.tsx'\np.write_text('x')\nEOF": [],
            # The name must be the whole argument, and a method must be called.
            "node -e \"const p = 'src/x.tsx'; require('fs').writeFileSync(p + '.bak', 'x')\"": [],
            "python3 - <<'EOF'\nfrom pathlib import Path\np = Path('src/x.tsx')\nprint(p.write_text)\nEOF": [],
            "python3 - <<'EOF'\nfrom pathlib import Path\np = 'src/x.tsx'\nprint(Path(p).write_text)\nEOF": [],
            # A binding inside a body that may never run does not reach a shallower call.
            "python3 - <<'EOF'\np = 'SCRATCH/y.tsx'\ndef later():\n    p = 'src/x.tsx'\nopen(p, 'w')\nEOF": [],
            "python3 - <<'EOF'\nif ready:\n    p = 'src/x.tsx'\nopen(p, 'w')\nEOF": [],
            "python3 - <<'EOF'\np = 'src/x.tsx'\nfor n in names:\n    open(p, 'w')\nEOF": [self.source()],
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(self.targets(command), expected)

    def test_parser_tracks_the_directory_only_when_it_is_known(self):
        tmp = str(self.scratch)
        cases = {
            "D=$(mktemp -d); cd $D; cat > a.ts <<'EOF'\nx\nEOF": [],
            'cd "$(mktemp -d)" && touch a.ts': [],
            'cd - && touch a.ts': [],
            'cd $T && touch a.ts; cd SCRATCH && touch b.ts': [tmp + '/b.ts'],
            'cd -- SCRATCH && touch x.ts': [tmp + '/x.ts'],
            'cd -- src && touch y.ts': [str(self.project / 'src' / 'y.ts')],
            'cd && touch z.ts': [os.path.realpath(os.path.expanduser('~/z.ts'))],
            'command -v rm src/x.tsx': [],
            'command -V touch src/x.tsx': [],
            'command touch src/x.tsx': [self.source()],
            # A variable an earlier command set to a literal word is followed.
            'D=src; cd "$D" && touch y.ts': [str(self.project / 'src' / 'y.ts')],
            'D=SCRATCH; cd ${D} && touch y.ts': [tmp + '/y.ts'],
            'D=$(mktemp -d); cd "$D" && touch y.ts': [],
            'D=src cd "$D" && touch y.ts': [],
            # A pipeline member or a ( ) group sets variables in a subshell.
            'D=SCRATCH; D=src | cat; cd "$D" && touch y.ts': [tmp + '/y.ts'],
            'D=SCRATCH; (D=src); cd "$D" && touch y.ts': [tmp + '/y.ts'],
            'cd -P src && touch y.ts': [str(self.project / 'src' / 'y.ts')],
            'cd -L -- SCRATCH && touch y.ts': [tmp + '/y.ts'],
            # An option bash may reject (-@ on Linux) leaves the directory unknown.
            'cd -@ src && touch y.ts': [],
            # Tracked variables are bounded; past the bound a variable is unknown.
            ''.join('V%d=src; ' % index for index in range(200)) + 'cd "$V199" && touch y.ts': [],
            ''.join('V%d=src; ' % index for index in range(200)) + 'cd "$V0" && touch y.ts':
                [str(self.project / 'src' / 'y.ts')],
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(self.targets(command), expected)

    def test_project_source_write_reaches_the_checkpoint_once(self):
        commands = [
            "sed -i 's/a/b/' src/x.tsx",
            'printf x > src/x.tsx',
            'printf x | tee src/x.tsx',
            BOUND_HEREDOC,
            "cd -- src && sed -i 's/a/b/' x.tsx",
            'echo x > ' + self.source(),
        ]
        for index, command in enumerate(commands):
            with self.subTest(command=command):
                result = self.run_hook(self.bash(command, session='general-%d' % index))
                self.assertEqual(self.decision(result), 'deny')
                reason = result['hookSpecificOutput']['permissionDecisionReason']
                self.assertIn('shell command writes a file', reason)
                self.assertIn('ccl-skills:typescript-dev', reason)
                self.assertNotIn('charter', reason.lower())
                # One replan per context: the same write is not denied again.
                self.assertEqual(self.run_hook(self.bash(command, session='general-%d' % index)), {})

    def test_reads_scratch_and_non_source_writes_keep_the_attempt(self):
        commands = [
            'cat src/x.tsx',
            'grep -n a src/x.tsx > /dev/null',
            'sed -n 1,5p src/x.tsx',
            'git diff -- src',
            'ls src 2>/dev/null',
            'npx tsc --noEmit -p . 2>&1 | tail -5',
            'printf x > SCRATCH/ccl-scratch/a.ts',
            'printf x > ' + str(self.scratch / 'a.ts'),
            "D=$(mktemp -d); cd $D; cat > a.ts <<'EOF'\nx\nEOF",
            'T=$(mktemp -d) && cp -r src package.json "$T"/ && cd "$T" && sed -i s/a/b/ src/x.tsx',
            'printf x > out.log',
            'echo {} > package.json',
            'printf x > README.md',
            "python3 -c \"s = open('src/x.tsx').read(); open('SCRATCH/y.ts', 'w').write(s)\"",
            "python3 - <<'EOF'\np = 'src/x.tsx'\np = 'SCRATCH/y.tsx'\nopen(p, 'w')\nEOF",
            'command -v rm src/x.tsx',
            'cd -- SCRATCH && touch x.ts',
            'echo "printf x > src/x.tsx"',
        ]
        for index, command in enumerate(commands):
            with self.subTest(command=command):
                self.assertEqual(self.run_hook(self.bash(command, session='quiet-%d' % index)), {})
        self.assertEqual(self.attempts(), 0)
        self.assertEqual(self.decision(self.run_hook(self.bash('printf x > src/x.tsx', session='quiet-0'))), 'deny')

    def test_command_directory_from_the_host_decides_relative_targets(self):
        # OpenCode passes the shell call's workdir in the tool input.
        self.assertEqual(self.run_hook(self.bash('touch a.ts', workdir=str(self.scratch))), {})
        self.assertEqual(self.run_hook(self.bash('touch a.ts', workdir='src', session='w2'))
                         .get('hookSpecificOutput', {}).get('permissionDecision'), 'deny')
        # Antigravity passes a scratch command directory as cwd: without .git it is not a project.
        self.assertEqual(self.run_hook(self.bash('cp ' + self.source() + ' ./x.tsx', cwd=self.scratch,
                                                 session='agy')), {})
        self.assertEqual(self.attempts(), 1)

    def test_an_empty_git_directory_is_not_a_project(self):
        # Observed: a sandbox left an empty /tmp/.git, and every scratch edit read as a repository edit.
        (self.scratch / '.git').mkdir(parents=True)
        self.assertEqual(self.run_hook(self.bash('cp ' + self.source() + ' ./x.tsx', cwd=self.scratch)), {})
        self.assertEqual(self.attempts(), 0)

    def test_filesystem_root_without_git_is_not_a_project(self):
        self.assertEqual(self.run_hook(self.bash('touch /ccl-nonexistent-x.ts', cwd='/')), {})
        self.assertEqual(self.attempts(), 0)

    def test_a_loaded_ccl_skill_keeps_the_shell_write_unchecked(self):
        for name, ident in (('ccl-skills:web-react-dev', 'q'), ('web-react-dev', 'b')):
            with self.subTest(name=name):
                self.log.write_text('')
                self.skill_loaded(name, ident)
                self.assertIsNone(self.decision(self.run_hook(
                    self.bash('printf x > src/x.tsx', session='loaded-' + ident))))
        self.assertEqual(self.attempts(), 0)

    def test_a_loaded_non_ccl_skill_does_not_count(self):
        self.skill_loaded('other-pack:web-helper', 'o')
        self.assertEqual(self.decision(self.run_hook(self.bash('printf x > src/x.tsx'))), 'deny')

    def test_incomplete_transcript_evidence_keeps_the_shell_write_unchecked(self):
        self.log.write_text('not json\n')
        self.assertEqual(self.run_hook(self.bash('printf x > src/x.tsx')), {})
        self.assertEqual(self.attempts(), 0)

    def test_shared_surface_keeps_its_owner_rule_when_another_ccl_skill_is_loaded(self):
        root = self.ccl_checkout()
        (root / 'hooks' / 'gate.sh').write_text('a\n')
        self.skill_loaded('ccl-skills:web-react-dev', 'w')
        result = self.run_hook(self.bash('echo x > hooks/gate.sh', cwd=root))
        self.assertEqual(self.decision(result), 'deny')
        self.assertIn('charter', result['hookSpecificOutput']['permissionDecisionReason'].lower())

    def test_codex_and_antigravity_shell_payload_shapes_reach_the_lane(self):
        # Both hosts deliver the shell call as tool_name Bash with tool_input.command.
        payload = {'hook_event_name': 'PreToolUse', 'tool_name': 'Bash',
                   'tool_input': {'command': BOUND_HEREDOC}, 'session_id': 'codex',
                   'transcript_path': str(self.log), 'cwd': str(self.project)}
        self.assertEqual(self.decision(self.run_hook(payload)), 'deny')


GO_HAZARDS = 'go func() { defer wg.Done() }()\ntx, err := db.BeginTx(ctx, nil)\n'


class HazardCardTests(HookFixture):
    """Owner hints and hazard cards: claimed when emitted, at most once per actor, epoch and tag."""

    def edit(self, target='svc.go', text=GO_HAZARDS, **extra):
        return self.payload(tool_input={'file_path': str(self.root / target), 'new_string': text}, **extra)

    def hazard_dirs(self):
        return len(list(self.root.glob('ccl-skill-loading-*/*/hazard-*')))

    def context(self, result):
        return result.get('hookSpecificOutput', {}).get('additionalContext', '')

    def test_all_cards_fit_with_new_language_hints(self):
        self.run_hook(self.edit(text='plain'))
        patch = '*** Begin Patch\n' + ''.join(
            f'*** Add File: api.{suffix}\n+asyncio.gather(balance, retry, op.add_column, requests.post(url))\n'
            for suffix in ('py', 'ts', 'jsx', 'dart', 'sh')) + '*** End Patch'
        note = self.context(self.run_hook(self.payload('apply_patch', tool_input={'command': patch})))
        self.assertEqual(note.count('[ccl-hazard-card:'), 5)
        self.assertIn('python-service-dev', note)
        self.assertLessEqual(len(note.encode()), 1200)

    def test_new_language_once(self):
        self.run_hook(self.edit())
        next_edit = self.edit('other.py', 'x = 1')
        self.assertIn('python-service-dev', self.context(self.run_hook(next_edit)))
        self.assertEqual(self.run_hook(next_edit), {})

    def test_first_edit_deny_names_missing_owner_and_carries_matched_cards(self):
        result = self.run_hook(self.edit())
        self.assertEqual(self.decision(result), 'deny')
        reason = result['hookSpecificOutput']['permissionDecisionReason']
        self.assertIn('Candidate stack owner(s) from the target file extension: ccl-skills:go-microservice-dev.', reason)
        self.assertIn('[ccl-hazard-card:concurrency]', reason)
        self.assertIn('[ccl-hazard-card:tx_money_auth]', reason)
        self.assertNotIn('[ccl-hazard-card:retry_idempotency]', reason)
        # The cards were claimed with the deny, so the identical retry stays quiet.
        self.assertEqual(self.run_hook(self.edit()), {})
        self.assertEqual(self.hazard_dirs(), 2)

    def test_loaded_owner_is_not_named_again(self):
        self.skill_loaded('ccl-skills:go-microservice-dev', 'go')
        result = self.run_hook(self.edit())
        self.assertIsNone(self.decision(result))
        self.assertNotIn('Candidate stack owner', self.context(result))
        self.assertIn('[ccl-hazard-card:concurrency]', self.context(result))

    def test_post_checkpoint_edit_gets_only_unseen_cards_once(self):
        self.assertEqual(self.decision(self.run_hook(self.edit(text='plain := 1'))), 'deny')
        self.assertEqual(self.run_hook(self.edit(text='plain := 2')), {})
        first = self.context(self.run_hook(self.edit()))
        self.assertEqual([line.split(']')[0] for line in first.splitlines()],
                         ['[ccl-hazard-card:concurrency', '[ccl-hazard-card:tx_money_auth'])
        retry = self.context(self.run_hook(self.edit(text=GO_HAZARDS + 'backoff := retryPolicy()')))
        self.assertEqual([line.split(']')[0] for line in retry.splitlines()], ['[ccl-hazard-card:retry_idempotency'])
        self.assertEqual(self.run_hook(self.edit()), {})

    def test_cards_rearm_after_a_new_context_epoch(self):
        self.run_hook(self.edit())
        self.boundary()
        self.assertEqual(self.compact(), {})
        reason = self.run_hook(self.edit())['hookSpecificOutput']['permissionDecisionReason']
        self.assertIn('[ccl-hazard-card:concurrency]', reason)

    def test_upstream_advisory_is_kept_before_the_cards(self):
        engine = self.root / 'plugin/scripts/owner-dispatch/owner-dispatch.sh'
        engine.parent.mkdir(parents=True)
        self.env['CLAUDE_PLUGIN_ROOT'] = str(self.root / 'plugin')
        advisory = {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'additionalContext': 'existing advisory'}}
        engine.write_text("#!/bin/sh\nprintf '%s\\n' '" + json.dumps(advisory) + "'\n")
        self.run_hook(self.edit(text='plain'))
        merged = self.context(self.run_hook(self.edit()))
        self.assertTrue(merged.startswith('existing advisory\n\n[ccl-hazard-card:concurrency]'), merged)

    def test_kill_switch_and_broken_helper_leave_the_checkpoint_unchanged(self):
        self.env['CCL_DISABLE_HAZARD_CARDS'] = ' On '
        baseline = self.run_hook(self.edit())['hookSpecificOutput']['permissionDecisionReason']
        self.assertNotIn('Candidate stack owner', baseline)
        self.assertNotIn('[ccl-hazard-card:', baseline)
        self.assertEqual(self.run_hook(self.edit()), {})
        self.assertEqual(self.hazard_dirs(), 0)
        del self.env['CCL_DISABLE_HAZARD_CARDS']

        module = load_module('hazard_isolation_test', ROOT / 'hooks/skill-loading.py')

        def boom(*_args):
            raise RuntimeError('helper failure')
        broken = SimpleNamespace(detect_hazards=boom, candidate_owners=boom, pack_cards=boom)
        with patch.dict(os.environ, self.env), patch.object(module, 'hazard_helper', return_value=broken):
            denied = module.handle(self.edit(session_id='broken'), {})
            self.assertEqual(denied['hookSpecificOutput']['permissionDecisionReason'], baseline)
            self.assertEqual(module.handle(self.edit(session_id='broken'), {}), {})
        with patch.object(importlib.util, 'spec_from_file_location', side_effect=ImportError('gone')):
            self.assertIsNone(module.hazard_helper())

    def test_a_failed_claim_withholds_only_that_card(self):
        module = load_module('hazard_claim_failure_test', ROOT / 'hooks/skill-loading.py')
        real_mkdir = os.mkdir

        def mkdir(name, *args, **kwargs):
            if name.startswith('hazard-') and not hasattr(mkdir, 'failed'):
                mkdir.failed = True
                raise OSError(28, 'No space left on device')
            return real_mkdir(name, *args, **kwargs)
        with patch.dict(os.environ, self.env), patch.object(module.os, 'mkdir', side_effect=mkdir):
            reason = module.handle(self.edit(), {})['hookSpecificOutput']['permissionDecisionReason']
        self.assertNotIn('[ccl-hazard-card:concurrency]', reason)
        self.assertIn('[ccl-hazard-card:tx_money_auth]', reason)

    def test_parallel_post_checkpoint_edits_emit_each_card_once(self):
        self.run_hook(self.edit(text='plain'))
        self.assert_parallel_single_emission()

    def test_fresh_checkpoint_race_emits_each_card_once_across_deny_and_allow(self):
        # Either the deny or a racing allow may win a tag; exactly one result carries it.
        # The test pins single emission and a single deny; it does not force a specific interleaving.
        self.assert_parallel_single_emission()
        self.assertEqual(self.attempts(), 1)

    def assert_parallel_single_emission(self):
        procs = [subprocess.Popen(['bash', str(ROOT / 'hooks/owner-dispatch-guard.sh')], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=self.env,
                                  cwd=self.root) for _ in range(6)]
        for proc in procs:
            proc.stdin.write(json.dumps(self.edit()))
            proc.stdin.close()
        outputs = [proc.stdout.read() for proc in procs]
        for proc in procs:
            self.assertEqual(proc.wait(timeout=20), 0)
            proc.stdout.close()
            proc.stderr.close()
        results = [json.loads(out) if out else {} for out in outputs]
        self.assertLessEqual([self.decision(r) for r in results].count('deny'), 1)
        joined = ''.join(outputs)
        self.assertEqual(joined.count('[ccl-hazard-card:concurrency]'), 1)
        self.assertEqual(joined.count('[ccl-hazard-card:tx_money_auth]'), 1)

    def test_proto_and_module_extensions_reach_the_checkpoint(self):
        for idx, target in enumerate(('api/v1/user.proto', 'a.mts', 'a.cts', 'a.cjs')):
            with self.subTest(target=target):
                result = self.run_hook(self.edit(target=target, text='plain', session_id=f'ext-{idx}'))
                self.assertEqual(self.decision(result), 'deny')
                reason = result['hookSpecificOutput']['permissionDecisionReason']
                self.assertEqual('[ccl-hazard-card:contract_schema]' in reason, target.endswith('.proto'))

    def test_codex_apply_patch_reaches_the_cards_through_normalization(self):
        patch = '*** Begin Patch\n*** Add File: svc.go\n+go func() { work() }()\n*** End Patch'
        result = self.run_hook(self.payload('apply_patch', tool_input={'command': patch}))
        self.assertEqual(self.decision(result), 'deny')
        reason = result['hookSpecificOutput']['permissionDecisionReason']
        self.assertIn('ccl-skills:go-microservice-dev', reason)
        self.assertIn('[ccl-hazard-card:concurrency]', reason)
        later = '*** Begin Patch\n*** Update File: svc.go\n+backoff := next()\n*** End Patch'
        allowed = self.run_hook(self.payload('apply_patch', tool_input={'command': later}))
        self.assertIsNone(self.decision(allowed))
        self.assertTrue(self.context(allowed).startswith('[ccl-hazard-card:retry_idempotency]'))

    def test_shell_writes_get_no_cards(self):
        root = self.ccl_checkout()
        target = root / 'skills' / 'sample-owner' / 'run.py'
        result = self.run_hook(self.payload('Bash', cwd=str(root),
                                            tool_input={'command': f"echo 'go func() {{}}()' > {target}"}))
        self.assertEqual(self.decision(result), 'deny')
        self.assertNotIn('[ccl-hazard-card:', result['hookSpecificOutput']['permissionDecisionReason'])


class LoadedLanguageOwnerTests(HookFixture):
    """A first edit is not denied once every edited file's language skill is in context."""

    def edit(self, *targets, session='synthetic', text='x = 1'):
        if len(targets) == 1:
            return self.payload(tool_input={'file_path': str(self.root / targets[0]), 'new_string': text},
                                session_id=session)
        patch = '*** Begin Patch\n' + ''.join(f'*** Add File: {t}\n+{text}\n' for t in targets) + '*** End Patch'
        return self.payload('apply_patch', tool_input={'command': patch}, session_id=session)

    def context(self, result):
        return result.get('hookSpecificOutput', {}).get('additionalContext', '')

    def with_loaded(self, *names):
        self.log.write_text('')
        for index, name in enumerate(names):
            self.skill_loaded(name, f'load-{index}')

    def package(self, name):
        (self.root / 'package.json').write_text(json.dumps({'dependencies': {name: '1'}}))

    def test_loaded_language_skill_lets_the_first_edit_through(self):
        for index, (target, owner) in enumerate((
                ('a.py', 'python-service-dev'), ('a.go', 'go-microservice-dev'), ('a.sh', 'terminal-cli-dev'),
                ('a.dart', 'app-cross-platform-dev'), ('a.ts', 'typescript-dev'), ('a.ts', 'nodejs-service-dev'),
                ('a.mjs', 'nodejs-service-dev'), ('a.tsx', 'web-react-dev'), ('a.jsx', 'miniapp-product-dev'))):
            for prefix in ('ccl-skills:', ''):
                with self.subTest(target=target, owner=prefix + owner):
                    self.with_loaded(prefix + owner)
                    result = self.run_hook(self.edit(target, session=f's{index}{bool(prefix)}'))
                    self.assertIsNone(self.decision(result), result)
        self.assertEqual(self.attempts(), 0)

    def test_a_skill_for_another_language_or_no_skill_still_denies(self):
        for index, (target, names) in enumerate((
                ('a.py', ()), ('a.py', ('ccl-skills:go-microservice-dev',)),
                ('a.ts', ('ccl-skills:python-service-dev',)), ('a.go', ('ccl-skills:nodejs-service-dev',)),
                ('a.py', ('ccl-skills:product-rd-workflow', 'ccl-skills:testing-strategy')),
                ('a.py', ('other-pack:python-service-dev',)),
                ('a.rs', ('ccl-skills:python-service-dev',)))):
            with self.subTest(target=target, names=names):
                self.with_loaded(*names)
                self.assertEqual(self.decision(self.run_hook(self.edit(target, session=f'd{index}'))), 'deny')

    def test_every_edited_file_needs_its_own_owner(self):
        self.with_loaded('ccl-skills:python-service-dev')
        self.assertEqual(self.decision(self.run_hook(self.edit('a.py', 'b.go', session='one'))), 'deny')
        self.with_loaded('ccl-skills:python-service-dev', 'ccl-skills:go-microservice-dev')
        self.assertIsNone(self.decision(self.run_hook(self.edit('a.py', 'b.go', 'notes.md', session='two'))))

    def test_a_covered_edit_does_not_spend_the_checkpoint(self):
        self.with_loaded('ccl-skills:python-service-dev')
        self.assertIsNone(self.decision(self.run_hook(self.edit('a.py'))))
        self.assertEqual(self.decision(self.run_hook(self.edit('a.go'))), 'deny')
        self.assertEqual(self.run_hook(self.edit('a.go')), {})

    def test_the_package_manifest_narrows_script_owners(self):
        self.package('react')
        self.with_loaded('ccl-skills:nodejs-service-dev')
        self.assertEqual(self.decision(self.run_hook(self.edit('a.ts', session='react-node'))), 'deny')
        for owner in ('web-react-dev', 'typescript-dev', 'miniapp-product-dev'):
            with self.subTest(owner=owner):
                self.with_loaded('ccl-skills:' + owner)
                self.assertIsNone(self.decision(self.run_hook(self.edit('a.ts', session='react-' + owner))))
        self.package('fastify')
        self.with_loaded('ccl-skills:nodejs-service-dev')
        self.assertIsNone(self.decision(self.run_hook(self.edit('a.ts', session='node'))))
        self.with_loaded('ccl-skills:web-react-dev')
        self.assertEqual(self.decision(self.run_hook(self.edit('a.js', session='node-web'))), 'deny')

    def test_an_outside_file_is_judged_by_its_own_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            other = Path(directory).resolve()
            (other / '.git').write_text('gitdir: elsewhere')
            (other / 'package.json').write_text(json.dumps({'dependencies': {'react': '1'}}))
            target = str(other / 'src' / 'a.ts')
            self.with_loaded('ccl-skills:nodejs-service-dev')
            self.assertEqual(self.decision(self.run_hook(self.edit(target, session='node'))), 'deny')
            self.assertEqual(self.decision(self.run_hook(
                {**self.edit(target, session='rootdir'), 'cwd': '/'})), 'deny')
            self.with_loaded('ccl-skills:web-react-dev')
            self.assertIsNone(self.decision(self.run_hook(self.edit(target, session='web'))))

    def test_a_manifest_that_cannot_be_read_accepts_only_the_language_skill(self):
        manifest = self.root / 'package.json'
        real = self.root / 'real.json'
        real.write_text(json.dumps({'dependencies': {'react': '1'}}))
        for name in ('large', 'link', 'broken'):
            with self.subTest(manifest=name):
                manifest.unlink(missing_ok=True)
                if name == 'large':
                    manifest.write_text(json.dumps({'dependencies': {'react': '1'}, 'pad': 'x' * 40000}))
                elif name == 'link':
                    manifest.symlink_to(real)
                else:
                    manifest.write_text('{')
                self.with_loaded('ccl-skills:nodejs-service-dev')
                self.assertEqual(self.decision(self.run_hook(self.edit('a.tsx', session=name + 'n'))), 'deny')
                self.with_loaded('ccl-skills:typescript-dev')
                self.assertIsNone(self.decision(self.run_hook(self.edit('a.tsx', session=name + 't'))))

    def test_a_nested_checkout_does_not_inherit_the_outer_manifest(self):
        self.package('react')
        nested = self.root / 'vendor' / 'service'
        nested.mkdir(parents=True)
        (nested / '.git').write_text('gitdir: elsewhere')
        self.with_loaded('ccl-skills:nodejs-service-dev')
        self.assertEqual(self.decision(self.run_hook(self.edit('src/a.ts', session='outer'))), 'deny')
        for target in ('vendor/service/src/a.ts', 'vendor/service/a.ts'):
            self.assertIsNone(self.decision(self.run_hook(self.edit(target, session=target))))
        (nested / 'package.json').write_text(json.dumps({'dependencies': {'react': '1'}}))
        self.assertEqual(self.decision(self.run_hook(self.edit('vendor/service/src/a.ts', session='own'))), 'deny')

    def test_an_unloaded_companion_owner_is_named_without_a_denial(self):
        self.with_loaded('ccl-skills:nodejs-service-dev')
        result = self.run_hook(self.edit('a.ts'))
        self.assertIsNone(self.decision(result))
        self.assertIn('ccl-skills:typescript-dev', self.context(result))
        self.assertEqual(self.run_hook(self.edit('a.ts')), {})

    def test_the_brief_check_is_asked_once_whether_the_first_edit_is_denied_or_passes(self):
        # Sessions built on a step nobody had seen working, and merged work the user
        # could not use; asked at the first edit, they planned to try it first.
        ask = 'has nobody seen working in the real system?'
        for order in (('a.py', 'a.go'), ('a.go', 'a.py')):
            with self.subTest(order=order):
                self.with_loaded('ccl-skills:python-service-dev')
                seen = [self.run_hook(self.edit(target, session='brief-' + order[0])) for target in order]
                # A host shows a denial's reason only, so the question must sit there.
                denied = self.decision(seen[0]) == 'deny'
                self.assertIn(ask, seen[0]['hookSpecificOutput'][
                    'permissionDecisionReason' if denied else 'additionalContext'])
                self.assertNotIn(ask, json.dumps(seen[1]))
                self.assertEqual(self.run_hook(self.edit(order[0], session='brief-' + order[0])), {})
        self.with_loaded('ccl-skills:python-service-dev')
        note = self.context(self.run_hook(self.edit('a.py', session='brief-text')))
        # One line: the OpenCode plugin forwards passed-edit notes line by line.
        self.assertNotIn('\n', note)
        # The session finds out itself. Guessed missing access, another owner, or a
        # limit the brief made up were the excuses for not looking.
        self.assertIn('Find out yourself, in another repository or service too', note)
        self.assertIn('logs, the database and production (read-only)', note)
        self.assertIn('Never assume you lack access', note)
        self.assertIn('only a refusal it returns counts', note)
        self.assertIn('nor a limit the user did not state is a reason not to look', note)
        # Looking grants no authority for side effects, and that is no excuse either.
        self.assertIn('This adds no authority: pick a check that changes nothing but test data you own', note)
        self.assertIn('that limits how you check, not whether', note)
        self.assertIn('quote the output with secrets and customer data removed', note)
        # An outage leaves the step unseen just as a refusal does.
        self.assertIn('Until that step is seen working, do not build what depends on it', note)
        self.assertIn('instead of working around it here', note)

    def test_the_brief_check_is_asked_again_after_compaction(self):
        self.with_loaded('ccl-skills:python-service-dev')
        self.assertIn('nobody seen working', self.context(self.run_hook(self.edit('a.py'))))
        self.compact()
        self.assertIn('nobody seen working', json.dumps(self.run_hook(self.edit('a.py'))))
        self.assertNotIn('nobody seen working', json.dumps(self.run_hook(self.edit('a.py'))))

    def test_a_shell_source_write_carries_the_brief_check_without_a_denial(self):
        # Some sessions write source only from the shell and never use an edit tool.
        def shell(command):
            return self.run_hook(self.payload('Bash', tool_input={'command': command}))
        (self.root / '.git').mkdir()
        (self.root / '.git/HEAD').write_text('ref: refs/heads/main\n')
        self.with_loaded('ccl-skills:python-service-dev')
        self.assertEqual(shell('cat a.py'), {})
        first = shell('printf x > a.py')
        self.assertIsNone(self.decision(first))
        self.assertIn('nobody seen working', self.context(first))
        self.assertEqual(shell('printf x > b.py'), {})
        self.assertEqual(self.run_hook(self.edit('a.py')), {})
        # The note spends no attempt: another language still meets the checkpoint.
        self.assertEqual(self.decision(self.run_hook(self.edit('a.go'))), 'deny')

    def test_the_brief_check_is_not_added_to_a_dispatch_checkpoint(self):
        result = self.run_hook(self.payload('Agent', tool_input={'prompt': 'x'}))
        self.assertEqual(self.decision(result), 'deny')
        self.assertNotIn('nobody seen working', json.dumps(result))

    def test_stage_references_are_still_named_once_when_the_edit_passes(self):
        self.with_loaded('ccl-skills:python-service-dev', 'ccl-skills:product-rd-workflow')
        result = self.run_hook(self.edit('a.py'))
        self.assertIsNone(self.decision(result))
        self.assertIn('references/stage-plan-and-design.md', self.context(result))
        self.assertIn('references/stage-quality-and-landing.md', self.context(result))
        self.assertEqual(self.run_hook(self.edit('a.py')), {})

    def test_stage_references_are_named_once_across_passed_and_denied_edits(self):
        for order in (('a.py', 'a.go'), ('a.go', 'a.py')):
            with self.subTest(order=order):
                self.with_loaded('ccl-skills:python-service-dev', 'ccl-skills:product-rd-workflow')
                seen = [json.dumps(self.run_hook(self.edit(target, session=order[0]))) for target in order]
                self.assertEqual(sum('stage-plan-and-design' in result for result in seen), 1)

    def test_shared_surface_needs_the_extraction_owner_as_well(self):
        root = self.ccl_checkout()
        gate, rule = str(root / 'hooks/gate.sh'), str(root / 'skills/sample-owner/references/rule.md')
        self.with_loaded('ccl-skills:terminal-cli-dev')
        result = self.run_hook(self.edit(gate, session='language-only'))
        self.assertEqual(self.decision(result), 'deny')
        self.assertIn('charter', result['hookSpecificOutput']['permissionDecisionReason'])
        self.with_loaded('ccl-skills:skill-extraction-workflow')
        self.assertEqual(self.decision(self.run_hook(self.edit(gate, session='extraction-only'))), 'deny')
        self.assertIsNone(self.decision(self.run_hook(self.edit(rule, session='rule'))))
        self.with_loaded('ccl-skills:skill-extraction-workflow', 'ccl-skills:terminal-cli-dev')
        self.assertIsNone(self.decision(self.run_hook(self.edit(gate, session='both'))))
        self.with_loaded('skill-extraction-workflow', 'terminal-cli-dev')
        self.assertIsNone(self.decision(self.run_hook(self.edit(gate, session='bare'))))

    def test_unproven_or_expired_loads_still_deny(self):
        self.with_loaded('ccl-skills:python-service-dev')
        with self.log.open('a') as stream:
            stream.write('not json\n')
        self.assertEqual(self.decision(self.run_hook(self.edit('a.py', session='broken'))), 'deny')
        self.with_loaded('ccl-skills:python-service-dev')
        self.boundary()
        self.assertEqual(self.decision(self.run_hook(self.edit('a.py', session='compacted'))), 'deny')

    def test_without_the_owner_map_the_edit_still_denies(self):
        self.env['CCL_DISABLE_HAZARD_CARDS'] = '1'
        self.with_loaded('ccl-skills:python-service-dev')
        self.assertEqual(self.decision(self.run_hook(self.edit('a.py'))), 'deny')


class RestoredSkillTests(HookFixture):
    """After a compaction Claude Code puts loaded skills back itself and records the text it put back."""

    PYTHON, GO = 'ccl-skills:python-service-dev', 'ccl-skills:go-microservice-dev'
    EXTRACTION, DELEGATION = 'ccl-skills:skill-extraction-workflow', 'ccl-skills:multi-agent-delegation'
    COMPACTED = {'type': 'system', 'subtype': 'compact_boundary'}
    CUT = '\n\n[... skill content truncated for compaction; use Read on the skill path if you need the full text]'

    edit = LoadedLanguageOwnerTests.edit

    def restored(self, *names, ending='', **fields):
        return {'type': 'attachment', 'attachment': {'type': 'invoked_skills', 'skills': [
            {'name': name, 'path': 'plugin:' + name, 'content': '# Rules\n\nKeep the contract.' + ending}
            for name in names]}, **fields}

    def shell(self, session='shell'):
        (self.root / '.git').mkdir(exist_ok=True)
        (self.root / '.git/HEAD').write_text('ref: refs/heads/feature\n')
        return self.payload('Bash', tool_input={'command': 'printf x > a.py'}, session_id=session)

    def dispatch(self):
        return self.payload('Agent', tool_input={'prompt': 'x'}, session_id='dispatch')

    def test_a_skill_put_back_in_full_lets_the_first_edit_through(self):
        for session in ('without-saved-position', 'synthetic'):
            with self.subTest(session=session):
                self.log.write_text('')
                self.skill_loaded(self.PYTHON, 'before')
                if session == 'synthetic':
                    self.compact()
                self.append(self.COMPACTED, self.restored(self.PYTHON))
                self.assert_passes(self.edit('a.py', session=session))
                # The one stop is not used up: a file whose skill is missing still meets it.
                self.assert_stopped(self.edit('b.go', session=session))

    def test_a_skill_put_back_in_full_lets_a_shell_write_and_a_helper_through(self):
        self.append(self.COMPACTED, self.restored(self.GO, self.DELEGATION))
        self.assert_passes(self.shell())
        self.assert_passes(self.dispatch())
        self.assertEqual(self.attempts(), 0)

    def test_a_text_the_host_cut_does_not_count(self):
        self.append(self.COMPACTED, self.restored(self.PYTHON, self.DELEGATION, ending=self.CUT))
        self.assert_stopped(self.edit('a.py'))
        self.assert_stopped(self.shell())
        self.assert_stopped(self.dispatch(), 'guard-delegation-owner.sh')
        self.append(self.COMPACTED, self.restored(self.PYTHON, ending=self.CUT + ' \n'))
        self.assert_stopped(self.edit('a.py', session='line-end-after-the-mark'))

    def test_a_name_counts_as_it_does_in_a_skill_call(self):
        # A skill installed on its own has no prefix. A skill of another plugin has a different one.
        # The check before the first helper agent takes only the name with our prefix.
        for name, counts in ((self.PYTHON.upper(), True), ('python-service-dev', True),
                             ('other:python-service-dev', False), ('multi-agent-delegation', False)):
            for way in ('called', 'put-back'):
                with self.subTest(name=name, way=way):
                    self.log.write_text('')
                    self.append(self.COMPACTED)
                    if way == 'called':
                        self.skill_loaded(name, 'load')
                    else:
                        self.append(self.restored(name))
                    if name == 'multi-agent-delegation':
                        self.assert_stopped(dict(self.dispatch(), session_id=way), 'guard-delegation-owner.sh')
                    elif counts:
                        self.assert_passes(self.edit('a.py', session=name + way))
                    else:
                        self.assert_stopped(self.edit('a.py', session=name + way))

    def test_only_the_last_line_marks_a_cut(self):
        # Arguments of the call follow the skill's text and may quote the host's words.
        self.append(self.COMPACTED, self.restored(self.PYTHON, ending=self.CUT + '\n\nARGUMENTS: explain that line'))
        self.assert_passes(self.edit('a.py'))

    def test_a_skill_for_another_language_does_not_count_and_the_missing_one_is_named(self):
        self.append(self.COMPACTED, self.restored(self.GO))
        reason = self.assert_stopped(self.edit('a.py'))
        self.assertIn(self.PYTHON, reason)
        self.assertNotIn(self.GO, reason)

    def test_a_shared_skill_file_needs_its_owner_put_back_as_well(self):
        gate = str(self.ccl_checkout() / 'hooks/gate.py')
        self.append(self.COMPACTED, self.restored(self.PYTHON))
        self.assert_stopped(self.edit(gate, session='language-only'))
        self.append(self.restored(self.EXTRACTION))
        self.assert_passes(self.edit(gate, session='both'))

    def test_a_later_compaction_ends_what_an_earlier_one_put_back(self):
        self.append(self.COMPACTED, self.restored(self.PYTHON), self.COMPACTED)
        self.assert_stopped(self.edit('a.py', session='marked'))
        # The hook knows of a compaction that the transcript does not show yet.
        self.compact()
        self.append(self.restored(self.PYTHON))
        self.assert_stopped(self.edit('a.py'))

    def test_what_the_main_session_got_back_does_not_count_for_a_helper(self):
        # The host names the main session's record in a helper's tool event too.
        self.append(self.COMPACTED, self.restored(self.PYTHON))
        self.assert_stopped(dict(self.edit('a.py'), agent_id='helper'))
        self.assert_passes(self.edit('a.py'))

    def test_only_the_hosts_own_record_counts(self):
        record = self.restored(self.PYTHON)
        quoted = json.dumps(record)
        for index, other in enumerate((
                {'type': 'user', 'message': {'content': quoted}},
                {'type': 'user', 'message': {'content': [
                    {'type': 'tool_result', 'tool_use_id': 'read', 'content': quoted}]}},
                dict(record, type='user'),
                {'type': 'attachment', 'attachment': dict(record['attachment'], type='other')},
                dict(record, isSidechain=True))):
            with self.subTest(other=other):
                self.log.write_text('')
                self.append(self.COMPACTED, other)
                self.assert_stopped(self.edit('a.py', session=f'other-{index}'))

    def test_a_malformed_record_proves_nothing_and_hides_nothing(self):
        whole = self.restored(self.PYTHON)['attachment']['skills'][0]
        broken = [None, 7, self.PYTHON, {}, {'name': self.PYTHON}, dict(whole, content=None),
                  dict(whole, content=' \n'), dict(whole, name=None), dict(whole, name=[self.PYTHON])]
        attachments = [None, [], 'invoked_skills', {'type': 'invoked_skills'}] + [
            {'type': 'invoked_skills', 'skills': skills} for skills in (None, 'x', whole, broken)]
        self.append(self.COMPACTED, *({'type': 'attachment', 'attachment': item} for item in attachments))
        self.assert_stopped(self.edit('a.py', session='broken'))
        self.append({'type': 'attachment', 'attachment': {'type': 'invoked_skills', 'skills': broken + [whole]}})
        self.assert_passes(self.edit('a.py', session='one-whole'))


class SubagentContextTests(HookFixture):
    """A subagent has a context of its own.

    Claude Code names the main session's record in a subagent's events. It keeps the subagent's own
    record in a folder next to that one and marks every entry of it with `isSidechain`.
    """

    PYTHON, GO = RestoredSkillTests.PYTHON, RestoredSkillTests.GO
    EXTRACTION, DELEGATION = RestoredSkillTests.EXTRACTION, RestoredSkillTests.DELEGATION
    COMPACTED, CUT = RestoredSkillTests.COMPACTED, RestoredSkillTests.CUT
    AGENT, BROKEN = 'a1b2c3d4e5f60718', 'this is not a record\n'

    edit, restored = RestoredSkillTests.edit, RestoredSkillTests.restored
    shell, dispatch = RestoredSkillTests.shell, RestoredSkillTests.dispatch

    def own(self, *events, agent=AGENT, run=''):
        """Add events to a subagent's own record; `run` is the folder of a workflow."""
        path = self.log.with_suffix('') / 'subagents' / run / f'agent-{agent}.jsonl'
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a') as stream:
            for event in events:
                stream.write(json.dumps({**event, 'isSidechain': True, 'agentId': agent}) + '\n')
        return path

    def by_subagent(self, payload, agent=AGENT, **extra):
        return dict(payload, agent_id=agent, **extra)

    def test_a_subagent_that_loaded_the_skill_itself_is_not_stopped(self):
        for case, run, main in (('plain', '', ''), ('workflow', 'workflows/wf_1', ''),
                                ('main record broken', '', self.BROKEN), ('record named by the host', '', '')):
            with self.subTest(case=case):
                shutil.rmtree(self.log.with_suffix(''), ignore_errors=True)
                self.log.write_text(main)
                path = self.own(*self.load(self.PYTHON, 'first'), *self.load(self.DELEGATION, 'second'), run=run)
                extra = {'session_id': case}
                if case == 'record named by the host':
                    extra['agent_transcript_path'] = str(path)
                before = self.attempts()
                for call in (self.edit('a.py'), self.shell(), self.dispatch()):
                    self.assert_passes(self.by_subagent(call, **extra))
                self.assertEqual(self.attempts(), before)
                # The one stop is still there for a file in another language.
                reason = self.assert_stopped(self.by_subagent(self.edit('b.go'), **extra))
                self.assertIn(self.GO, reason)
                self.assertNotIn(self.PYTHON, reason)

    def test_a_large_image_does_not_hide_what_a_context_holds(self):
        image = {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': 'shot', 'content': [
            {'type': 'image', 'source': {'type': 'base64', 'data': 'A' * (5 * 1024 * 1024)}}]}]}}
        self.append(image)
        self.assert_stopped(self.edit('a.py', session='edit-without'))
        self.assert_stopped(self.shell('shell-without'))
        self.own(*self.load(self.PYTHON), image)
        self.assert_passes(self.by_subagent(self.edit('a.py')))
        self.assert_stopped(self.by_subagent(self.edit('b.go')))
        self.append(*self.load(self.PYTHON), image)
        self.assert_passes(self.edit('a.py'))
        self.assert_stopped(self.edit('b.go'))
        self.assert_passes(self.edit('b.go'))
        # The hooks for a compaction read the record too. What was loaded before it no longer counts,
        # and the one stop comes back.
        self.assertEqual(self.compact(), {})
        self.append(self.COMPACTED, image, *self.load(self.GO, 'again'), image)
        self.assert_passes(self.edit('b.go'))
        self.assertIn(self.PYTHON, self.assert_stopped(self.edit('a.py')))

    def test_a_skill_that_codex_received_through_a_script_counts_at_the_first_edit(self):
        text = (ROOT / 'skills' / self.PYTHON.partition(':')[2] / 'SKILL.md').read_text()

        def script(shown):
            return ({'type': 'response_item', 'payload': {
                'type': 'custom_tool_call', 'name': 'exec', 'call_id': 'c', 'input': 'text(await read(names))'}},
                {'type': 'response_item', 'payload': {'type': 'custom_tool_call_output', 'call_id': 'c', 'output': [
                    {'type': 'input_text', 'text': part} for part in shown]}})
        whole = [text[at:at + 7000] for at in range(0, len(text), 7000)]
        self.append(*script(whole))
        self.assert_passes(self.edit('a.py', session='whole'))
        self.assert_stopped(self.edit('b.go', session='whole'))
        self.log.write_text('')
        self.append(*script(whole[:-1]))
        self.assertIn(self.PYTHON, self.assert_stopped(self.edit('a.py', session='part')))

    def test_a_skill_put_back_in_the_subagent_lets_it_through(self):
        for told in (False, True):
            with self.subTest(told=told):
                agent = f'agent-{told}'
                self.own(*self.load(self.PYTHON), agent=agent)
                if told:
                    self.compact(agent_id=agent)
                self.own(self.COMPACTED, self.restored(self.PYTHON), agent=agent)
                self.assert_passes(self.by_subagent(self.edit('a.py'), agent))

    def test_a_shared_skill_file_needs_both_skills_in_the_subagent(self):
        gate = str(self.ccl_checkout() / 'hooks/gate.py')
        self.own(*self.load(self.PYTHON))
        self.assert_stopped(self.by_subagent(self.edit(gate, session='one')))
        self.own(*self.load(self.EXTRACTION, 'second'))
        self.assert_passes(self.by_subagent(self.edit(gate, session='both')))
        write = self.payload('Bash', tool_input={'command': 'printf x > ' + gate}, session_id='shell')
        self.assert_passes(self.by_subagent(write))

    def test_a_skill_that_is_not_in_the_subagents_context_still_stops_it(self):
        for index, events in enumerate((
                (), self.load(self.GO), (*self.load(self.PYTHON), self.COMPACTED),
                (self.COMPACTED, self.restored(self.PYTHON, ending=self.CUT)),
                (self.COMPACTED, self.restored(self.PYTHON), self.COMPACTED))):
            with self.subTest(events=events):
                self.own(*events, agent=f'agent-{index}')
                self.assert_stopped(self.by_subagent(self.edit('a.py'), f'agent-{index}'))
        self.own(*self.load(self.PYTHON), agent='another')
        self.own()
        self.assert_stopped(self.by_subagent(self.edit('a.py')))

    def test_a_compaction_of_the_subagent_allows_one_more_stop(self):
        call = self.by_subagent(self.edit('a.py'))
        self.own()
        self.assert_stopped(call)
        self.assert_passes(call)
        self.compact(agent_id=self.AGENT)
        self.own(self.COMPACTED)
        self.assert_stopped(call)
        self.assert_passes(call)

    def test_one_skill_in_each_context_is_not_enough_for_a_call_that_needs_two(self):
        gate = str(self.ccl_checkout() / 'hooks/gate.py')
        self.skill_loaded(self.EXTRACTION, 'main')
        self.own(*self.load(self.PYTHON))
        reason = self.assert_stopped(self.by_subagent(self.edit(gate, session='shared')))
        # The message names what the subagent lacks, not what the main session lacks.
        self.assertIn('This edit targets a ccl-skills shared-skill', reason)
        self.assertNotIn(self.PYTHON, reason)
        self.skill_loaded(self.GO, 'second')
        reason = self.assert_stopped(self.by_subagent(self.edit('a.py', 'b.go', session='two-languages')))
        self.assertIn(self.GO, reason)
        self.assertNotIn(self.PYTHON, reason)

    def test_of_the_main_sessions_skills_only_the_loaded_ones_count_for_a_subagent(self):
        self.own(*self.load(self.GO))
        self.append(self.COMPACTED, self.restored(self.PYTHON))
        self.assert_stopped(self.by_subagent(self.edit('a.py', session='put-back')))
        self.skill_loaded(self.PYTHON, 'main')
        self.assert_passes(self.by_subagent(self.edit('a.py', session='loaded')))

    def test_what_a_subagent_loaded_does_not_count_for_the_main_session(self):
        self.own(*self.load(self.PYTHON))
        self.append(*({**event, 'isSidechain': True} for event in self.load(self.PYTHON)))
        self.assert_stopped(self.edit('a.py'))

    def test_without_a_usable_record_of_its_own_a_subagent_is_judged_by_the_main_session(self):
        folder = self.log.with_suffix('') / 'subagents'
        for run in ('', 'workflows/wf_1'):
            self.own(*self.load(self.PYTHON), agent='twice', run=run)
        for run in ('workflows/wf_1', 'workflows/wf_2'):
            self.own(*self.load(self.PYTHON), agent='two-runs', run=run)
        self.own(*self.load(self.PYTHON), agent='only', run='workflows/wf_1')
        with self.own(*self.load(self.PYTHON), agent='damaged').open('a') as stream:
            stream.write(self.BROKEN)
        (folder / 'agent-folder.jsonl').mkdir()
        (folder / 'agent-x').mkdir()
        for agent in ('missing', 'twice', 'two-runs', 'damaged'):
            with self.subTest(shell=agent):
                self.assert_stopped(self.by_subagent(self.shell('shell'), agent))
        self.skill_loaded(self.GO, 'main')
        # The last ones are no ids: patterns, paths to a record that exists, a name no file can have.
        for agent in ('missing', 'twice', 'two-runs', 'damaged', 'folder',
                      'onl?', 'x/../workflows/wf_1/agent-only', 'a' * 300, '\u5b57' * 128):
            with self.subTest(edit=agent):
                reason = self.assert_stopped(self.by_subagent(self.edit('a.py', 'b.go', session='edit'), agent))
                self.assertIn(self.PYTHON, reason)
                self.assertNotIn(self.GO, reason)
        for main in ('without-ending', 'another.jsonl'):
            with self.subTest(main=main):
                (self.root / main).write_text('')
                self.assert_stopped(self.by_subagent(self.edit('a.py'), 'only', transcript_path=str(self.root / main)))

    def test_a_subagent_is_stopped_when_the_host_names_only_its_own_record(self):
        (self.root / 'own.jsonl').write_text('')
        call = self.by_subagent(self.edit('a.py'), agent_transcript_path=str(self.root / 'own.jsonl'))
        del call['transcript_path']
        self.assert_stopped(call)

    def test_a_folder_with_the_name_of_the_record_does_not_hide_it(self):
        (self.log.with_suffix('') / 'subagents' / f'agent-{self.AGENT}.jsonl').mkdir(parents=True)
        self.own(*self.load(self.PYTHON), run='workflows/wf_1')
        self.assert_passes(self.by_subagent(self.edit('a.py')))

    def test_a_shell_write_with_an_unusable_main_record(self):
        # Never stopped, as for a main session. The question about the unseen step needs a loaded skill.
        for case, events, asked in (('loaded', self.load(self.PYTHON), True), ('not loaded', (), False)):
            for compacted in (False, True):
                with self.subTest(case=case, compacted=compacted):
                    agent = f"{case.replace(' ', '-')}-{compacted}"
                    self.log.write_text('' if compacted else self.BROKEN)
                    if compacted:
                        self.compact(agent_id=agent)
                        self.own(self.COMPACTED, agent=agent)
                    self.own(*events, agent=agent)
                    write = self.by_subagent(self.shell('synthetic'), agent)
                    result = self.run_hook(write)
                    self.assertIsNone(self.decision(result))
                    context = result.get('hookSpecificOutput', {}).get('additionalContext', '')
                    self.assertEqual('nobody seen working' in context, asked)
                    self.assertEqual(self.run_hook(write), {})

    def test_reading_a_web_page_is_not_handing_over_work(self):
        # Claude Code reads pages through a subagent of its own that has no other tool.
        def start(args, session):
            return self.payload('Agent', session_id=session, tool_input=args)
        self.assert_passes(start({'subagent_type': 'web-fetch', 'prompt': 'x'}, 'pages'))
        self.assertEqual(self.attempts(), 0)
        for index, kind in enumerate(('Explore', 'web-fetcher', 'team:web-fetch', '', None, ['web-fetch'])):
            with self.subTest(kind=kind):
                self.assert_stopped(start({'subagent_type': kind, 'prompt': 'x'}, f'kind-{index}'),
                                    'guard-delegation-owner.sh')
        for index, args in enumerate((None, 'web-fetch')):
            with self.subTest(args=args):
                self.assert_stopped(start(args, f'args-{index}'), 'guard-delegation-owner.sh')


class HazardHelperTests(unittest.TestCase):
    def setUp(self):
        self.cards = load_module('hazard_cards_test', ROOT / 'hooks/hazard_cards.py')

    def test_failure_card(self):
        for text in ('except Exception:\n    pass', 'catch (err) {}', 'requests.get(url)',
                     'fetch(url)', 'db.query("SELECT " + field)'):
            self.assertIn('failure_timeout', self.cards.detect_hazards(['x.ts'], {'content': text}))

    def test_package_walk(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'project'
            sub = root / 'app'
            sub.mkdir(parents=True)
            outside = Path(tmp) / 'package.json'
            outside.write_text('{"dependencies":{"react-native":"1"}}')
            manifest = sub / 'package.json'
            def owner():
                return self.cards.candidate_owners(['app/src.ts'], root)
            for dependency, slug in [('express', 'nodejs-service-dev'), ('react', 'web-react-dev'),
                                     ('react-native', 'app-cross-platform-dev')]:
                manifest.write_text(json.dumps({'dependencies': {dependency: '1'}}))
                self.assertIn('ccl-skills:' + slug, owner())
            fallback = ['ccl-skills:typescript-dev']
            manifest.write_text('{"engines":{"node":">=18"}}')
            self.assertEqual(owner(), fallback)
            manifest.unlink()
            manifest.write_text('{}')
            original = os.open
            def swap_file(path, flags, **kwargs):
                if path == 'package.json':
                    manifest.unlink()
                    manifest.symlink_to(outside)
                return original(path, flags, **kwargs)
            with patch.object(os, 'open', swap_file):
                self.assertEqual(owner(), fallback)
            self.assertTrue(manifest.is_symlink())
            self.assertEqual(owner(), fallback)
            manifest.unlink()
            os.mkfifo(manifest)
            def guarded_open(path, flags, **kwargs):
                if path == 'package.json':
                    self.assertTrue(flags & os.O_NONBLOCK)
                return original(path, flags, **kwargs)
            with patch.object(os, 'open', guarded_open):
                self.assertEqual(owner(), fallback)
            manifest.unlink()
            original = os.open
            def swap(path, flags, **kwargs):
                if path == 'app' and not sub.is_symlink():
                    sub.rename(root / 'old')
                    sub.symlink_to(tmp)
                return original(path, flags, **kwargs)
            with patch.object(os, 'open', swap):
                self.assertEqual(owner(), fallback)
            self.assertTrue(sub.is_symlink())
            self.assertEqual(owner(), fallback)

    def test_owner_map_matches_the_review_gate(self):
        source = (ROOT / 'skills/code-review/scripts/review_gate_profile.py').read_text()
        block = source[source.index('FILE_TYPE_OWNERS: dict'):]
        block = block[block.index('{'):block.index('\n}\n') + 2]
        self.assertEqual(ast.literal_eval(block), self.cards.FILE_TYPE_OWNERS)
        self.assertEqual(self.cards.candidate_owners(['a.TSX', 'b.ts', None, 'c.md']),
                         ['ccl-skills:typescript-dev', 'ccl-skills:web-react-dev'])

    def test_each_class_matches_its_own_tokens_only(self):
        samples = {
            'concurrency': 'await asyncio.gather(a(), b())',
            'tx_money_auth': 'SELECT balance FROM wallet FOR UPDATE',
            'retry_idempotency': 'rdb.SetNX(ctx, key, token, ttl)',
            'contract_schema': 'class Order(BaseModel): amount: int = Field(gt=0)',
        }
        for tag, text in samples.items():
            with self.subTest(tag=tag):
                self.assertEqual(self.cards.detect_hazards(['x.py'], {'content': text}), [tag])
        long_annotation = 'class A(BaseModel): x: Annotated[' + 'int, ' * 60 + '] = Field(gt=0)'
        self.assertEqual(self.cards.detect_hazards(['x.py'], {'content': long_annotation}), ['contract_schema'])
        # The bounded Redis NX forms still match their real shapes.
        for text in ('r.set(key, val, nx=True, ex=30)', 'SET lock:order:1 token NX PX 3000'):
            self.assertEqual(self.cards.detect_hazards(['x.py'], {'content': text}), ['retry_idempotency'])
        self.assertEqual(self.cards.detect_hazards(['db/migrations/001.py'], {}), ['contract_schema'])
        self.assertEqual(self.cards.detect_hazards(['x.py'], {'content': 'return a + b'}), [])
        self.assertEqual(self.cards.detect_hazards(['x.py'], 'not a dict'), [])

    def test_edit_text_covers_host_shapes_and_stays_byte_bounded(self):
        detect = self.cards.detect_hazards
        self.assertEqual(detect(['x.go'], {'edits': [{'old_string': 'a', 'new_string': 'go run()'}]}), ['concurrency'])
        self.assertEqual(detect(['x.go'], {'ReplacementChunks': json.dumps([{'ReplacementContent': 'errgroup'}])}),
                         ['concurrency'])
        self.assertEqual(detect(['x.go'], {'command': '*** Begin Patch\n+go func() {}()'}), ['concurrency'])
        self.assertEqual(detect(['x.go'], {'edit_snippet': 'singleflight'}), ['retry_idempotency'])
        wide = '中' * 40000
        text = self.cards.extract_edit_text({'content': wide, 'new_string': 'errgroup'})
        self.assertLessEqual(len(text.encode('utf-8')), self.cards.MAX_SCAN_BYTES)
        self.assertNotIn('errgroup', text)
        # An oversized chunk string is scanned as raw text, never parsed.
        with patch.object(self.cards.json, 'loads', side_effect=AssertionError('parsed')):
            self.assertEqual(self.cards.extract_edit_text({'edits': 'x' * 40000}), 'x' * 32768)

    def test_transaction_and_retry_guidance(self):
        cards = self.cards.pack_cards(['tx_money_auth', 'retry_idempotency'])
        for rule in ('Fail closed', 'RPC/HTTP/MQ/Redis', 'at-least-once', 'billable', 'auditable',
                     'state machines', 'TTL'):
            self.assertIn(rule, cards)

    def test_pack_fits_all_cards_and_claims_only_what_it_emits(self):
        tags = [tag for tag, _, _ in self.cards.HAZARD_SPECS]
        packed = self.cards.pack_cards(tags)
        self.assertLessEqual(len(packed.encode('utf-8')), self.cards.MAX_CARD_BYTES)
        self.assertEqual([line.split(']')[0] for line in packed.splitlines()],
                         ['[ccl-hazard-card:' + tag for tag in tags])
        claimed = []
        small = self.cards.pack_cards(tags, lambda tag: claimed.append(tag) or True, max_bytes=120)
        self.assertEqual(claimed, ['concurrency'])
        self.assertLessEqual(len(small.encode('utf-8')), 120)
        self.assertTrue(small.startswith('[ccl-hazard-card:concurrency]'))
        self.assertEqual(self.cards.pack_cards(['concurrency', 'unknown'], lambda tag: False), '')


if __name__ == '__main__':
    unittest.main()
