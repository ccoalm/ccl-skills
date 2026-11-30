#!/usr/bin/env python3
"""Bounded skill-loading checkpoints on synthetic host events and files."""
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


class SkillLoadingTests(unittest.TestCase):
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

    def compact_event(self, event):
        return self.run_hook({'hook_event_name': event, 'session_id': 'synthetic',
                              'transcript_path': str(self.log), 'cwd': str(self.root)},
                             'skill-context-compact.sh')

    def compact(self):
        self.assertEqual(self.compact_event('PreCompact'), {})
        return self.compact_event('PostCompact')

    def boundary(self):
        self.append({'type': 'compacted', 'payload': {'message': 'summary'}})

    def attempts(self):
        return len(list(self.root.glob('ccl-skill-loading-*/*/attempt-*')))

    def test_default_checkpoint_without_repo_opt_in_replans_once(self):
        result = self.run_hook(self.payload())
        self.assertEqual(self.decision(result), 'deny')
        reason = result['hookSpecificOutput']['permissionDecisionReason']
        self.assertIn('multi-agent-delegation', reason)
        self.assertIn('implementation', reason.lower())
        self.assertNotIn('permissionDecision":"ask', json.dumps(result))
        self.assertEqual(self.run_hook(self.payload()), {})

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

    def skill_loaded(self, name, ident):
        self.append({'type': 'assistant', 'message': {'content': [
            {'type': 'tool_use', 'id': ident, 'name': 'Skill', 'input': {'skill': name}}]}},
            {'type': 'user', 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': ident, 'content': 'Loaded owner'}]}})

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
        self.skill_loaded('ccl-skills:python-service-dev', 'py')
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
        resolve = module._target
        for command in ('touch ' + operands, code, redirects):
            with self.subTest(command=command[:20]):
                self.assertLess(len(command), 65536)
                calls = []
                # The bound is on path work, not only on the returned list.
                with patch.object(module, '_target', side_effect=lambda *a: calls.append(a) or resolve(*a)):
                    targets = module.bash_write_targets(command, str(self.root))
                self.assertLessEqual(len(calls), module.MAX_TARGETS)
                self.assertEqual(len(targets), module.MAX_TARGETS)
                self.assertTrue(targets[0].endswith(('gate0.py', 'w0.py', 'r0.py')))

    def test_bash_write_with_the_extraction_owner_loaded_is_not_checkpointed(self):
        root = self.shared_files()
        self.extraction_loaded()
        self.assertEqual(self.run_hook(self.bash('echo x > hooks/gate.sh', root)), {})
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
                                claim_attempt=lambda *args: True,
                                claim_hazard=lambda *args: True)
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

    def test_first_edit_names_missing_candidate_stack_owner_and_omits_when_loaded(self):
        go_file = self.root / 'order_service.go'
        first = self.run_hook(self.payload('Write', session_id='cand-go',
                                           tool_input={'file_path': str(go_file), 'content': 'package order\n'}))
        self.assertEqual(self.decision(first), 'deny')
        reason = first['hookSpecificOutput']['permissionDecisionReason']
        self.assertIn('ccl-skills:go-microservice-dev', reason)

        # Dual-owner .tsx names both typescript-dev and web-react-dev when unloaded.
        tsx_file = self.root / 'CheckoutPanel.tsx'
        tsx_res = self.run_hook(self.payload('Write', session_id='cand-tsx',
                                             tool_input={'file_path': str(tsx_file), 'content': 'export const X = 1;\n'}))
        tsx_reason = tsx_res['hookSpecificOutput']['permissionDecisionReason']
        self.assertIn('ccl-skills:typescript-dev', tsx_reason)
        self.assertIn('ccl-skills:web-react-dev', tsx_reason)

        # Already-loaded candidate owner is not demanded again as missing.
        self.skill_loaded('ccl-skills:python-service-dev', 'py-loaded')
        py_res = self.run_hook(self.payload('Edit', session_id='cand-loaded'))
        py_reason = py_res['hookSpecificOutput']['permissionDecisionReason']
        self.assertNotIn('Candidate stack owner(s) from target file extension: ccl-skills:python-service-dev',
                         py_reason)

    def test_hazard_micro_card_injects_on_deny_and_once_per_epoch_on_allow(self):
        # 1. First edit with concurrency hazard injects micro-card on deny and claims that tag for the epoch.
        go_target = self.root / 'worker.go'
        deny_res = self.run_hook(self.payload(
            'Write', session_id='haz-epoch',
            tool_input={'file_path': str(go_target), 'content': 'package w\nfunc run() { go func() {}() }\n'},
        ))
        self.assertEqual(self.decision(deny_res), 'deny')
        deny_reason = deny_res['hookSpecificOutput']['permissionDecisionReason']
        self.assertIn('[ccl-hazard-card:concurrency]', deny_reason)
        self.assertEqual(self.attempts(), 1)

        # Retry of the SAME hazard tag in the same epoch returns {} without re-nagging or perturbing attempts().
        retry_same = self.run_hook(self.payload(
            'Write', session_id='haz-epoch',
            tool_input={'file_path': str(go_target), 'content': 'package w\nfunc run() { go func() {}() }\n'},
        ))
        self.assertEqual(retry_same, {})
        self.assertEqual(self.attempts(), 1)

        # 2. Post-checkpoint edit introducing NEW hazard classes (tx_money_auth + retry_idempotency)
        # injects bounded additionalContext (<= 1200 UTF-8 bytes) without denying, once per tag per epoch.
        allow_tx = self.run_hook(self.payload(
            'Edit', session_id='haz-epoch',
            tool_input={
                'file_path': str(go_target),
                'new_string': 'err := db.Transaction(func(tx *gorm.DB) error { return redisClient.SetNX(ctx, k, v, ttl).Err() })',
            },
        ))
        self.assertIsNone(self.decision(allow_tx))
        ctx_text = allow_tx.get('hookSpecificOutput', {}).get('additionalContext', '')
        self.assertIn('[ccl-hazard-card:tx_money_auth]', ctx_text)
        self.assertIn('[ccl-hazard-card:retry_idempotency]', ctx_text)
        self.assertLessEqual(len(ctx_text.encode('utf-8')), 1200)
        self.assertEqual(self.attempts(), 1)

        # Repeating those hazard tags in the same epoch produces {}.
        repeat_tx = self.run_hook(self.payload(
            'Edit', session_id='haz-epoch',
            tool_input={'file_path': str(go_target), 'new_string': 'db.Transaction(fn)'},
        ))
        self.assertEqual(repeat_tx, {})

        # A fourth unseen hazard class (contract_schema via apply_patch on .py/.ts) still fires once.
        patch_text = (
            '*** Begin Patch\n'
            '*** Update File: migrations/001_init.py\n'
            '@@\n'
            '+op.add_column("orders", sa.Column("amount_cents", sa.BigInteger(), nullable=False))\n'
            '*** End Patch'
        )
        allow_schema = self.run_hook(self.payload(
            'apply_patch', session_id='haz-epoch',
            tool_input={'command': patch_text},
        ))
        self.assertIsNone(self.decision(allow_schema))
        schema_ctx = allow_schema.get('hookSpecificOutput', {}).get('additionalContext', '')
        self.assertIn('[ccl-hazard-card:contract_schema]', schema_ctx)
        self.assertLessEqual(len(schema_ctx.encode('utf-8')), 1200)

        # Compaction resets the epoch so hazard tags re-arm cleanly in the new context window.
        self.append({'type': 'compacted', 'payload': {'message': 'summary'}})
        rearmed = self.run_hook(self.payload(
            'Edit', session_id='haz-epoch',
            tool_input={'file_path': str(go_target), 'new_string': 'db.Transaction(fn)'},
        ))
        self.assertEqual(self.decision(rearmed), 'deny')
        self.assertIn('[ccl-hazard-card:tx_money_auth]',
                      rearmed['hookSpecificOutput']['permissionDecisionReason'])

    def test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds(self):
        # 1. Existing regular file inside cwd triggers hazard detection even when new_string is benign,
        # while symlinked files, symlinked parent dirs, hardlinks, and outside-cwd files are not read from disk.
        regular = self.root / 'svc.py'
        regular.write_text('async def handle():\n    asyncio.create_task(run_bg())\n', encoding='utf-8')
        first_plain = self.run_hook(self.payload(
            'Edit', session_id='disk-scan',
            tool_input={'file_path': str(self.root / 'plain.py'), 'new_string': 'x = 1\n'},
        ))
        self.assertEqual(self.decision(first_plain), 'deny')
        from_disk = self.run_hook(self.payload(
            'Edit', session_id='disk-scan',
            tool_input={'file_path': str(regular), 'new_string': 'x = 2\n'},
        ))
        self.assertIn('[ccl-hazard-card:concurrency]',
                      from_disk.get('hookSpecificOutput', {}).get('additionalContext', ''))

        outside_dir = tempfile.TemporaryDirectory()
        self.addCleanup(outside_dir.cleanup)
        secret_py = Path(outside_dir.name) / 'secret_tx.py'
        secret_py.write_text('with session.begin():\n    pass\n', encoding='utf-8')

        sym_file = self.root / 'sym_tx.py'
        sym_file.symlink_to(secret_py)
        sym_dir = self.root / 'linked_dir'
        sym_dir.symlink_to(Path(outside_dir.name))
        hard_src = self.root / 'hard_src.py'
        hard_src.write_text('with session.begin():\n    pass\n', encoding='utf-8')
        hard_alias = self.root / 'hard_alias.py'
        os.link(hard_src, hard_alias)

        for unsafe_target in (sym_file, sym_dir / 'secret_tx.py', hard_alias, secret_py):
            with self.subTest(unsafe_target=str(unsafe_target)):
                res = self.run_hook(self.payload(
                    'Edit', session_id='disk-scan',
                    tool_input={'file_path': str(unsafe_target), 'new_string': 'y = 1\n'},
                ))
                self.assertEqual(res, {})

        # 2. Upstream additionalContext is preserved alongside post-checkpoint hazard micro-cards.
        plugin = self.root / 'plugin'
        engine = plugin / 'scripts/owner-dispatch/owner-dispatch.sh'
        engine.parent.mkdir(parents=True)
        advisory = {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'additionalContext': 'upstream-note'}}
        engine.write_text("#!/bin/sh\nprintf '%s\\n' '" + json.dumps(advisory) + "'\n")
        old_plugin_root = self.env['CLAUDE_PLUGIN_ROOT']
        self.env['CLAUDE_PLUGIN_ROOT'] = str(plugin)
        try:
            self.assertEqual(self.decision(self.run_hook(self.payload(session_id='merge-adv'))), 'deny')
            merged = self.run_hook(self.payload(
                'Edit', session_id='merge-adv',
                tool_input={'file_path': str(self.root / 'api.ts'),
                            'new_string': 'await prisma.$transaction(async (tx) => {})'},
            ))
            merged_ctx = merged['hookSpecificOutput']['additionalContext']
            self.assertIn('upstream-note', merged_ctx)
            self.assertIn('[ccl-hazard-card:tx_money_auth]', merged_ctx)
        finally:
            self.env['CLAUDE_PLUGIN_ROOT'] = old_plugin_root

        # 3. Kill-switch CCL_DISABLE_HAZARD_CARDS=1 suppresses candidate hints and hazard cards completely.
        self.env['CCL_DISABLE_HAZARD_CARDS'] = '1'
        try:
            disabled_deny = self.run_hook(self.payload(
                'Write', session_id='kill-switch',
                tool_input={'file_path': str(self.root / 'pay.go'),
                            'content': 'package p\nfunc f() { go func() {}() }\n'},
            ))
            self.assertEqual(self.decision(disabled_deny), 'deny')
            disabled_reason = disabled_deny['hookSpecificOutput']['permissionDecisionReason']
            self.assertNotIn('ccl-skills:go-microservice-dev', disabled_reason)
            self.assertNotIn('[ccl-hazard-card:', disabled_reason)
            disabled_allow = self.run_hook(self.payload(
                'Edit', session_id='kill-switch',
                tool_input={'file_path': str(self.root / 'pay.go'), 'new_string': 'db.Transaction(fn)'},
            ))
            self.assertEqual(disabled_allow, {})
        finally:
            self.env.pop('CCL_DISABLE_HAZARD_CARDS', None)

        # 4. All 4 hazard classes pack intact (no mid-sentence truncation) under MAX_CARD_BYTES (1200B),
        # and tight max_bytes budgets never claim undelivered tags prematurely.
        self.assertEqual(self.decision(self.run_hook(self.payload(session_id='four-cards'))), 'deny')
        all_four = self.run_hook(self.payload(
            'Edit', session_id='four-cards',
            tool_input={
                'file_path': str(self.root / 'migrations' / '002_ledger.go'),
                'new_string': 'go func() { db.Transaction(func(tx *gorm.DB) error { return rdb.SetNX(ctx, k, v, ttl).Err() }) }()',
            },
        ))
        four_ctx = all_four['hookSpecificOutput']['additionalContext']
        self.assertLessEqual(len(four_ctx.encode('utf-8')), 1200)
        for tag in ('concurrency', 'tx_money_auth', 'retry_idempotency', 'contract_schema'):
            self.assertIn(f'[ccl-hazard-card:{tag}]', four_ctx)
        self.assertTrue(four_ctx.endswith('rollback notes.'), four_ctx)

        spec = importlib.util.spec_from_file_location('hazard_budget_test', ROOT / 'hooks/hazard_cards.py')
        hz = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hz)
        packed, delivered = hz.pack_micro_cards(
            ('concurrency', 'tx_money_auth', 'retry_idempotency', 'contract_schema'),
            max_bytes=500,
        )
        self.assertEqual(delivered, ['concurrency'])
        self.assertLessEqual(len(packed.encode('utf-8')), 500)

        sl_spec = importlib.util.spec_from_file_location('skill_loading_budget_test', ROOT / 'hooks/skill-loading.py')
        sl_mod = importlib.util.module_from_spec(sl_spec)
        sl_spec.loader.exec_module(sl_mod)
        claimed_under_cap = []
        cap_state = SimpleNamespace(claim_hazard=lambda tag, ep: claimed_under_cap.append(tag) or True)
        with patch.object(hz, 'MAX_CARD_BYTES', 500):
            capped_text = sl_mod.claim_and_pack_cards(
                hz, cap_state,
                ('concurrency', 'tx_money_auth', 'retry_idempotency', 'contract_schema'),
                ['ep', 1, 1],
            )
        self.assertLessEqual(len(capped_text.encode('utf-8')), 500)
        self.assertEqual(claimed_under_cap, ['concurrency'])

    def test_missing_or_failing_hazard_helper_preserves_checkpoint_and_kill_switch_skips_import(self):
        # 1. Isolated runtime copy omitting hooks/hazard_cards.py still enforces first-edit deny.
        minimal = self.root / 'minimal-plugin'
        (minimal / 'hooks').mkdir(parents=True)
        (minimal / 'agent-context').mkdir(parents=True)
        for rel in ('hooks/owner-dispatch-guard.sh', 'hooks/host-input.py', 'hooks/skill-loading.py',
                    'agent-context/session-start.md'):
            src = ROOT / rel
            dst = minimal / rel
            dst.write_bytes(src.read_bytes())
            dst.chmod(src.stat().st_mode & 0o777)
        env_min = dict(self.env, CLAUDE_PLUGIN_ROOT=str(minimal))
        proc = subprocess.run(
            ['bash', str(minimal / 'hooks/owner-dispatch-guard.sh')],
            input=json.dumps(self.payload('Write', session_id='no-helper',
                                          tool_input={'file_path': str(self.root / 'svc.go'),
                                                      'content': 'package s\nfunc f(){ go func(){}() }\n'})),
            text=True, capture_output=True, env=env_min, cwd=self.root, timeout=10,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out_min = json.loads(proc.stdout)
        self.assertEqual(self.decision(out_min), 'deny', out_min)
        self.assertNotIn('unavailable', out_min.get('systemMessage', ''))

        # 2. Scanner or hazard-state error after attempt is claimed still returns the core deny.
        spec = importlib.util.spec_from_file_location('checkpoint_iso_test', ROOT / 'hooks/skill-loading.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        broken_hazards = SimpleNamespace(
            is_disabled=lambda: False,
            candidate_owners=lambda p: ['ccl-skills:go-microservice-dev'],
            detect_hazards=lambda *a: (_ for _ in ()).throw(RuntimeError('boom')),
        )
        with patch.dict(os.environ, self.env), patch.object(mod, 'hazard_helper', return_value=broken_hazards):
            iso_res = mod.handle(
                self.payload('Write', session_id='scan-err',
                             tool_input={'file_path': str(self.root / 'svc.go'), 'content': 'package s\n'}),
                {},
            )
        self.assertEqual(self.decision(iso_res), 'deny', iso_res)
        self.assertIn('ccl-skills:go-microservice-dev',
                      iso_res['hookSpecificOutput']['permissionDecisionReason'])

        # 3. Kill-switch CCL_DISABLE_HAZARD_CARDS=1 skips importing hazard_cards.py completely.
        import_calls = []
        with patch.dict(os.environ, {**self.env, 'CCL_DISABLE_HAZARD_CARDS': '1'}), \
                patch.object(mod, 'hazard_helper', side_effect=lambda: import_calls.append(1)):
            ks_res = mod.handle(
                self.payload('Write', session_id='ks-no-import',
                             tool_input={'file_path': str(self.root / 'svc.go'), 'content': 'package s\n'}),
                {},
            )
        self.assertEqual(self.decision(ks_res), 'deny')
        self.assertEqual(import_calls, [])

    def test_parallel_first_edit_and_allow_emit_contested_hazard_tag_once(self):
        spec = importlib.util.spec_from_file_location('checkpoint_race_test', ROOT / 'hooks/skill-loading.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        claimed_tags = set()
        allow_res_holder = {}
        real_state_cls = mod.State

        class InterleavingState:
            def __init__(self, key):
                self._inner = real_state_cls(key)
                self.fd = self._inner.fd

            def close(self):
                self._inner.close()

            def read(self, name='context.json'):
                return self._inner.read(name)

            def save(self, name, info, before_context=None):
                return self._inner.save(name, info, before_context)

            def has_attempt(self, lane, epoch):
                return self._inner.has_attempt(lane, epoch)

            def claim_attempt(self, lane, epoch):
                won = self._inner.claim_attempt(lane, epoch)
                if won and 'allow' not in allow_res_holder:
                    # Simulate a parallel sibling running right after attempt is claimed
                    # and winning the hazard-tag reservation on the allow path first.
                    with patch.object(mod, 'State', real_state_cls):
                        allow_res_holder['allow'] = mod.handle(
                            outer_payload,
                            {},
                        )
                return won

            def claim_hazard(self, tag, epoch):
                res = self._inner.claim_hazard(tag, epoch)
                if res:
                    claimed_tags.add(tag)
                return res

        outer_payload = self.payload(
            'Write', session_id='parallel-race',
            tool_input={'file_path': str(self.root / 'race.go'),
                        'content': 'package r\nfunc f() { go func() {}() }\n'},
        )
        with patch.dict(os.environ, self.env), patch.object(mod, 'State', InterleavingState):
            deny_res = mod.handle(outer_payload, {})

        self.assertEqual(self.decision(deny_res), 'deny')
        allow_ctx = allow_res_holder['allow'].get('hookSpecificOutput', {}).get('additionalContext', '')
        deny_reason = deny_res['hookSpecificOutput']['permissionDecisionReason']
        emissions = int('[ccl-hazard-card:concurrency]' in allow_ctx) + int('[ccl-hazard-card:concurrency]' in deny_reason)
        self.assertEqual(emissions, 1, f'expected exactly 1 emission across parallel deny+allow, got allow={allow_ctx!r} deny={deny_reason!r}')

    def test_workspace_root_replacement_and_utf8_byte_budgets_hold(self):
        spec = importlib.util.spec_from_file_location('hazard_bounds_test', ROOT / 'hooks/hazard_cards.py')
        hz = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hz)

        # 1. If workspace root is replaced with a symlink/other dir between stat/realpath and open,
        # open_workspace_root rejects the swapped root and returns None.
        ws = self.root / 'ws-real'
        ws.mkdir()
        (ws / 'target.py').write_text('with session.begin():\n    pass\n', encoding='utf-8')
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        outside_path = Path(outside.name)
        (outside_path / 'target.py').write_text('asyncio.create_task(x())\n', encoding='utf-8')

        swapped_link = self.root / 'ws-swapped-link'
        swapped_link.symlink_to(outside_path)
        with patch.object(hz.os.path, 'realpath', return_value=str(swapped_link)):
            self.assertIsNone(hz.open_workspace_root(str(ws)))
            self.assertEqual(hz.read_contained_regular_target('target.py', str(ws)), '')
        with patch.object(hz.os.path, 'realpath', return_value=str(outside_path.resolve())):
            self.assertIsNone(hz.open_workspace_root(str(ws)))
            self.assertEqual(hz.read_contained_regular_target('target.py', str(ws)), '')

        # 1b. Real filesystem rename + symlink replacement at the lexical workspace path:
        # if `ws_live` is moved to `moved_ws` (preserving inode) and `ws_live` becomes a symlink
        # to `moved_ws` mid-lookup, open_workspace_root must reject the replacement symlink.
        ws_live = self.root / 'ws-live'
        ws_live.mkdir()
        (ws_live / 'target.py').write_text('with session.begin():\n    pass\n', encoding='utf-8')
        moved_ws = self.root / 'ws-moved-same-inode'
        real_realpath = hz.os.path.realpath

        def race_rename_and_symlink(target_arg):
            if Path(target_arg) == ws_live and not ws_live.is_symlink():
                ws_live.rename(moved_ws)
                ws_live.symlink_to(moved_ws)
            return real_realpath(target_arg)

        with patch.object(hz.os.path, 'realpath', side_effect=race_rename_and_symlink):
            self.assertIsNone(hz.open_workspace_root(str(ws_live)))
        self.assertTrue(ws_live.is_symlink())
        self.assertIsNone(hz.open_workspace_root(str(ws_live)))
        self.assertEqual(hz.read_contained_regular_target('target.py', str(ws_live)), '')

        # 2. Multibyte edit text, malformed UTF-8 disk bytes (0xFF -> U+FFFD 3B expansion),
        # join separators, and oversized JSON chunk strings stay strictly within UTF-8 scan bounds.
        multibyte = '中' * 20000  # 60,000 UTF-8 bytes
        extracted_mb = hz.extract_edit_text('Write', {'content': multibyte})
        self.assertLessEqual(len(extracted_mb.encode('utf-8')), hz.MAX_SCAN_BYTES)

        huge_chunks_str = '[' + ('"' + ('中' * 12000) + '",') * 2 + '"end"]'
        self.assertGreater(len(huge_chunks_str.encode('utf-8')), hz.MAX_SCAN_BYTES)
        with patch.object(hz.json, 'loads', side_effect=AssertionError('must not json.loads oversized chunk string')):
            extracted_huge = hz.extract_edit_text('MultiEdit', {'ReplacementChunks': huge_chunks_str})
        self.assertLessEqual(len(extracted_huge.encode('utf-8')), hz.MAX_SCAN_BYTES)

        # 3. Multiple target disk reads bound BOTH raw os.read bytes (<= MAX_SCAN_BYTES) AND final
        # decoded UTF-8 scanner input including separators (<= 2 * MAX_SCAN_BYTES = 65,536B).
        multi_ws = self.root / 'multi-ws'
        multi_ws.mkdir()
        f1 = multi_ws / 'a.go'
        f2 = multi_ws / 'b.go'
        f1.write_bytes(b'x' * (hz.MAX_SCAN_BYTES - 10))
        f2.write_bytes(b'y' * 4096)
        read_requests = []
        real_os_read = hz.os.read

        def spy_os_read(fd, n):
            read_requests.append(n)
            return real_os_read(fd, n)

        with patch.object(hz.os, 'read', side_effect=spy_os_read):
            hz.detect_hazards([str(f1), str(f2)], 'apply_patch', {}, str(multi_ws))
        self.assertEqual(read_requests, [hz.MAX_SCAN_BYTES - 10, 9])
        self.assertLessEqual(sum(read_requests), hz.MAX_SCAN_BYTES)

        malformed_ws = self.root / 'malformed-ws'
        malformed_ws.mkdir()
        bad_utf8 = malformed_ws / 'bad.py'
        bad_utf8.write_bytes(b'\xff' * hz.MAX_SCAN_BYTES)
        valid_mb_file = malformed_ws / 'mb.py'
        valid_mb_file.write_text('中' * 15000 + '\nasyncio.create_task(run())\n', encoding='utf-8')
        seen_combined = []
        real_spec_zero = hz.HAZARD_SPECS[0][1]

        class SearchSpy:
            def __init__(self, inner):
                self._inner = inner

            def search(self, text):
                seen_combined.append(text)
                return self._inner.search(text)

        patched_specs = ((hz.HAZARD_SPECS[0][0], SearchSpy(real_spec_zero), hz.HAZARD_SPECS[0][2]),) + hz.HAZARD_SPECS[1:]
        with patch.object(hz, 'HAZARD_SPECS', patched_specs):
            hz.detect_hazards([str(bad_utf8), str(valid_mb_file)], 'Write', {'content': multibyte}, str(malformed_ws))
        self.assertEqual(len(seen_combined), 1)
        self.assertLessEqual(len(seen_combined[0].encode('utf-8')), 2 * hz.MAX_SCAN_BYTES)

        ascii_full = malformed_ws / 'ascii_full.py'
        ascii_full.write_bytes(b'b' * hz.MAX_SCAN_BYTES)
        seen_combined.clear()
        with patch.object(hz, 'HAZARD_SPECS', patched_specs):
            hz.detect_hazards([str(ascii_full)], 'Write', {'content': 'a' * hz.MAX_SCAN_BYTES}, str(malformed_ws))
        self.assertEqual(len(seen_combined), 1)
        self.assertLessEqual(len(seen_combined[0].encode('utf-8')), 2 * hz.MAX_SCAN_BYTES)

        seen_combined.clear()
        with patch.object(hz, 'HAZARD_SPECS', patched_specs):
            hz.detect_hazards([str(bad_utf8), str(valid_mb_file)], 'apply_patch', {}, str(malformed_ws))
        self.assertEqual(len(seen_combined), 1)
        self.assertLessEqual(len(seen_combined[0].encode('utf-8')), hz.MAX_SCAN_BYTES)

    def test_ambient_claim_mode_never_skips_checkpoint_and_batch_commit_handles_mts_cts_cjs(self):
        # 1. Ambient CCL_HAZARD_CLAIM_MODE=commit_allow or CCL_DEFER_HAZARD_COMMIT=1 must never
        # bypass first-edit or delegation checkpoint enforcement.
        poisoned_env = dict(
            self.env,
            CCL_HAZARD_CLAIM_MODE='commit_allow',
            CCL_DEFER_HAZARD_COMMIT='1',
        )
        first_edit = subprocess.run(
            ['bash', str(ROOT / 'hooks/owner-dispatch-guard.sh')],
            input=json.dumps(self.payload(
                'Write', session_id='poisoned-first-edit',
                tool_input={'file_path': str(self.root / 'client.mts'),
                            'content': 'export const run = () => Promise.all([a(), b()]);\n'},
            )),
            text=True, capture_output=True, env=poisoned_env, cwd=self.root, timeout=10,
        )
        self.assertEqual(first_edit.returncode, 0, first_edit.stderr)
        first_out = json.loads(first_edit.stdout or '{}')
        self.assertEqual(self.decision(first_out), 'deny', first_out)
        self.assertIn('ccl-skills:typescript-dev', first_out['hookSpecificOutput']['permissionDecisionReason'])
        self.assertIn('[ccl-hazard-card:concurrency]', first_out['hookSpecificOutput']['permissionDecisionReason'])

        # Native post-checkpoint edit (no CLI deferral flag) with both variables inherited
        # must still deliver its hazard micro-card rather than deferring into the void.
        second_native = subprocess.run(
            ['bash', str(ROOT / 'hooks/owner-dispatch-guard.sh')],
            input=json.dumps(self.payload(
                'Edit', session_id='poisoned-first-edit',
                tool_input={'file_path': str(self.root / 'client.mts'),
                            'new_string': 'await prisma.$transaction(async (tx) => {})'},
            )),
            text=True, capture_output=True, env=poisoned_env, cwd=self.root, timeout=10,
        )
        self.assertEqual(second_native.returncode, 0, second_native.stderr)
        second_out = json.loads(second_native.stdout or '{}')
        self.assertIsNone(self.decision(second_out))
        self.assertIn('[ccl-hazard-card:tx_money_auth]',
                      second_out.get('hookSpecificOutput', {}).get('additionalContext', ''),
                      'poisoned ambient deferral env must not suppress native post-checkpoint hazard card')

        deleg = subprocess.run(
            ['bash', str(ROOT / 'hooks/guard-delegation-owner.sh')],
            input=json.dumps(self.payload('spawn_agent', session_id='poisoned-deleg', tool_input={'prompt': 'task'})),
            text=True, capture_output=True, env=poisoned_env, cwd=self.root, timeout=10,
        )
        self.assertEqual(deleg.returncode, 0, deleg.stderr)
        self.assertEqual(self.decision(json.loads(deleg.stdout or '{}')), 'deny')

        # 2. Dedicated --scan-hazards-batch + --claim-hazards-tags CLIs:
        # Phase 1 (--scan-hazards-batch) is 100% read-only (zero State/hazard-* creation before
        # host delivery), supports compact {"base": ..., "targets": [...]} envelopes beyond 64
        # targets without duplicating snippets, and Phase 2 (--claim-hazards-tags) atomically
        # claims hazard-<digest> via os.mkdir only after host delivery succeeds.
        seventy_targets = [str(self.root / f'pkg/plain_{idx}.ts') for idx in range(69)]
        late_go = self.root / 'pkg/late_70.go'
        late_go.parent.mkdir(parents=True, exist_ok=True)
        late_go.write_text('package pkg\nfunc bg() { go func() {}() }\n', encoding='utf-8')
        seventy_targets.append(str(late_go))
        base_batch_payload = self.payload(
            'Edit', session_id='batch-cli',
            tool_input={'file_path': seventy_targets[0],
                        'edit_snippet': '// ' + ('x' * 28000) + '\nawait prisma.$transaction(async (tx) => {})\n'},
        )
        compact_envelope = {
            'base': base_batch_payload,
            'targets': seventy_targets,
        }
        serialized_envelope = json.dumps(compact_envelope)
        self.assertLess(len(serialized_envelope.encode('utf-8')), 48 * 1024)

        pre_attempt_scan = subprocess.run(
            ['python3', str(ROOT / 'hooks/skill-loading.py'), '--scan-hazards-batch'],
            input=serialized_envelope, text=True, capture_output=True,
            env=self.env, cwd=self.root, timeout=10,
        )
        self.assertEqual(pre_attempt_scan.returncode, 0, pre_attempt_scan.stderr)
        self.assertEqual(json.loads(pre_attempt_scan.stdout or '{}'), {})

        spent = self.run_hook(self.payload('Edit', session_id='batch-cli',
                                           tool_input={'file_path': str(self.root / 'init.mts'), 'new_string': 'export const v = 1;'}))
        self.assertEqual(self.decision(spent), 'deny')

        post_attempt_scan = subprocess.run(
            ['python3', str(ROOT / 'hooks/skill-loading.py'), '--scan-hazards-batch'],
            input=serialized_envelope, text=True, capture_output=True,
            env=self.env, cwd=self.root, timeout=10,
        )
        self.assertEqual(post_attempt_scan.returncode, 0, post_attempt_scan.stderr)
        scan_out = json.loads(post_attempt_scan.stdout or '{}')
        cards = scan_out.get('cards', [])
        tags = scan_out.get('tags', [])
        joined_cards = '\n\n'.join(cards)
        self.assertIn('[ccl-hazard-card:tx_money_auth]', joined_cards)
        self.assertIn('[ccl-hazard-card:concurrency]', joined_cards)
        self.assertEqual(tags, ['tx_money_auth', 'concurrency'])
        self.assertLessEqual(len(joined_cards.encode('utf-8')), 1200)
        # Phase 1 scan must leave zero hazard-* directories and zero pending-* files for this actor.
        spec_check = importlib.util.spec_from_file_location('sl_check', ROOT / 'hooks/skill-loading.py')
        sl_mod = importlib.util.module_from_spec(spec_check)
        spec_check.loader.exec_module(sl_mod)
        with patch.dict(os.environ, self.env):
            batch_key, _ = sl_mod.actor(base_batch_payload)
        batch_actor_dir = Path(self.env['TMPDIR']) / f'ccl-skill-loading-{os.getuid()}' / batch_key
        self.assertEqual(list(batch_actor_dir.glob('hazard-*')), [],
                         '--scan-hazards-batch must stay read-only with zero hazard-* claims before delivery')
        self.assertEqual(list(batch_actor_dir.glob('pending-*')), [],
                         '--scan-hazards-batch must never write intermediate journal files')

        # Simulate aborted host edit before Phase 2 (--claim-hazards-tags never called):
        # a subsequent edit in the same epoch still emits the unclaimed hazard cards.
        retry_after_abort = subprocess.run(
            ['python3', str(ROOT / 'hooks/skill-loading.py'), '--scan-hazards-batch'],
            input=serialized_envelope, text=True, capture_output=True,
            env=self.env, cwd=self.root, timeout=10,
        )
        self.assertEqual(json.loads(retry_after_abort.stdout or '{}').get('tags'),
                         ['tx_money_auth', 'concurrency'],
                         'aborted edit prior to --claim-hazards-tags must not burn hazard tags')

        # Phase 2 (--claim-hazards-tags) requires matching epoch, ignores unknown tag names,
        # and atomically claims valid tags once.
        scan_epoch = scan_out.get('epoch')
        self.assertIsInstance(scan_epoch, list)
        self.assertEqual(len(scan_epoch), 3)
        claim_proc = subprocess.run(
            ['python3', str(ROOT / 'hooks/skill-loading.py'), '--claim-hazards-tags'],
            input=json.dumps({'base': base_batch_payload, 'tags': ['forged_unknown_tag'] + tags, 'epoch': scan_epoch}),
            text=True, capture_output=True, env=self.env, cwd=self.root, timeout=10,
        )
        self.assertEqual(claim_proc.returncode, 0, claim_proc.stderr)
        claim_out = json.loads(claim_proc.stdout or '{}')
        self.assertEqual(claim_out.get('claimed_tags'), ['tx_money_auth', 'concurrency'])
        self.assertEqual(len(list(batch_actor_dir.glob('hazard-*'))), 2)

        repeat_claim = subprocess.run(
            ['python3', str(ROOT / 'hooks/skill-loading.py'), '--claim-hazards-tags'],
            input=json.dumps({'base': base_batch_payload, 'tags': tags, 'epoch': scan_epoch}),
            text=True, capture_output=True, env=self.env, cwd=self.root, timeout=10,
        )
        self.assertEqual(json.loads(repeat_claim.stdout or '{}'), {},
                         'duplicate --claim-hazards-tags in same epoch must return empty')
        repeat_scan = subprocess.run(
            ['python3', str(ROOT / 'hooks/skill-loading.py'), '--scan-hazards-batch'],
            input=serialized_envelope, text=True, capture_output=True,
            env=self.env, cwd=self.root, timeout=10,
        )
        self.assertEqual(json.loads(repeat_scan.stdout or '{}'), {})

    def test_phase1_scan_budget_caps_slow_shared_skill_paths_and_tmpdir_unset_writes_nothing(self):
        # 1. Real subprocess boundary for M15: scan_budget_sec caps slow shared_skill_paths
        # target preparation while preserving earlier matched cards assembled in memory.
        sub_f1 = self.root / 'sub_fast_prep.py'
        sub_md_hang = self.root / 'skills/slow/SKILL.md'
        sub_f3 = self.root / 'sub_late_prep.sql'
        sub_f1.write_text('redis_client.set(k, v, nx=True, ex=30)\n', encoding='utf-8')
        sub_md_hang.parent.mkdir(parents=True, exist_ok=True)
        sub_md_hang.write_text('# slow\n', encoding='utf-8')
        sub_f3.write_text('ALTER TABLE orders ADD COLUMN v INT;\n', encoding='utf-8')
        self.assertEqual(self.decision(self.run_hook(
            self.payload('Edit', session_id='sub-prep-budget',
                         tool_input={'file_path': str(self.root / 'seed_prep.py'), 'new_string': 'a = 1\n'})
        )), 'deny')
        prep_hang_code = (
            "import importlib.util, json, sys, time\n"
            f"spec = importlib.util.spec_from_file_location('sl', {str(ROOT / 'hooks/skill-loading.py')!r})\n"
            "sl = importlib.util.module_from_spec(spec); spec.loader.exec_module(sl)\n"
            "real_shared = sl.shared_skill_paths\n"
            "def hang_shared(paths, cwd):\n"
            "    if any(str(p).endswith('SKILL.md') for p in paths):\n"
            "        time.sleep(6.0)\n"
            "    return real_shared(paths, cwd)\n"
            "sl.shared_skill_paths = hang_shared\n"
            "sys.argv = ['skill-loading.py', '--scan-hazards-batch']\n"
            "sys.exit(sl.main())\n"
        )
        t0 = __import__('time').monotonic()
        try:
            prep_proc = subprocess.run(
                [__import__('sys').executable, '-c', prep_hang_code],
                input=json.dumps({
                    'base': self.payload('Edit', session_id='sub-prep-budget',
                                         tool_input={'file_path': str(sub_f1), 'new_string': 'x = 1\n'}),
                    'targets': [str(sub_f1), str(sub_md_hang), str(sub_f3)],
                    'scan_budget_sec': 0.25,
                }),
                text=True, capture_output=True, env=self.env, cwd=self.root, timeout=2.5,
            )
        except subprocess.TimeoutExpired:
            self.fail('M15: phase1 scan_budget_sec failed to cap slow shared_skill_paths within 2.5s')
        prep_elapsed = __import__('time').monotonic() - t0
        self.assertEqual(prep_proc.returncode, 0, prep_proc.stderr)
        self.assertLess(prep_elapsed, 2.0,
                        'whole-Phase-1 scan_budget_sec must preempt slow shared_skill_paths target preparation')
        prep_out = json.loads(prep_proc.stdout or '{}')
        self.assertEqual(prep_out.get('tags'), ['retry_idempotency'],
                         'whole-Phase-1 deadline must preserve earlier target tag while skipping stalled later targets')

        # 2. Fresh Python process with TMPDIR/TEMP/TMP unset & standard temp dirs unavailable:
        # falls back to writable cwd, seeds an eligible actor, returns its card on cold scan,
        # and triggers an unswallowable sentinel file + os._exit(97) if tempfile.gettempdir() runs.
        fallback_cwd = self.root / 'cwd-temp-fallback'
        fallback_cwd.mkdir()
        clean_env = {k: v for k, v in self.env.items() if k not in ('TMPDIR', 'TEMP', 'TMP')}
        sentinel_file = self.root / 'gettempdir-sentinel-hit'
        cwd_fallback_code = (
            "import importlib.util, json, os, pathlib, sys, tempfile\n"
            f"sentinel = pathlib.Path({str(sentinel_file)!r})\n"
            "def forbid_gettempdir():\n"
            "    sentinel.write_text('called')\n"
            "    os._exit(97)\n"
            "tempfile.gettempdir = forbid_gettempdir\n"
            "allowed_cwd = os.path.realpath(os.getcwd())\n"
            "real_access = os.access\n"
            "def allow_only_cwd(path, mode):\n"
            "    if os.path.realpath(str(path)) != allowed_cwd:\n"
            "        return False\n"
            "    return real_access(path, mode)\n"
            "os.access = allow_only_cwd\n"
            f"spec = importlib.util.spec_from_file_location('sl', {str(ROOT / 'hooks/skill-loading.py')!r})\n"
            "sl = importlib.util.module_from_spec(spec); spec.loader.exec_module(sl)\n"
            "mode = sys.argv[1]\n"
            "if mode == 'seed':\n"
            "    sys.argv = ['skill-loading.py']\n"
            "else:\n"
            "    sys.argv = ['skill-loading.py', mode]\n"
            "sys.exit(sl.main())\n"
        )
        fb_haz_py = fallback_cwd / 'fb_redis.py'
        fb_haz_py.write_text('redis_client.set(k, v, nx=True, ex=30)\n', encoding='utf-8')
        fb_seed_payload = self.payload(
            'Edit', session_id='fresh-unset-tmpdir', cwd=str(fallback_cwd),
            tool_input={'file_path': str(fallback_cwd / 'seed_plain.py'), 'new_string': 'x = 1\n'},
        )
        fb_base = self.payload(
            'Edit', session_id='fresh-unset-tmpdir', cwd=str(fallback_cwd),
            tool_input={'file_path': str(fb_haz_py), 'new_string': 'x = 1\n'},
        )
        seed_fb = subprocess.run(
            [__import__('sys').executable, '-c', cwd_fallback_code, 'seed'],
            input=json.dumps(fb_seed_payload), text=True, capture_output=True,
            env=clean_env, cwd=fallback_cwd, timeout=5.0,
        )
        self.assertEqual(seed_fb.returncode, 0, seed_fb.stderr)
        self.assertEqual(self.decision(json.loads(seed_fb.stdout)), 'deny')
        self.assertFalse(sentinel_file.exists(), 'seed write path must not call tempfile.gettempdir()')
        self.assertTrue((fallback_cwd / f'ccl-skill-loading-{os.getuid()}').is_dir())

        no_tmp_proc = subprocess.run(
            [__import__('sys').executable, '-c', cwd_fallback_code, '--scan-hazards-batch'],
            input=json.dumps({
                'base': fb_base,
                'targets': [str(fb_haz_py)],
                'scan_budget_sec': 0.5,
            }),
            text=True, capture_output=True, env=clean_env, cwd=fallback_cwd, timeout=5.0,
        )
        self.assertEqual(no_tmp_proc.returncode, 0, no_tmp_proc.stderr)
        self.assertFalse(sentinel_file.exists(), 'cold scan must never invoke tempfile.gettempdir()')
        no_tmp_out = json.loads(no_tmp_proc.stdout or '{}')
        self.assertEqual(no_tmp_out.get('tags'), ['retry_idempotency'],
                         'seeded cold scan in cwd fallback must return unclaimed hazard card')
        claim_fb = subprocess.run(
            [__import__('sys').executable, '-c', cwd_fallback_code, '--claim-hazards-tags'],
            input=json.dumps({'base': fb_base, 'tags': ['retry_idempotency'], 'epoch': no_tmp_out['epoch']}),
            text=True, capture_output=True, env=clean_env, cwd=fallback_cwd, timeout=5.0,
        )
        self.assertEqual(claim_fb.returncode, 0, claim_fb.stderr)
        self.assertEqual(json.loads(claim_fb.stdout).get('claimed_tags'), ['retry_idempotency'])

    def test_whole_phase1_itimer_deadline_and_concurrent_tag_claim_race(self):
        # 1. Barrier-synchronized concurrent Phase 2 (--claim-hazards-tags) race:
        # synchronize two subprocesses immediately before State.claim_hazard so both contend at os.mkdir.
        race_go = self.root / 'race_worker.go'
        race_go.write_text('package w\nfunc f() { go func() {}() }\n', encoding='utf-8')
        self.assertEqual(self.decision(self.run_hook(
            self.payload('Edit', session_id='claim-race',
                         tool_input={'file_path': str(self.root / 'seed_r.go'), 'new_string': 'package w\n'})
        )), 'deny')
        race_base = self.payload('Edit', session_id='claim-race',
                                 tool_input={'file_path': str(race_go), 'new_string': 'x := 1\n'})
        race_scan = subprocess.run(
            ['python3', str(ROOT / 'hooks/skill-loading.py'), '--scan-hazards-batch'],
            input=json.dumps({'base': race_base, 'targets': [str(race_go)]}),
            text=True, capture_output=True, env=self.env, cwd=self.root, timeout=10,
        )
        race_epoch = json.loads(race_scan.stdout)['epoch']
        barrier_dir = self.root / 'claim-barrier'
        barrier_dir.mkdir()
        contend_worker_code = (
            "import importlib.util, os, pathlib, sys, time\n"
            f"bdir = pathlib.Path({str(barrier_dir)!r})\n"
            "wid = sys.argv[1]\n"
            f"spec = importlib.util.spec_from_file_location('sl', {str(ROOT / 'hooks/skill-loading.py')!r})\n"
            "sl = importlib.util.module_from_spec(spec); spec.loader.exec_module(sl)\n"
            "real_mkdir = sl.os.mkdir\n"
            "def synced_mkdir(name, *a, **kw):\n"
            "    if isinstance(name, str) and name.startswith('hazard-'):\n"
            "        (bdir / wid).write_text('1')\n"
            "        deadline = time.monotonic() + 5.0\n"
            "        while len(list(bdir.iterdir())) < 2:\n"
            "            if time.monotonic() >= deadline:\n"
            "                sys.stderr.write('barrier rendezvous missed\\n')\n"
            "                os._exit(98)\n"
            "            time.sleep(0.001)\n"
            "    return real_mkdir(name, *a, **kw)\n"
            "sl.os.mkdir = synced_mkdir\n"
            "sys.argv = ['skill-loading.py', '--claim-hazards-tags']\n"
            "sys.exit(sl.main())\n"
        )
        claim_payload = json.dumps({'base': race_base, 'tags': ['concurrency'], 'epoch': race_epoch})
        p1 = subprocess.Popen(
            [__import__('sys').executable, '-c', contend_worker_code, 'w1'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, env=self.env, cwd=self.root,
        )
        p2 = subprocess.Popen(
            [__import__('sys').executable, '-c', contend_worker_code, 'w2'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, env=self.env, cwd=self.root,
        )
        try:
            with __import__('concurrent.futures').futures.ThreadPoolExecutor(max_workers=2) as pool:
                f1 = pool.submit(p1.communicate, claim_payload, 10)
                f2 = pool.submit(p2.communicate, claim_payload, 10)
                out1, err1 = f1.result(timeout=12)
                out2, err2 = f2.result(timeout=12)
        finally:
            for proc in (p1, p2):
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
        self.assertEqual(p1.returncode, 0, err1)
        self.assertEqual(p2.returncode, 0, err2)
        wins = [json.loads(o) for o in (out1, out2) if o.strip()]
        self.assertEqual(len(wins), 1, f'expected exactly 1 atomic os.mkdir claim winner under contention, got {wins}')
        self.assertEqual(wins[0].get('claimed_tags'), ['concurrency'])

        # 2. Per-tag OSError (e.g. ENOSPC on tag 2) preserves earlier tag 1 winner, and delayed
        # callback across an epoch advance rejects the stale scan epoch without polluting the new epoch.
        sl_spec = importlib.util.spec_from_file_location('sl_enospc', ROOT / 'hooks/skill-loading.py')
        sl_mod = importlib.util.module_from_spec(sl_spec)
        sl_spec.loader.exec_module(sl_mod)
        real_mkdir = sl_mod.os.mkdir
        mkdir_calls = []

        def enospc_second_hazard(name, *a, **kw):
            if isinstance(name, str) and name.startswith('hazard-'):
                mkdir_calls.append(name)
                if len(mkdir_calls) == 2:
                    raise OSError(28, 'No space left on device')
            return real_mkdir(name, *a, **kw)

        with patch.dict(os.environ, self.env), patch.object(sl_mod.os, 'mkdir', side_effect=enospc_second_hazard):
            partial_res = sl_mod.claim_allow_hazards_tags({
                'base': race_base,
                'tags': ['tx_money_auth', 'retry_idempotency'],
                'epoch': race_epoch,
            })
        self.assertEqual(partial_res.get('claimed_tags'), ['tx_money_auth'],
                         'ENOSPC on later tag must preserve earlier won card instead of returning empty')

        # Advance claim-race to a new epoch and spend its implementation attempt; stale race_epoch must fail.
        self.append({'type': 'compacted', 'payload': {'message': 'epoch-advance'}})
        self.assertEqual(self.decision(self.run_hook(
            self.payload('Edit', session_id='claim-race',
                         tool_input={'file_path': str(self.root / 'seed_r2.go'), 'new_string': 'package w\n'})
        )), 'deny')
        stale_epoch_claim = subprocess.run(
            ['python3', str(ROOT / 'hooks/skill-loading.py'), '--claim-hazards-tags'],
            input=json.dumps({'base': race_base, 'tags': ['contract_schema'], 'epoch': race_epoch}),
            text=True, capture_output=True, env=self.env, cwd=self.root, timeout=10,
        )
        self.assertEqual(json.loads(stale_epoch_claim.stdout or '{}'), {},
                         'delayed --claim-hazards-tags from prior epoch must not reserve tags in newer epoch')
        fresh_new_epoch = self.run_hook(self.payload(
            'Edit', session_id='claim-race',
            tool_input={'file_path': str(self.root / 'migrations/009.sql'),
                        'new_string': 'ALTER TABLE t ADD COLUMN c INT;\n'},
        ))
        self.assertIn('[ccl-hazard-card:contract_schema]',
                      fresh_new_epoch.get('hookSpecificOutput', {}).get('additionalContext', ''))

        # 3. Real subprocess boundary for M19 + single-State-handle invariant:
        # ITIMER_REAL wraps helper init + single State(create=False) + incremental in-memory card
        # packing, so alarm expiry on target 2 returns target 1's card from memory WITHOUT reopening State.
        sub_f1 = self.root / 'sub_fast.py'
        sub_f3 = self.root / 'sub_late.sql'
        sub_f1.write_text('redis_client.set(k, v, nx=True, ex=30)\n', encoding='utf-8')
        sub_f3.write_text('ALTER TABLE orders ADD COLUMN v INT;\n', encoding='utf-8')
        self.assertEqual(self.decision(self.run_hook(
            self.payload('Edit', session_id='sub-itimer',
                         tool_input={'file_path': str(self.root / 'seed_it.py'), 'new_string': 'a = 1\n'})
        )), 'deny')
        detect_hang_code = (
            "import importlib.util, json, sys, time\n"
            f"spec = importlib.util.spec_from_file_location('sl', {str(ROOT / 'hooks/skill-loading.py')!r})\n"
            "sl = importlib.util.module_from_spec(spec); spec.loader.exec_module(sl)\n"
            "real_state = sl.State\n"
            "state_opens = []\n"
            "def count_state(*a, **kw):\n"
            "    state_opens.append(1)\n"
            "    if len(state_opens) > 1:\n"
            "        raise AssertionError('scan_allow_hazards_batch reopened State after alarm')\n"
            "    return real_state(*a, **kw)\n"
            "sl.State = count_state\n"
            "hz = sl.hazard_helper(); real_det = hz.detect_hazards\n"
            "def hang_second(paths, *a):\n"
            "    if any(str(p).endswith('sub_late.sql') for p in paths):\n"
            "        time.sleep(6.0)\n"
            "    return real_det(paths, *a)\n"
            "hz.detect_hazards = hang_second\n"
            "sl.hazard_helper = lambda: hz\n"
            "sys.argv = ['skill-loading.py', '--scan-hazards-batch']\n"
            "sys.exit(sl.main())\n"
        )
        t1 = __import__('time').monotonic()
        try:
            det_proc = subprocess.run(
                [__import__('sys').executable, '-c', detect_hang_code],
                input=json.dumps({
                    'base': self.payload('Edit', session_id='sub-itimer',
                                         tool_input={'file_path': str(sub_f1), 'new_string': 'x = 1\n'}),
                    'targets': [str(sub_f1), str(sub_f3)],
                    'scan_budget_sec': 0.25,
                }),
                text=True, capture_output=True, env=self.env, cwd=self.root, timeout=2.5,
            )
        except subprocess.TimeoutExpired:
            self.fail('M19: ITIMER_REAL failed to preempt blocking detect_hazards and return assembled in-memory card')
        det_elapsed = __import__('time').monotonic() - t1
        self.assertEqual(det_proc.returncode, 0, det_proc.stderr)
        self.assertLess(det_elapsed, 2.0, 'ITIMER_REAL must preempt blocking detect_hazards before host timeout')
        det_out = json.loads(det_proc.stdout or '{}')
        self.assertEqual(det_out.get('tags'), ['retry_idempotency'])
        self.assertEqual(len(det_out.get('items', [])), 1)

        followup_late = self.run_hook(self.payload(
            'Edit', session_id='sub-itimer',
            tool_input={'file_path': str(sub_f3), 'new_string': 'ALTER TABLE orders ADD COLUMN v2 INT;\n'},
        ))
        self.assertIn('[ccl-hazard-card:contract_schema]',
                      followup_late.get('hookSpecificOutput', {}).get('additionalContext', ''),
                      'unseen later target skipped by scan deadline must remain unclaimed for retry')

        # 4. Upgrade compatibility verification:
        # (a) Supported landing base origin/main (888c43ea) never wrote pending-delivery-*.json journals;
        # (b) An existing actor directory carrying an inert journal-and-claim pair from an unpushed WIP
        #     draft stays readable, delivers remaining unclaimed hazard classes, and re-delivers cleanly
        #     after compaction advances the epoch.
        rev_probe = subprocess.run(
            ['git', 'rev-parse', '--verify', '--quiet', '888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9^{commit}'],
            cwd=ROOT, capture_output=True, text=True,
        )
        if rev_probe.returncode == 0:
            base_sl = subprocess.check_output(
                ['git', 'show', '888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9:hooks/skill-loading.py'],
                cwd=ROOT, text=True,
            )
            self.assertNotIn('pending-delivery', base_sl)
            self.assertNotIn('pending-hazard-delivery', base_sl)

        upg_payload = self.payload(
            'Write', session_id='upgrade-pair',
            tool_input={'file_path': str(self.root / 'upg.go'),
                        'content': 'package u\nfunc f() { go func() {}() }\n'},
        )
        self.assertEqual(self.decision(self.run_hook(upg_payload)), 'deny')
        with patch.dict(os.environ, self.env):
            upg_key, _ = sl_mod.actor(upg_payload)
        upg_actor_dir = Path(self.env['TMPDIR']) / f'ccl-skill-loading-{os.getuid()}' / upg_key
        (upg_actor_dir / 'pending-delivery-legacy.json').write_text('{"cards":["stale"]}\n', encoding='utf-8')
        self.assertTrue((upg_actor_dir / 'pending-delivery-legacy.json').is_file())
        self.assertEqual(len(list(upg_actor_dir.glob('hazard-*'))), 1,
                         'upgrade fixture must hold both legacy journal and existing claim before scanning')
        upg_scan = subprocess.run(
            ['python3', str(ROOT / 'hooks/skill-loading.py'), '--scan-hazards-batch'],
            input=json.dumps({
                'base': self.payload('Edit', session_id='upgrade-pair',
                                     tool_input={'file_path': str(self.root / 'upg.go'),
                                                 'new_string': 'err := db.Transaction(func(tx *gorm.DB) error { return nil })\n'}),
                'targets': [str(self.root / 'upg.go')],
            }),
            text=True, capture_output=True, env=self.env, cwd=self.root, timeout=10,
        )
        self.assertEqual(json.loads(upg_scan.stdout).get('tags'), ['tx_money_auth'])

        # 5. Wire-epoch 64-bit integer (> Number.MAX_SAFE_INTEGER) round-trip & create=False Phase 2:
        big_dev = 9007199254740995
        big_ino = 9007199254740993  # 2^53 + 1 (rounds to ...992 if parsed as IEEE-754 float!)
        big_info = SimpleNamespace(st_dev=big_dev, st_ino=big_ino, st_size=self.log.stat().st_size)
        big_seed = self.payload(
            'Edit', session_id='big-inode-64',
            tool_input={'file_path': str(self.root / 'big_seed.go'), 'new_string': 'package p\n'},
        )
        big_base = self.payload(
            'Edit', session_id='big-inode-64',
            tool_input={'file_path': str(self.root / 'big.go'),
                        'new_string': 'err := db.Transaction(func(tx *gorm.DB) error { return nil })\n'},
        )
        with patch.dict(os.environ, self.env), patch.object(sl_mod, 'regular_info', return_value=big_info):
            self.assertEqual(self.decision(sl_mod.handle(big_seed, {}, defer_allow_hazards=True)), 'deny')
            big_scan = sl_mod.scan_allow_hazards_batch({'base': big_base, 'targets': [str(self.root / 'big.go')]})
            self.assertEqual(big_scan['epoch'][1:], [str(big_dev), str(big_ino)])
            rounded_bad = [big_scan['epoch'][0], str(big_dev), str(big_ino - 1)]
            self.assertEqual(sl_mod.claim_allow_hazards_tags({
                'base': big_base, 'tags': ['tx_money_auth'], 'epoch': rounded_bad,
            }), {}, 'IEEE-754 rounded inode must be rejected')
            big_claim = sl_mod.claim_allow_hazards_tags({
                'base': big_base, 'tags': ['tx_money_auth'], 'epoch': big_scan['epoch'],
            })
            self.assertEqual(big_claim.get('claimed_tags'), ['tx_money_auth'])
            big_key, _ = sl_mod.actor(big_base)
            big_actor_dir = Path(self.env['TMPDIR']) / f'ccl-skill-loading-{os.getuid()}' / big_key
            shutil.rmtree(big_actor_dir)
            self.assertEqual(sl_mod.claim_allow_hazards_tags({
                'base': big_base, 'tags': ['concurrency'], 'epoch': big_scan['epoch'],
            }), {})
            self.assertFalse(big_actor_dir.exists(),
                             'Phase 2 State(create=False) must not recreate vanished actor directory')

        upg_next = self.run_hook(self.payload(
            'Edit', session_id='upgrade-pair',
            tool_input={'file_path': str(self.root / 'upg.go'),
                        'new_string': 'err := db.Transaction(func(tx *gorm.DB) error { return nil })\n'},
        ))
        self.assertIn('[ccl-hazard-card:tx_money_auth]',
                      upg_next.get('hookSpecificOutput', {}).get('additionalContext', ''))
        self.append({'type': 'compacted', 'payload': {'message': 'post-upgrade-compact'}})
        upg_rearmed = self.run_hook(upg_payload)
        self.assertEqual(self.decision(upg_rearmed), 'deny')
        self.assertIn('[ccl-hazard-card:concurrency]',
                      upg_rearmed['hookSpecificOutput']['permissionDecisionReason'])


if __name__ == '__main__':
    unittest.main()
