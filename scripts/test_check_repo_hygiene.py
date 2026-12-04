#!/usr/bin/env python3
"""Unit and integration tests for scripts/check-repo-hygiene.py."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("check-repo-hygiene.py")
REPO_ROOT = SCRIPT.resolve().parent.parent

SPEC = importlib.util.spec_from_file_location("check_repo_hygiene", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def _git_env() -> dict[str, str]:
    env = MODULE._clean_git_env()
    return env


def _make_git_repo(sandbox: Path, files: dict[str, str | bytes]) -> Path:
    root = sandbox / "repo"
    root.mkdir(parents=True, exist_ok=True)
    env = _git_env()
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], env=env, check=True)
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "-A"], env=env, check=True)
    return root


GIT_ENV_HELPER = "skills/code-review/scripts/git_env.py"


def _canonical_git_env_helper(
    extra_routing: tuple[str, ...] = (),
    omit_config: tuple[str, ...] = (),
    duplicate_routing: tuple[str, ...] = (),
    prefixes: tuple[str, ...] | None = None,
    unscrubbed: str | None = None,
) -> str:
    routing = tuple(sorted(MODULE.REQUIRED_GIT_ROUTING_KEYS)) + extra_routing + duplicate_routing
    config = tuple(k for k in sorted(MODULE.REQUIRED_GIT_CONFIG_KEYS) if k not in omit_config)
    prefixes = MODULE.REQUIRED_GIT_PREFIXES if prefixes is None else prefixes
    checks = [
        "k in GIT_REPOSITORY_ROUTING_ENV",
        "k in GIT_CONFIG_ROUTING_ENV",
        "k.startswith(GIT_CONFIG_ROUTING_ENV_PREFIXES)",
    ]
    checks = [c for c in checks if unscrubbed is None or unscrubbed not in c]
    return (
        f"GIT_REPOSITORY_ROUTING_ENV = {routing!r}\n"
        f"GIT_CONFIG_ROUTING_ENV = {config!r}\n"
        f"GIT_CONFIG_ROUTING_ENV_PREFIXES = {prefixes!r}\n"
        "def scrub_git_env(base_env=None, *, isolate_config=False, strip_trace=False):\n"
        "    d = dict(base_env or {})\n"
        "    for k in tuple(d):\n"
        f"        if {' or '.join(checks)}:\n"
        "            d.pop(k, None)\n"
        "    return d\n"
    )


def _delegating_target(func_name: str, body: str = "return _git_env.scrub_git_env(base_env)") -> str:
    return (
        "import importlib.util\n"
        "_git_env = None\n"
        f"def {func_name}(base_env=None):\n"
        f"    {body}\n"
    )


IDENTITY_HELPER = "skills/code-review/scripts/reviewer_identity.py"
_IDENTITY_LOAD = 'IDENTITY_PATH = Path(__file__).with_name("reviewer_identity.py")\n'
_IDENTITY_SHELL = (
    "#!/usr/bin/env bash\n"
    'IDENTITY="$SCRIPT_DIR/reviewer_identity.py"\n'
    'IMPL_CANON="$(python3 -I "$IDENTITY" family "$IMPL_FAMILY")"\n'
    'case "$MODE" in\n  review|challenge) ;;\nesac\n'
)


def _canonical_identity_helper(*, drop: str | None = None) -> str:
    parts = {
        "FAMILIES": 'FAMILIES = frozenset({"claude", "codex", "kimi", "gemini"})\n',
        "ALIASES": 'ALIASES = {"anthropic": "claude", "openai": "codex", "moonshot": "kimi"}\n',
        "family": "def family(value):\n    return value\n",
        "reviewer_family": "def reviewer_family(client, model):\n    return model\n",
        "packet_word": "def packet_word(family):\n    return family\n",
    }
    return "".join(text for name, text in parts.items() if name != drop)


def _minimal_clean_repo_files() -> dict[str, str | bytes]:
    files: dict[str, str | bytes] = {
        GIT_ENV_HELPER: _canonical_git_env_helper(),
        **{rel: _delegating_target(func) for rel, func in MODULE.GIT_ENV_TARGETS},
        "scripts/_repo_text.py": (
            "def display(text: str) -> str:\n"
            "    escaped = text.replace('\\\\', '\\\\\\\\')\n"
            "    return ''.join(ch if ch.isprintable() else repr(ch)[1:-1] for ch in escaped)\n"
        ),
        "scripts/check-markdown-links.py": "from _repo_text import display\n",
        "scripts/check-public-sanitization.py": "from _repo_text import display\n",
        "scripts/check-repo-hygiene.py": "from _repo_text import display\n",
        "scripts/check-spec-references.py": "from _repo_text import display\n",
        "Makefile": (
            "test: test-repo-gates test-regressions-fast\n"
            "test-repo-gates:\n"
            "\tbash scripts/run-parallel-suites.sh --label repo_gates scripts/test_alpha.py hooks/test_beta.sh\n"
            "\tpython3 -m unittest eval.test_gamma\n"
            "\tbash skills/code-review/scripts/test_review_gate_abort_leak.sh\n"
            "test-regressions-fast:\n"
            "\tbash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --fast\n"
            "test-verify-sandbox:\n"
            "\tbash scripts/verify-sandbox/test.sh\n"
        ),
        ".github/workflows/ci.yml": (
            "name: CI\n"
            "jobs:\n"
            "  repository-gates:\n"
            "    steps:\n"
            "      - run: python3 scripts/test_ci_only.py\n"
            "      - run: make test-repo-gates\n"
            "  npm-packages:\n"
            "    steps:\n"
            "      - working-directory: packages/ccl-skills-npm\n"
            "        run: npm test\n"
            "      - working-directory: packages/ccl-skills-npm\n"
            "        run: npm run test:pack\n"
        ),
        "skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh": (
            "#!/usr/bin/env bash\n"
            "fast_tests=(\n"
            "  test_reg_one.sh\n"
            ")\n"
            "heavy_tests=(\n"
            "  test_reg_two.sh\n"
            ")\n"
        ),
        "skills/skill-extraction-workflow/scripts/test_reg_one.sh": "#!/usr/bin/env bash\nexit 0\n",
        "skills/skill-extraction-workflow/scripts/test_reg_two.sh": "#!/usr/bin/env bash\nexit 0\n",
        "packages/ccl-skills-npm/package.json": json.dumps(
            {
                "name": "@ccoalm/ccl-skills",
                "scripts": {
                    "test": "node scripts/test-build-modes.mjs && node --test test/*.test.mjs",
                    "test:pack": "node --test scripts/check-pack-suite.mjs",
                },
            }
        ),
        "packages/ccl-skills-npm/scripts/test-build-modes.mjs": "export {};\n",
        "packages/ccl-skills-npm/scripts/check-pack-suite.mjs": "export {};\n",
        "packages/ccl-skills-npm/test/unit.test.mjs": "export {};\n",
        "scripts/test_alpha.py": "assert True\n",
        "scripts/test_ci_only.py": "assert True\n",
        "hooks/test_beta.sh": "#!/usr/bin/env bash\nexit 0\n",
        "eval/test_gamma.py": "assert True\n",
        "scripts/verify-sandbox/test.sh": "#!/usr/bin/env bash\nexit 0\n",
        "skills/code-review/scripts/test_review_gate_abort_leak.sh": (
            "#!/usr/bin/env bash\npython3 skills/code-review/scripts/test_abort_leak_readiness.py\n"
        ),
        "skills/code-review/scripts/test_abort_leak_readiness.py": "assert True\n",
    }
    files[IDENTITY_HELPER] = _canonical_identity_helper()
    for rel in MODULE.IDENTITY_CALLERS:
        loader = rel in MODULE.IDENTITY_LOADERS
        judge = rel in MODULE.IDENTITY_JUDGES
        files[rel] = (
            files.get(rel, "")
            + (_IDENTITY_LOAD if loader else "")
            + ("def normalize_family(v):\n    return identity.packet_word(identity.family(v))\n" if judge else "")
        )
    for rel in MODULE.IDENTITY_SHELL_CALLERS:
        files[rel] = _IDENTITY_SHELL
    return files


# Each target loads in its own isolated interpreter (`-I`: no cwd or user site on
# sys.path) under a polluted environment, so the check also proves the target
# finds its scrub code by file path from its real location.
_SCRUB_DRIVER = r"""
import importlib.util, json, os, sys
path, func_name, mode = sys.argv[1:4]
spec = importlib.util.spec_from_file_location("scrub_target", path)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
func = getattr(module, func_name)
if mode == "base_env":
    result = func({"GIT_DIR": "/base", "GIT_CONFIG_KEY_9": "k", "BASE_ONLY": "1"})
