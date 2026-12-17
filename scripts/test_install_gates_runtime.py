#!/usr/bin/env python3
"""Verify the installed owner-dispatch dependency closure on disposable repos."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HOST_INPUT_FILES = ('host-input.py', 'host_input_paths.py', 'host_input_prose.py', 'host_input_records.py')


class VendoredLintTests(unittest.TestCase):
    """Vendored Python lands in product repos, whose linters then check it.

    Ruff's default rule set (E4, E7, E9, F) is the common product baseline. E731 (a
    lambda bound to a name) is checked here without ruff so CI catches it too; the full
    default set runs when ruff is installed.
    """

    def test_no_assigned_lambda(self):
        import ast
        for name in HOST_INPUT_FILES:
            tree = ast.parse((ROOT / 'hooks' / name).read_text(), name)
            for node in ast.walk(tree):
                if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Lambda):
                    self.fail(f'hooks/{name}:{node.lineno}: E731 lambda assigned to a name')

    def test_ruff_default_rules(self):
        ruff = shutil.which('ruff')
        if not ruff:
            self.skipTest('ruff not installed; test_no_assigned_lambda covers E731')
        result = subprocess.run([ruff, 'check', '--no-cache', '--isolated', '--select', 'E4,E7,E9,F',
                                 *(str(ROOT / 'hooks' / name) for name in HOST_INPUT_FILES)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class InstalledRuntimeTests(unittest.TestCase):
    def test_installed_normalizer_and_contract(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            source, target = root / 'source', root / 'target'
            for relative in ('scripts/install-gates.sh',
                             'scripts/owner-dispatch/owner-dispatch.sh',
                             *(f'hooks/{name}' for name in HOST_INPUT_FILES)):
                destination = source / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, destination)
            # A baseline run uses the original installer against the same source
            # assets and assertions, isolating the distribution-list defect.
            if os.environ.get('BASELINE_INSTALL_GATES') == '1':
                original = subprocess.check_output(
                    ['git', 'show', 'HEAD:scripts/install-gates.sh'], cwd=ROOT)
                (source / 'scripts/install-gates.sh').write_bytes(original)
            env = dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null',
                       GIT_CONFIG_SYSTEM='/dev/null')
            for key in ('GIT_DIR', 'GIT_COMMON_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE'):
                env.pop(key, None)
            subprocess.run(['git', 'init', '-q', '-b', 'dev', str(target)],
                           env=env, check=True, capture_output=True)
            result = subprocess.run(['bash', str(source / 'scripts/install-gates.sh'),
                                     str(target), '--gates', 'owner-dispatch',
                                     '--ci-platform', 'none'], env=env,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            helper = target / 'hooks/host-input.py'
            self.assertTrue(helper.is_file(), 'installed owner engine is missing its normalizer')
            for name in HOST_INPUT_FILES:
                with self.subTest(runtime=name):
                    self.assertEqual((target / 'hooks' / name).read_bytes(),
                                     (ROOT / 'hooks' / name).read_bytes())
            self.assertIn('install-gates:machinery', (target / 'hooks/AGENTS.md').read_text())
            parsed = subprocess.run(['python3', str(helper), 'paths'], input=json.dumps({
                'cwd': str(target), 'tool_name': 'apply_patch', 'tool_input': {
                    'command': '*** Begin Patch\n*** Delete File: file.py\n*** End Patch'}}),
                text=True, capture_output=True, check=True)
            self.assertEqual(json.loads(parsed.stdout), {
                'paths': [str(target / 'file.py')], 'malformed_patch': False})

    def test_first_install_preserves_existing_siblings(self):
        for name in HOST_INPUT_FILES[1:]:
            with self.subTest(module=name), tempfile.TemporaryDirectory() as temporary:
                target = self._repo(temporary)
                sibling = target / 'hooks' / name
                sibling.parent.mkdir()
                sibling.write_text('# product-owned helper\n')
                result = self._run_installer(target, '--gates', 'owner-dispatch', '--ci-platform', 'none')
                self.assertEqual(sibling.read_text(), '# product-owned helper\n')
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(f'hooks/{name}', result.stderr)
                self.assertFalse((target / '.owner-dispatch.json').exists())
                self.assertFalse((target / 'scripts/owner-dispatch/owner-dispatch.sh').exists())
                self.assertFalse((target / 'hooks/host-input.py').exists())

    def test_copied_split_entrypoint_does_not_claim_sibling_ownership(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = self._repo(temporary)
            entrypoint = target / 'hooks/host-input.py'
            entrypoint.parent.mkdir()
            shutil.copyfile(ROOT / 'hooks/host-input.py', entrypoint)
            sibling = entrypoint.with_name('host_input_paths.py')
            sibling.write_text('# still product-owned\n')
            result = self._run_installer(target, '--gates', 'owner-dispatch', '--ci-platform', 'none')
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn('hooks/host_input_paths.py', result.stderr)
            self.assertEqual(sibling.read_text(), '# still product-owned\n')
            self.assertFalse((target / '.owner-dispatch.json').exists())

    def test_receipt_must_match_in_full(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = self._repo(temporary)
            hooks = target / 'hooks'
            hooks.mkdir()
            receipt = hooks / '.ccl-host-input-vendored'
            unrelated = 'Product note\ninstall-gates:host-input\n'
            receipt.write_text(unrelated)
            sibling = hooks / 'host_input_paths.py'
            sibling.write_text('# product-owned helper\n')
            result = self._run_installer(target, '--gates', 'owner-dispatch', '--ci-platform', 'none')
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn(receipt.name, result.stderr)
            self.assertEqual(receipt.read_text(), unrelated)
            self.assertEqual(sibling.read_text(), '# product-owned helper\n')
            self.assertFalse((target / '.owner-dispatch.json').exists())

    def test_previously_vendored_sibling_refreshes_without_scaffolding(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = self._repo(temporary)
            args = ('--gates', 'owner-dispatch', '--ci-platform', 'none', '--no-scaffold')
            first = self._run_installer(target, *args)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertFalse((target / 'hooks/AGENTS.md').exists())
            sibling = target / 'hooks/host_input_paths.py'
            sibling.write_text('# prior vendored revision\n')
            refreshed = self._run_installer(target, *args)
            self.assertEqual(refreshed.returncode, 0, refreshed.stderr)
            self.assertEqual(sibling.read_bytes(), (ROOT / 'hooks' / sibling.name).read_bytes())

    # owner-dispatch is in-session only: a committed per-change map made parallel merge
    # requests conflict, so the installer emits no CI job and no map key for it.
    @staticmethod
    def _env():
        env = dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_SYSTEM='/dev/null')
        for key in ('GIT_DIR', 'GIT_COMMON_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE'):
            env.pop(key, None)
        return env

    def _repo(self, root):
        target = Path(root).resolve() / 'target'
        subprocess.run(['git', 'init', '-q', '-b', 'dev', str(target)],
                       env=self._env(), check=True, capture_output=True)
        return target

    def _run_installer(self, target, *args):
        return subprocess.run(['bash', str(ROOT / 'scripts/install-gates.sh'), str(target), *args],
                              env=self._env(), capture_output=True, text=True)

    def _install(self, target, *args):
        result = self._run_installer(target, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((target / 'scripts/owner-dispatch/owner-dispatch.sh').is_file())
        self.assertTrue((target / 'hooks/host-input.py').is_file())
        self.assertNotIn('ci_artifact', json.loads((target / '.owner-dispatch.json').read_text()))
        return result

    def test_full_install_has_no_owner_dispatch_job(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = self._repo(temporary)
            self._install(target)
            text = (target / 'ci/agent-gates.gitlab-ci.yml').read_text()
            self.assertIn('\nagent-contract-coverage:\n', text)
            self.assertIn('\ncontrol-plane:\n', text)
            self.assertNotIn('\nowner-dispatch:\n', text)
            self.assertNotIn('owner-dispatch.sh ci', text)

    def test_owner_dispatch_alone_writes_no_ci_fragment(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = self._repo(temporary)
            result = self._install(target, '--gates', 'owner-dispatch')
            self.assertFalse((target / 'ci/agent-gates.gitlab-ci.yml').exists())
            self.assertNotIn('include: { local: ci/agent-gates', result.stdout)

    def test_warns_on_a_kept_owner_dispatch_ci_job(self):
        # An edited fragment is left untouched, so a job calling the removed subcommand
        # would fail on every run against the refreshed engine.
        with tempfile.TemporaryDirectory() as temporary:
            target = self._repo(temporary)
            (target / 'ci').mkdir()
            (target / 'ci/agent-gates.gitlab-ci.yml').write_text(
                'owner-dispatch:\n  script:\n    - bash scripts/owner-dispatch/owner-dispatch.sh ci --base x\n')
            result = self._install(target)
            self.assertIn("ci/agent-gates.gitlab-ci.yml still runs 'owner-dispatch.sh ci'",
                          result.stderr)

    def test_warns_on_a_kept_job_in_a_nested_included_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = self._repo(temporary)
            (target / '.gitlab/ci').mkdir(parents=True)
            (target / '.gitlab/ci/gates.yml').write_text(
                'owner-dispatch:\n  script:\n    - bash scripts/owner-dispatch/owner-dispatch.sh ci --base x\n')
            result = self._install(target)
            self.assertIn(".gitlab/ci/gates.yml still runs 'owner-dispatch.sh ci'", result.stderr)

    def test_warns_on_quoted_and_spaced_spellings_of_the_job(self):
        spellings = {
            'quoted.yml': 'bash "scripts/owner-dispatch/owner-dispatch.sh" ci --base x',
            'spaced.yml': 'bash scripts/owner-dispatch/owner-dispatch.sh   ci --base x',
            'terminated.yml': 'bash scripts/owner-dispatch/owner-dispatch.sh ci; echo done',
        }
        with tempfile.TemporaryDirectory() as temporary:
            target = self._repo(temporary)
            (target / 'ci').mkdir()
            for name, command in spellings.items():
                (target / 'ci' / name).write_text(f'owner-dispatch:\n  script:\n    - {command}\n')
            result = self._install(target)
            for name in spellings:
                self.assertIn(f"ci/{name} still runs 'owner-dispatch.sh ci'", result.stderr)

    def test_no_warning_for_other_owner_dispatch_subcommands(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = self._repo(temporary)
            (target / 'ci').mkdir()
            (target / 'ci/status.yml').write_text(
                'probe:\n  script:\n    - bash scripts/owner-dispatch/owner-dispatch.sh status\n'
                '    - bash scripts/owner-dispatch/owner-dispatch.sh ci-report\n')
            result = self._install(target)
            self.assertNotIn('still runs', result.stderr)

    def test_no_stale_job_warning_on_a_clean_target(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = self._install(self._repo(temporary))
            self.assertNotIn('still runs', result.stderr)

if __name__ == '__main__':
    unittest.main()