else:
    result = func()
print(json.dumps(result, sort_keys=True))
"""
_TRACE_KEYS = ("GIT_TRACE", "GIT_TRACE_PACKET", "GIT_TRACE2_EVENT")
# Not a trace variable: strip_trace removes only GIT_TRACE, GIT_TRACE_* and GIT_TRACE2*.
_TRACE_LOOKALIKE = "GIT_TRACEX"
# Per caller: (isolates global/system config, strips GIT_TRACE*, takes base_env).
_SCRUB_OPTIONS = {
    "scripts/select-affected-tests.py": (False, True, True),
    "skills/code-review/scripts/review_gate.py": (True, False, False),
    "skills/code-review/scripts/review_diff.py": (False, False, True),
    "skills/code-review/scripts/review_diff_clients.py": (False, False, True),
    "skills/skill-extraction-workflow/scripts/check_review_evidence_present.py": (False, False, False),
    "skills/skill-extraction-workflow/scripts/check_evidence_claims.py": (False, False, False),
    "skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py": (False, False, False),
}


def _polluted_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    for key in (*MODULE.REQUIRED_GIT_ROUTING_KEYS, *MODULE.REQUIRED_GIT_CONFIG_KEYS):
        env[key] = "/polluted"
    for prefix in MODULE.REQUIRED_GIT_PREFIXES:
        env[f"{prefix}0"] = "polluted"
    for key in _TRACE_KEYS:
        env[key] = "1"
    env[_TRACE_LOOKALIKE] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"  # not routing: every caller keeps it
    env["SCRUB_KEEP"] = "kept"
    return env


# Modules a target loads by path at import time; the sandbox copies them too.
_SIBLINGS = {
    "skills/code-review/scripts/review_diff.py": (
        "review_diff_clients.py",
        "review_diff_acp.py",
        "review_diff_orca.py",
        "reviewer_identity.py",
        "review_receipt.py",
    ),
    "skills/code-review/scripts/review_diff_clients.py": ("review_diff_acp.py", "reviewer_identity.py"),
    "skills/code-review/scripts/review_gate.py": (
        "review_gate_egress.py",
        "review_gate_packet.py",
        "review_gate_clients.py",
        "review_gate_process.py",
        "reviewer_identity.py",
    ),
}
# An extra key only the sandbox copy of the helper lists: a target strips it
# only if it really scrubs through the git_env.py at its expected path.
_SENTINEL_KEY = "GIT_SCRUB_SENTINEL"


def _sandbox_layout(sandbox: Path, rel: str, helper: bytes | None) -> Path:
    copy = sandbox / rel
    copy.parent.mkdir(parents=True, exist_ok=True)
    copy.write_bytes((REPO_ROOT / rel).read_bytes())
    for name in _SIBLINGS.get(rel, ()):
        (copy.parent / name).write_bytes((REPO_ROOT / rel).with_name(name).read_bytes())
    if helper is not None:
        target = sandbox / GIT_ENV_HELPER
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(helper)
    return copy


def _sentinel_helper() -> bytes:
    source = (REPO_ROOT / GIT_ENV_HELPER).read_text(encoding="utf-8")
    anchor = 'GIT_REPOSITORY_ROUTING_ENV = (\n'
    assert source.count(anchor) == 1
    return source.replace(anchor, f'{anchor}    "{_SENTINEL_KEY}",\n').encode()


def _run_scrub(rel: str, func_name: str, mode: str, sandbox: Path) -> dict[str, str]:
    copy = _sandbox_layout(sandbox, rel, _sentinel_helper())
    env = _polluted_env()
    env[_SENTINEL_KEY] = "polluted"
    proc = subprocess.run(
        [sys.executable, "-I", "-c", _SCRUB_DRIVER, str(copy), func_name, mode],
        capture_output=True,
        text=True,
        env=env,
        cwd=sandbox,
        timeout=60,
    )
    if proc.returncode != 0:
        raise AssertionError(f"{rel}:{func_name} failed: {proc.stderr}")
    return json.loads(proc.stdout)


class GitEnvScrubBehaviorTest(unittest.TestCase):
    """Every GIT_ENV_TARGETS caller strips all routing keys and keeps its own options."""

    def test_option_table_covers_every_target(self) -> None:
        self.assertEqual(set(_SCRUB_OPTIONS), {rel for rel, _ in MODULE.GIT_ENV_TARGETS})

    def test_every_target_strips_routing_and_keeps_its_options(self) -> None:
        required = MODULE.REQUIRED_GIT_ROUTING_KEYS | MODULE.REQUIRED_GIT_CONFIG_KEYS
        isolation = {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        for rel, func_name in MODULE.GIT_ENV_TARGETS:
            isolates, strips_trace, _ = _SCRUB_OPTIONS[rel]
            with self.subTest(target=rel):
                sandbox = Path(self.enterContext(tempfile.TemporaryDirectory()))
                result = _run_scrub(rel, func_name, "environ", sandbox)
                self.assertNotIn(_SENTINEL_KEY, result)
                # Loading by path must not write bytecode into the installed tree.
                self.assertEqual(list(sandbox.rglob("__pycache__/git_env*")), [])
                self.assertEqual(result.get("SCRUB_KEEP"), "kept")
                self.assertEqual(result.get(_TRACE_LOOKALIKE), "1")
                self.assertEqual(result.get("GIT_TERMINAL_PROMPT"), "0")
                leaked = sorted(
                    k
                    for k in result
                    if (k in required and k not in isolation)
                    or k.startswith(MODULE.REQUIRED_GIT_PREFIXES)
                )
                self.assertEqual(leaked, [])
                for key, value in isolation.items():
                    if isolates:
                        self.assertEqual(result.get(key), value, key)
                    else:
                        self.assertNotIn(key, result)
                for key in _TRACE_KEYS:
                    if strips_trace:
                        self.assertNotIn(key, result)
                    else:
                        self.assertEqual(result.get(key), "1", key)

    def test_broken_helper_is_an_error_never_a_verdict(self) -> None:
        # Exit 1 means findings for review_diff.py and the extraction gates, so a
        # partial or broken install must exit 2; review_gate.py reports it as a
        # structured result. review_diff_clients.py is a library with no entry
        # point; review_diff.py reports its load failure.
        helpers = {"missing": None, "empty": b"", "fifo": "fifo"}
        for rel, _ in MODULE.GIT_ENV_TARGETS:
            if rel.endswith("review_diff_clients.py"):
                continue
            for label, helper in helpers.items():
                with self.subTest(target=rel, helper=label):
                    sandbox = Path(self.enterContext(tempfile.TemporaryDirectory()))
                    copy = _sandbox_layout(sandbox, rel, helper if isinstance(helper, bytes) else None)
                    if helper == "fifo":
                        (sandbox / GIT_ENV_HELPER).parent.mkdir(parents=True, exist_ok=True)
                        os.mkfifo(sandbox / GIT_ENV_HELPER)
                    proc = subprocess.run(
                        [sys.executable, "-I", str(copy)],
                        capture_output=True,
                        text=True,
                        env=_polluted_env(),
                        cwd=sandbox,
                        timeout=60,
                    )
                    self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                    self.assertIn("git_env.py", proc.stdout + proc.stderr)
                    if rel.endswith("review_gate.py"):
                        self.assertEqual(json.loads(proc.stdout)["reason_code"], "local_tool_failure")

    def test_helper_path_from_a_flat_copy_fails_inside_the_guard(self) -> None:
        # A file directly under the filesystem root has too few parents to name
        # the helper; deriving that path must still end in exit 2, not exit 1.
        flat = [rel for rel, _ in MODULE.GIT_ENV_TARGETS if not rel.startswith("skills/code-review/")]
        driver = (
            "import sys\n"
            "src = open(sys.argv[1], 'rb').read()\n"
            "code = compile(src, '/flat.py', 'exec')\n"
            "try:\n"
            "    exec(code, {'__file__': '/flat.py', '__name__': 'flat'})\n"
            "except SystemExit as exc:\n"
            "    print('exit', exc.code)\n"
        )
        for rel in flat:
            with self.subTest(target=rel):
                proc = subprocess.run(
                    [sys.executable, "-I", "-c", driver, str(REPO_ROOT / rel)],
                    capture_output=True,
                    text=True,
                    env=_polluted_env(),
                    cwd=tempfile.gettempdir(),
                    timeout=60,
                )
                self.assertEqual(proc.stdout.strip(), "exit 2", proc.stdout + proc.stderr)
                self.assertIn("git_env.py", proc.stderr)

    def test_base_env_callers_scrub_only_the_given_mapping(self) -> None:
        for rel, func_name in MODULE.GIT_ENV_TARGETS:
            if not _SCRUB_OPTIONS[rel][2]:
                continue
            with self.subTest(target=rel):
                sandbox = Path(self.enterContext(tempfile.TemporaryDirectory()))
                self.assertEqual(_run_scrub(rel, func_name, "base_env", sandbox), {"BASE_ONLY": "1"})


class RepoHygieneTest(unittest.TestCase):
    def test_current_worktree_satisfies_hygiene_gate(self) -> None:
        self.assertIn(
            ("skills/code-review/scripts/review_diff.py", "git_environment"),
            MODULE.GIT_ENV_TARGETS,
        )
        self.assertIn(
            ("skills/code-review/scripts/review_diff_clients.py", "git_environment"),
            MODULE.GIT_ENV_TARGETS,
        )
        self.assertIn(
            ("skills/skill-extraction-workflow/scripts/check_review_evidence_present.py", "git_environment"),
            MODULE.GIT_ENV_TARGETS,
        )
        self.assertIn(
            ("skills/skill-extraction-workflow/scripts/check_evidence_claims.py", "git_environment"),
            MODULE.GIT_ENV_TARGETS,
        )
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), str(REPO_ROOT)],
            capture_output=True,
            text=True,
            env=_git_env(),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("repo_hygiene_ok", proc.stdout)

        # Also verify tracked_paths() honors safe.directory when global git config is /dev/null
        sandbox = Path(self.enterContext(tempfile.TemporaryDirectory()))
        root = _make_git_repo(sandbox, {"scripts/ok.py": "x = 1\n"})
        shim_dir = sandbox / "git-shim"
        shim_dir.mkdir()
        real_git = subprocess.check_output(["sh", "-c", "command -v git"], text=True).strip()
        shim = shim_dir / "git"
        shim.write_text(
            "#!/usr/bin/env python3\n"
            "import os, subprocess, sys\n"
            f"root = {str(root.resolve())!r}\n"
            "args = sys.argv[1:]\n"
            "if 'ls-files' in args:\n"
            "    ok = any(\n"
            "        args[i] == '-c' and i + 1 < len(args) and args[i + 1] in (f'safe.directory={root}', 'safe.directory=*')\n"
            "        for i in range(len(args))\n"
            "    )\n"
            "    if not ok:\n"
            "        sys.stderr.write(f\"fatal: detected dubious ownership in repository at '{root}'\\n\")\n"
            "        raise SystemExit(128)\n"
            f"raise SystemExit(subprocess.call([{real_git!r}, *args]))\n",
            encoding="utf-8",
        )
        shim.chmod(0o755)
        old_path = os.environ.get("PATH", "")
        os.environ["PATH"] = f"{shim_dir}:{old_path}"
        try:
            self.assertEqual(MODULE.tracked_paths(root.resolve()), ["scripts/ok.py"])
        finally:
            os.environ["PATH"] = old_path

    def test_minimal_fixture_satisfies_checks_and_spares_exempt_surfaces(self) -> None:
        sandbox = Path(self.enterContext(tempfile.TemporaryDirectory()))
        files = _minimal_clean_repo_files()
        # Spare cases: JSON fixture named test_*, specs/ test script, and pinned MANIFEST-sealed eval/evidence .py with \A
        sealed_py = b'"""legacy \\A escape in sealed archive"""\nx = 1\n'
        sealed_sha = hashlib.sha256(sealed_py).hexdigest()
        files["hooks/test_fixture.expected.json"] = '{"ok": true}\n'
        files["specs/001-demo/evidence/test_red_probe.py"] = 's = "\\e"\n'
        files["eval/evidence/archive-1/recompute.py"] = sealed_py
        files["eval/evidence/archive-1/test_helper.sh"] = "#!/usr/bin/env bash\n"
        files["eval/evidence/archive-1/MANIFEST.json"] = json.dumps(
            {"files_sha256": {"recompute.py": sealed_sha}}
        )
        root = _make_git_repo(sandbox, files)
        tracked = set(MODULE.tracked_paths(root))
        self.assertEqual(MODULE.check_git_env_parity(root), [])
        self.assertEqual(MODULE.check_display_sharing(root), [])
        self.assertEqual(MODULE.check_reviewer_identity_delegation(root), [])
        self.assertEqual(MODULE.check_test_registration(root, tracked), [])
        self.assertEqual(
            MODULE.check_python_warnings(
                root,
                tracked,
                sealed_archives={
                    "eval/evidence/archive-1/recompute.py": (
                        "eval/evidence/archive-1/MANIFEST.json",
                        sealed_sha,
                    )
                },
            ),
            [],
        )

    def _parity_findings(self, **overrides: str | None) -> list[str]:
        sandbox = Path(self.enterContext(tempfile.TemporaryDirectory()))
        files = _minimal_clean_repo_files()
        for rel, content in overrides.items():
            if content is None:
                files.pop(rel)
            else:
                files[rel] = content
        return MODULE.check_git_env_parity(_make_git_repo(sandbox, files))

    def test_git_env_helper_must_hold_the_complete_key_set(self) -> None:
        cases = {
            "missing helper": (None, "git-env-missing-helper"),
            "missing config key": (
                _canonical_git_env_helper(omit_config=("GIT_TEMPLATE_DIR",)),
                "git-env-missing-config-keys: skills/code-review/scripts/git_env.py: GIT_TEMPLATE_DIR",
            ),
            "extra routing key": (
                _canonical_git_env_helper(extra_routing=("GIT_CUSTOM_EXTRA",)),
                "git-env-extra-keys: skills/code-review/scripts/git_env.py: GIT_CUSTOM_EXTRA",
            ),
            "duplicate key": (
                _canonical_git_env_helper(duplicate_routing=("GIT_DIR",)),
                "git-env-duplicate-entry: skills/code-review/scripts/git_env.py: GIT_REPOSITORY_ROUTING_ENV",
            ),
            "prefix mismatch": (
                _canonical_git_env_helper(prefixes=("GIT_CONFIG_KEY_",)),
                "git-env-prefix-mismatch: skills/code-review/scripts/git_env.py",
            ),
            "unscrubbed tuple": (
                _canonical_git_env_helper(unscrubbed="k in GIT_CONFIG_ROUTING_ENV"),
                "git-env-unscrubbed-constant: skills/code-review/scripts/git_env.py:scrub_git_env ignores GIT_CONFIG_ROUTING_ENV",
            ),
        }
        for label, (content, expected) in cases.items():
            with self.subTest(case=label):
                findings = self._parity_findings(**{GIT_ENV_HELPER: content})
                self.assertIn(expected, "\n".join(findings))

    def test_git_env_symlinked_helper_is_rejected(self) -> None:
        sandbox = Path(self.enterContext(tempfile.TemporaryDirectory()))
        files = _minimal_clean_repo_files()
        files["vendor/git_env.py"] = files.pop(GIT_ENV_HELPER)
        root = _make_git_repo(sandbox, files)
        (root / GIT_ENV_HELPER).symlink_to(root / "vendor/git_env.py")
        self.assertIn("git-env-missing-helper", "\n".join(MODULE.check_git_env_parity(root)))

    def test_git_env_targets_must_delegate_without_local_copies(self) -> None:
        review_gate = "skills/code-review/scripts/review_gate.py"
        cases = {
            "local routing tuple": (
                "GIT_REPOSITORY_ROUTING_ENV = ('GIT_DIR',)\n" + _delegating_target("git_environment"),
                f"git-env-local-copy: {review_gate}: GIT_REPOSITORY_ROUTING_ENV",
            ),
            "local prefix tuple": (
                "GIT_CONFIG_ROUTING_ENV_PREFIXES = ('GIT_CONFIG_KEY_',)\n" + _delegating_target("git_environment"),
                f"git-env-local-copy: {review_gate}: GIT_CONFIG_ROUTING_ENV_PREFIXES",
            ),
            "local scrub_git_env": (
                "def scrub_git_env(base_env=None, **_):\n    return dict(base_env or {})\n"
                + _delegating_target("git_environment", "return scrub_git_env(base_env)"),
                f"git-env-local-copy: {review_gate}: scrub_git_env",
            ),
            "not delegated": (
                _delegating_target("git_environment", "return dict(base_env or {})"),
                f"git-env-not-delegated: {review_gate}:git_environment",
            ),
            "discarded result": (
                _delegating_target(
                    "git_environment", "_git_env.scrub_git_env(base_env)\n    return dict(base_env or {})"
                ),
                f"git-env-not-delegated: {review_gate}:git_environment",
            ),
            "extra early return": (
                _delegating_target(
                    "git_environment",
                    "if base_env:\n        return dict(base_env)\n    return _git_env.scrub_git_env(base_env)",
                ),
                f"git-env-not-delegated: {review_gate}:git_environment",
            ),
            "module alias": (
                "scrub_git_env = None\n" + _delegating_target("git_environment"),
                f"git-env-local-copy: {review_gate}: scrub_git_env",
            ),
            "import by name": (
                "import git_env as _git_env\n" + _delegating_target("git_environment"),
                f"git-env-import-by-name: {review_gate}",
            ),
            "missing function": (
                _delegating_target("other_name"),
                f"git-env-missing-function: {review_gate}: git_environment",
            ),
            "unparsable": ("def broken(:\n", f"git-env-parse-error: {review_gate}"),
            "missing target": (None, f"git-env-missing-target: {review_gate}"),
        }
        for label, (content, expected) in cases.items():
            with self.subTest(case=label):
                findings = self._parity_findings(**{review_gate: content})
                self.assertIn(expected, "\n".join(findings))

    def _identity_findings(self, **overrides: str | None) -> str:
        sandbox = Path(self.enterContext(tempfile.TemporaryDirectory()))
        files = _minimal_clean_repo_files()
        for rel, content in overrides.items():
            if content is None:
                files.pop(rel)
            else:
                files[rel] = content
        return "\n".join(MODULE.check_reviewer_identity_delegation(_make_git_repo(sandbox, files)))

    def test_reviewer_identity_has_one_owner(self) -> None:
        orca = "skills/code-review/scripts/review_diff_orca.py"
        clients = "skills/code-review/scripts/review_diff_clients.py"
        codex = "skills/code-review/scripts/codex_review.sh"
        cases = {
            "helper missing": ({IDENTITY_HELPER: None}, f"identity-missing-helper: {IDENTITY_HELPER}"),
            "helper without a name": (
                {IDENTITY_HELPER: _canonical_identity_helper(drop="packet_word")},
                f"identity-helper-missing-name: {IDENTITY_HELPER}: packet_word",
            ),
            "local family table": (
                {orca: 'FIXED_FAMILY = {"claude": "claude"}\n'},
                f"identity-local-table: {orca}: FIXED_FAMILY",
            ),
            "annotated local table": (
                {clients: _IDENTITY_LOAD + 'MODEL_FAMILY_WORDS: tuple = (("gpt", "codex"),)\n'},
                f"identity-local-table: {clients}: MODEL_FAMILY_WORDS",
            ),
            "import by name": (
                {clients: _IDENTITY_LOAD + "import reviewer_identity\n"},
                f"identity-import-by-name: {clients}",
            ),
            "loader that never loads it": (
                {clients: "def model_family(m):\n    return None\n"},
                f"identity-not-loaded: {clients}",
            ),
            "caller missing": ({orca: None}, f"identity-missing-target: {orca}"),
            "unparsable caller": ({orca: "def broken(:\n"}, f"identity-parse-error: {orca}"),
            "shell family case table": (
                {codex: _IDENTITY_SHELL + 'case "$X" in\n  anthropic|claude) C=claude ;;\nesac\n'},
                f"identity-shell-table: {codex}:8",
            ),
            "shell that never calls it": (
                {codex: "#!/usr/bin/env bash\nFAMILY=openai\n"},
                f"identity-not-loaded: {codex}",
            ),
            "shell that names it but never runs it": (
                {codex: '#!/usr/bin/env bash\nIDENTITY="$SCRIPT_DIR/reviewer_identity.py"\n# "$IDENTITY" family x\n'},
                f"identity-not-called: {codex}",
            ),
            "quoted shell family case table": (
                {codex: _IDENTITY_SHELL + 'case "$X" in\n  "anthropic"|\'claude\') C=claude ;;\nesac\n'},
                f"identity-shell-table: {codex}:8",
            ),
            "shell family table in separate arms": (
                {codex: _IDENTITY_SHELL + 'case "$X" in\n  anthropic) C=claude ;;\n  claude) C=claude ;;\nesac\n'},
                f"identity-shell-table: {codex}:8",
            ),
            "separate arms closed by a commented esac": (
                {codex: _IDENTITY_SHELL + 'case "$X" in # map\n  anthropic) C=claude ;;\n  claude) C=claude ;;\nesac # done\n'},
                f"identity-shell-table: {codex}:8",
            ),
            "separate arms around a nested case": (
                {codex: _IDENTITY_SHELL + 'case "$X" in\n  anthropic) C=claude ;;\n  other)\n    case "$Y" in\n'
                        '      z) ;;\n    esac ;;\n  claude) C=claude ;;\nesac\n'},
                f"identity-shell-table: {codex}:8",
            ),
            "separate arms never closed": (
                {codex: _IDENTITY_SHELL + 'case "$X" in\n  anthropic) C=claude ;;\n  claude) C=claude ;;\n'},
                f"identity-shell-table: {codex}:8",
            ),
            "loader that names it but never calls it": (
                {clients: _IDENTITY_LOAD + "def model_family(m):\n    return None\n"},
                f"identity-not-called: {clients}",
            ),
            "function-level family table": (
                {orca: _IDENTITY_LOAD + 'def classify(m):\n    MODEL_FAMILIES = {"gpt": "codex"}\n'
                       '    return identity.family(MODEL_FAMILIES.get(m))\n'},
                f"identity-local-table: {orca}: MODEL_FAMILIES",
            ),
        }
        for label, (overrides, expected) in cases.items():
            with self.subTest(case=label):
                self.assertIn(expected, self._identity_findings(**overrides))

    def test_reviewer_identity_spares_unrelated_names(self) -> None:
        orca = "skills/code-review/scripts/review_diff_orca.py"
        codex = "skills/code-review/scripts/codex_review.sh"
        # Client-to-agent tables, a scalar marker named after a family, and case
        # arms over modes or one family word are not family tables.
        self.assertEqual(self._identity_findings(**{
            orca: 'AGENTS = {"claude": "claude", "gemini": "antigravity"}\nRUNTIME_FAMILY = "runtime"\n'
                  'FAMILY_FIELDS = ("implementer_family", "reviewer_family")\n'
                  'def family_of(x):\n    return identity.family(x)\n',
            codex: _IDENTITY_SHELL + 'case "$C" in\n  claude) ;;\n  kimi|other) ;;\nesac\n'
                   'case "$A" in # one\n  anthropic) ;;\nesac # one\ncase "$B" in # two\n  claude) ;;\nesac\n',
        }), "")

    def test_display_sharing_catches_inline_duplicate_and_missing_import(self) -> None:
        self.assertIn("scripts/check-repo-hygiene.py", MODULE.DISPLAY_CALLERS)
        sandbox = Path(self.enterContext(tempfile.TemporaryDirectory()))
        files = _minimal_clean_repo_files()
        files["scripts/check-markdown-links.py"] = "def display(x):\n    return x\n"
        files["scripts/check-repo-hygiene.py"] = "def display(x):\n    return x\n"
        root = _make_git_repo(sandbox, files)
        findings = MODULE.check_display_sharing(root)
        joined = "\n".join(findings)
        self.assertIn("display-inline-duplicate: scripts/check-markdown-links.py", joined)
        self.assertIn("display-missing-shared-import: scripts/check-markdown-links.py", joined)
        self.assertIn("display-inline-duplicate: scripts/check-repo-hygiene.py", joined)
        self.assertIn("display-missing-shared-import: scripts/check-repo-hygiene.py", joined)

    def test_registration_catches_orphan_tests_dead_makefile_targets_and_stale_delegates(self) -> None:
        sandbox = Path(self.enterContext(tempfile.TemporaryDirectory()))
        files = _minimal_clean_repo_files()
        files["Makefile"] = (
            str(files["Makefile"]).replace(
                "test-repo-gates:\n",
                (
                    "test-repo-gates:\n"
                    "\techo scripts/test_echo_only.py && ls scripts/test_echo_only.py && test -f scripts/test_echo_only.py\n"
                    "\tpython3 scripts/select-affected-tests.py scripts/test_arg_only.py\n"
                    "\tbash skills/code-review/scripts/test_review_gate_abort_leak.sh --exclude hooks/test_arg_only.sh\n"
                ),
            )
            + "dead-target:\n\tpython3 scripts/test_in_dead_target.py\n"
        )
        files[".github/workflows/ci.yml"] = (
            str(files[".github/workflows/ci.yml"])
            + "      - working-directory: packages/ccl-skills-npm\n"
            + "        run: python3 scripts/test_wd_relative.py\n"
        )
        files["scripts/test_orphan.py"] = "assert True\n"
        files["scripts/test_wd_relative.py"] = "assert True\n"
        files["packages/ccl-skills-npm/scripts/test_wd_relative.py"] = "assert True\n"
        files["scripts/test_echo_only.py"] = "assert True\n"
        files["scripts/test_arg_only.py"] = "assert True\n"
        files["hooks/test_orphan.sh"] = "#!/usr/bin/env bash\n"
        files["hooks/test_arg_only.sh"] = "#!/usr/bin/env bash\n"
        files["packages/ccl-skills-npm/scripts/orphan.test.mjs"] = "export {};\n"
        files["scripts/test_in_dead_target.py"] = "assert True\n"
        # Break delegate reference in parent
        files["skills/code-review/scripts/test_review_gate_abort_leak.sh"] = "#!/usr/bin/env bash\necho no child\n"
        root = _make_git_repo(sandbox, files)
        tracked = set(MODULE.tracked_paths(root))
        findings = MODULE.check_test_registration(root, tracked)
        joined = "\n".join(findings)
        self.assertIn("unregistered-test-file: scripts/test_orphan.py", joined)
        self.assertIn("unregistered-test-file: scripts/test_wd_relative.py", joined)
        self.assertNotIn("unregistered-test-file: packages/ccl-skills-npm/scripts/test_wd_relative.py", joined)
        self.assertIn("unregistered-test-file: scripts/test_echo_only.py", joined)
        self.assertIn("unregistered-test-file: scripts/test_arg_only.py", joined)
        self.assertIn("unregistered-test-file: hooks/test_orphan.sh", joined)
        self.assertIn("unregistered-test-file: hooks/test_arg_only.sh", joined)
        self.assertIn("unregistered-test-file: packages/ccl-skills-npm/scripts/orphan.test.mjs", joined)
        self.assertIn("unregistered-test-file: scripts/test_in_dead_target.py", joined)
        self.assertIn("test-registration-unreferenced-delegate", joined)

        cap_findings = MODULE.check_test_registration(
            root,
            tracked,
            opt_in_suites={"a": "t1", "b": "t2", "c": "t3"},
        )
        self.assertTrue(any("test-registration-cap-exceeded" in f for f in cap_findings))

        # Multi-line YAML parse error and CR/control-char runner entry must stay single-line via display()
        (root / ".github/workflows/ci.yml").write_text("jobs:\n  broken: [\n", encoding="utf-8")
        (root / "skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh").write_bytes(
            b"#!/usr/bin/env bash\nfast_tests=(\n  test_bad\rname.sh\n)\nheavy_tests=(\n  test_reg_two.sh\n)\n"
        )
        escaped_findings = MODULE.check_test_registration(root, tracked)
        self.assertTrue(any("test-registration-ci-yaml-error:" in f for f in escaped_findings))
        self.assertTrue(any("test-registration-missing-runner-entry:" in f for f in escaped_findings))
        for item in escaped_findings:
            self.assertNotIn("\n", item)
            self.assertNotIn("\r", item)

    def test_python_warnings_catches_invalid_escape_and_tampered_manifest_archive(self) -> None:
        sandbox = Path(self.enterContext(tempfile.TemporaryDirectory()))
        files = _minimal_clean_repo_files()
        files["scripts/has_escape_warning.py"] = 'DOC = "bad \\e escape"\n'
        tampered_py = b'DOC = "bad \\A escape"\n'
        files["eval/evidence/tampered/recompute.py"] = tampered_py
        files["eval/evidence/tampered/MANIFEST.json"] = json.dumps(
            {"files_sha256": {"recompute.py": "0" * 64}}
        )
        # Author-created unapproved MANIFEST.json with matching sha256 must NOT bypass compilation!
        self_sealed_py = b'DOC = "self-sealed \\A escape"\n'
        self_sealed_sha = hashlib.sha256(self_sealed_py).hexdigest()
        files["eval/evidence/self-sealed/bad.py"] = self_sealed_py
        files["eval/evidence/self-sealed/MANIFEST.json"] = json.dumps(
            {"files_sha256": {"bad.py": self_sealed_sha}}
        )
        root = _make_git_repo(sandbox, files)
        tracked = set(MODULE.tracked_paths(root))
        findings = MODULE.check_python_warnings(
            root,
            tracked,
            sealed_archives={
                "eval/evidence/tampered/recompute.py": (
                    "eval/evidence/tampered/MANIFEST.json",
                    "0" * 64,
                )
            },
        )
        joined = "\n".join(findings)
        self.assertIn("scripts/has_escape_warning.py", joined)
        self.assertIn("eval/evidence/tampered/recompute.py", joined)
        self.assertIn("eval/evidence/self-sealed/bad.py", joined)


if __name__ == "__main__":
    unittest.main()
