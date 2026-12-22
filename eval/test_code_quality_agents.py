#!/usr/bin/env python3
"""Deterministic tests for eval/code-quality-agents.py, driven by fake `codex` and `opencode`
executables. No model is called."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

TOOL_PATH = Path(__file__).resolve().parent / "code-quality-agents.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("code_quality_agents", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TOOL = load_tool()
CONFINE = sys.modules["confined"]

FAKE = r'''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
name, argv, home = Path(sys.argv[0]).name, sys.argv[1:], Path(os.environ["HOME"])
if argv == ["--version"]:
    print("fake 1"); sys.exit(0)
with open(os.environ["FAKE_LOG"], "a") as log:
    log.write(json.dumps({"argv": argv, "home": str(home), "env": sorted(os.environ),
                          "key": os.environ.get("CODE_QUALITY_PROVIDER_KEY"),
                          "config": os.environ.get("OPENCODE_CONFIG_CONTENT")}) + "\n")
mode = os.environ.get("FAKE_MODE", "")
if name == "codex" and argv[0] == "plugin":
    (home / ".codex/plugin-installed").touch(); sys.exit(0)
Path("done.txt").write_text("done\n")
if name == "codex":
    routed = (home / ".codex/plugin-installed").exists() and mode != "unrouted"
    log = home / ".codex/sessions/2026/s.jsonl"
    log.parent.mkdir(parents=True)
    rows = [{"type": "turn_context", "payload": {"model": "other" if mode == "wrong_model" else argv[argv.index("-m") + 1]}}]
    if routed:
        rows.append({"type": "response_item", "payload": {"type": "message", "role": "developer",
                     "content": [{"type": "input_text", "text": "<ccl-skills-routing priority=\"high\">"}]}})
    log.write_text("\n".join(map(json.dumps, rows)))
    if mode == "hang":
        time.sleep(60)
    print(json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": "cat $S/{go-dev,review}/SKILL.md"}}))
    print(json.dumps({"type": "item.completed", "item": {"type": "command_execution", "exit_code": 1,
                      "command": "cat /x/skills/gone/SKILL.md " + os.environ["FAKE_LOOK"]}}))
    print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 100, "output_tokens": 7}}))
else:
    print(json.dumps({"type": "tool_use", "part": {"tool": "skill", "state": {"status": "completed", "input": {"id": "go-dev"}}}}))
    print(json.dumps({"type": "step_finish", "part": {"reason": "stop", "cost": 0.5, "tokens":
          {"input": 10, "output": 3, "reasoning": 4, "cache": {"read": 90}}}}))
    if mode == "error":
        print(json.dumps({"type": "error", "error": {"message": "no route"}})); sys.exit(1)
'''


FAKE_BWRAP = """#!/bin/sh
echo "$@" >> "$FAKE_LOG.bwrap"
while [ "$1" != -- ]; do [ "$1" = --chdir ] && cd "$2"; shift; done
shift
exec "$@"
"""


def bwrap_works():
    try:
        return subprocess.run(["bwrap", "--unshare-pid", "--ro-bind", "/", "/", "true"], capture_output=True).returncode == 0
    except OSError:
        return False


@unittest.skipUnless(bwrap_works(), "bubblewrap cannot run here")
class ConfinementTests(unittest.TestCase):
    def test_a_run_sees_itself_and_its_login_but_not_its_neighbours(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve() / "home"
            mine, other, login = home / "out/runs/1", home / "out/runs/2", home / ".agent/auth.json"
            for path in (mine / "a.txt", mine / "plugin/eval/code-quality-tasks/t.json", other / "answer.txt", login, home / "repo/task.json"):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("x")
            script = (f"cat a.txt {login}; echo new > made.txt; echo; find {home} -type f | sort; "
                      f"echo gone > {login} || echo read-only")
            with mock.patch.dict(os.environ, {"HOME": str(home)}):
                command = TOOL.confined(["sh", "-c", script], mine, mine, {login: login})
                done = subprocess.run(command, capture_output=True, text=True, timeout=30)
            self.assertEqual(done.stdout.split(), ["xx", str(login), str(mine / "a.txt"), str(mine / "made.txt"),
                                                   "read-only"], done.stderr)
            self.assertEqual((mine / "made.txt").read_text(), "new\n")


    def test_it_does_not_stand_in_for_claude(self):
        with tempfile.TemporaryDirectory() as tmp:
            claude = Path(tmp) / "claude"
            claude.write_text("#!/bin/sh\necho started\n")
            claude.chmod(0o755)
            env = dict(os.environ, PATH=f"{tmp}{os.pathsep}{os.environ['PATH']}", GIT_CEILING_DIRECTORIES=tmp)
            for args in (["--version"], ["-p", "x"]):
                done = subprocess.run([sys.executable, CONFINE.__file__, *args], cwd=tmp, env=env,
                                      capture_output=True, text=True, timeout=30)
                self.assertEqual((done.returncode, done.stdout), (2, ""), done.stderr)

    def test_hidden_tests_run_where_the_agents_code_sees_only_its_own_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            secret, world = Path(tmp).resolve() / "secret.txt", Path(tmp).resolve() / "s/world"
            secret.write_text("x")
            (world / "app").mkdir(parents=True)
            run = (f'[ ! -e {secret} ] && [ ! -e {world} ] && [ ! -e {Path(__file__).resolve()} ] && [ -f hidden.txt ] '
                   '&& [ "$HOME" != %s ] && touch "$HOME/a" "$GOCACHE/a" && echo done' % Path.home())
            task = {"hidden_files": {"hidden.txt": ["x"]}, "checks": [
                {"id": "c", "kind": "hidden_test", "cwd": "app", "run": run, "expect": "^done$"}]}
            open_, confined = (TOOL.paired.grade(task, world, {}, [], wrapper)["c"]["result"]
                               for wrapper in ((), TOOL.TEST_WRAPPER))
            self.assertEqual((open_, confined), ("fail", "pass"))


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.home, self.out, self.log = self.tmp / "operator", self.tmp / "out", self.tmp / "log"
        (self.tmp / "bin").mkdir()
        for name in ("codex", "opencode"):
            (self.tmp / "bin" / name).write_text(FAKE)
            (self.tmp / "bin" / name).chmod(0o755)
        (self.tmp / "bin/bwrap").write_text(FAKE_BWRAP)
        (self.tmp / "bin/bwrap").chmod(0o755)
        for path, text in {".codex/auth.json": "{}", ".local/share/opencode/auth.json": json.dumps({
                               "stored": {"type": "api", "key": "stored-key"},
                               "anthropic": {"type": "api", "key": "claude-key"},
                               "signed-in": {"type": "oauth", "access": "a", "refresh": "r"}}),
                           ".config/opencode/opencode.json": json.dumps({"plugin": ["mine"], "provider": {
                               "p": {"options": {"apiKey": "secret-key"}},
                               "from-env": {"options": {"apiKey": "{env:MY_PROVIDER_KEY}"}},
                               "from-file": {"options": {"apiKey": "{file:~/key}"}},
                               "renamed": {"options": {"apiKey": "sk-ant-x"}}, "q": {"options": {"apiKey": "other-key"}}}})}.items():
            (self.home / path).parent.mkdir(parents=True, exist_ok=True)
            (self.home / path).write_text(text)
        repo = self.tmp / "repo"
        for path, text in {".claude-plugin/plugin.json": '{"name": "ccl-skills"}', "skills/go-dev/SKILL.md": "go",
                           "scripts/install-opencode.sh": 'mkdir -p "$HOME/.config/opencode/ccl-skills"\n'
                           'echo "<ccl-skills-routing>" > "$HOME/.config/opencode/ccl-skills/bootstrap.md"\n'}.items():
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            (repo / path).write_text(text)
        git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        for args in (["init", "-q", "-b", "main"], ["add", "."], ["commit", "-q", "-m", "c"]):
            subprocess.run(git + args, check=True, env=clean)
        tasks = self.tmp / "tasks"
        tasks.mkdir()
        check = {"id": "c", "role": "primary", "kind": "hidden_test", "cwd": "app", "run": "cat done.txt && cat hidden.txt",
                 "expect": "^done$"}
        (tasks / "t.json").write_text(json.dumps({
            "schema_version": 1, "id": "t", "measures": "m", "not_measured": "n", "samples": 1, "timeout_seconds": 60,
            "cwd": "app", "prompt": "do it", "setup": ["mkdir app"], "hidden_files": {"hidden.txt": ["x"]}, "checks": [check],
            "oracle": {"good": ["echo done > done.txt"], "bad": [{"fails": ["c"], "commands": []}]}}))
        self.argv = ["--out", str(self.out), "--base", "main", "--candidate", "main", "--tasks-dir", str(tasks)]
        env = {"FAKE_LOOK": str(self.out / "runs/t/off/1/world"), "HOME": str(self.home), "PATH": f"{self.tmp / 'bin'}{os.pathsep}{os.environ['PATH']}", "FAKE_LOG": str(self.log),
               "ANTHROPIC_API_KEY": "claude-key", "OTHER_NAME": "{\"key\": \"sk-ant-y\"}", "MY_PROVIDER_KEY": "env-key",
               "OPENCODE_CONFIG": "/operator/config", "XDG_DATA_HOME": "", "CODEX_HOME": str(self.home / ".codex")}
        for patch in (mock.patch.dict(os.environ, env), mock.patch.object(TOOL, "REPO", repo)):
            patch.start()
            self.addCleanup(patch.stop)

    def main(self, *extra, host="codex", model="m", mode=""):
        err = io.StringIO()
        with mock.patch.dict(os.environ, {"FAKE_MODE": mode}), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(err):
            code = TOOL.main(["--host", host, "--model", model, *self.argv, *extra])
        return code, err.getvalue()

    def records(self):
        return {r["arm"]: r for r in map(json.loads, (p.read_text() for p in self.out.glob("runs/*/*/*/record.json")))}

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_codex_arms_get_what_their_name_says(self):
        code, err = self.main()
        self.assertEqual(code, 0, err)
        records = self.records()
        self.assertEqual({a: (r["valid"], r["checks"]["c"]["result"]) for a, r in records.items()},
                         {a: (True, "pass") for a in ("off", "base", "candidate")}, records)
        self.assertEqual(records["base"]["skills_invoked"], ["go-dev", "gone (failed)", "review"])
        self.assertEqual(records["base"]["suspect_paths"], [str(self.out / "runs/t/off/1/world")])
        self.assertEqual(records["off"]["suspect_paths"], [])  # its own world
        confined = Path(f"{self.log}.bwrap").read_text().splitlines()
        self.assertEqual(len(confined), 6)  # each agent, and the tests of its work
        for line in confined:
            self.assertNotIn(f"{self.out} ", line)
        self.assertEqual(records["base"]["tokens"], {"input": 100, "output": 7})
        self.assertIsNone(records["base"]["cost_usd"])
        homes = {arm: self.out / f"runs/t/{arm}/1/home/.codex" for arm in records}
        self.assertEqual({arm: (h / "skills/go-dev/SKILL.md").exists() for arm, h in homes.items()},
                         {"off": False, "base": True, "candidate": False})
        self.assertTrue((homes["off"] / "auth.json").is_symlink())
        self.assertEqual(sorted({c["argv"][1] for c in self.calls() if c["argv"][0] == "plugin"}), ["add", "marketplace"])
        self.assertTrue(all(c["home"] != str(self.home) for c in self.calls()))

    def test_opencode_gets_only_its_provider_and_no_key_on_disk(self):
        code, err = self.main(host="opencode", model="p/m")
        self.assertEqual(code, 0, err)
        records = self.records()
        self.assertTrue(all(r["valid"] for r in records.values()), records)
        self.assertEqual(records["off"]["tokens"], {"input": 100, "output": 7})
        self.assertEqual(records["off"]["cost_usd"], 0.5)
        for call in self.calls():
            config = json.loads(call["config"])
            self.assertEqual(sorted(config), ["$schema", "permission", "provider"])
            self.assertEqual(config["provider"], {"p": {"options": {"apiKey": "{env:CODE_QUALITY_PROVIDER_KEY}"}}})
            self.assertNotIn("OPENCODE_CONFIG", call["env"])
            self.assertFalse({"ANTHROPIC_API_KEY", "OTHER_NAME"} & set(call["env"]))
            self.assertEqual(call["key"], "secret-key")
        self.assertNotIn("auth.json", Path(f"{self.log}.bwrap").read_text())
        for path in self.out.rglob("*"):
            self.assertFalse(path.is_symlink(), path)
            if path.is_file():
                self.assertNotIn(b"secret-key", path.read_bytes(), path)

    def test_a_key_from_the_login_file_or_a_variable_is_used_without_showing_the_file(self):
        login = self.home / ".local/share/opencode/auth.json"
        for model, key in {"stored/m": "stored-key", "from-env/m": "env-key", "p/m": "secret-key"}.items():
            with self.subTest(model=model):
                if model != "stored/m":
                    login.unlink(missing_ok=True)  # the configuration alone is enough
                self.argv[1] = str(self.tmp / key)
                code, err = self.main("--arms", "off", host="opencode", model=model)
                self.assertEqual((code, self.calls()[-1]["key"]), (0, key), err)
                config = json.loads(self.calls()[-1]["config"])["provider"][model.split("/")[0]]
                self.assertEqual(config["options"]["apiKey"], "{env:CODE_QUALITY_PROVIDER_KEY}")
        self.assertNotIn("auth.json", Path(f"{self.log}.bwrap").read_text())

    def test_the_login_file_is_looked_up_where_opencode_keeps_it(self):
        moved = self.tmp / "data/opencode"
        moved.mkdir(parents=True)
        (moved / "auth.json").write_text('{"stored": {"type": "api", "key": "moved-key"}}')
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(moved.parent)}):
            self.assertEqual(TOOL.OpenCode("stored/m").key, "moved-key")
        relative = os.path.relpath(moved.parent)  # the same file, but it depends on where the tool was started
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": relative}), self.assertRaises(TOOL.paired.TaskError):
            TOOL.OpenCode("stored/m")

    def test_claude_and_logins_that_need_the_file_are_refused(self):
        for model in ("anthropic/m", "p/claude-opus", "p/Claude-x", "signed-in/m", "unknown/m", "renamed/m", "from-file/m"):
            with self.subTest(model=model):
                self.assertEqual(self.main("--arms", "off", host="opencode", model=model)[0], 2)
        self.assertFalse(self.out.exists())

    def test_a_run_that_is_not_what_the_plan_says_is_invalid(self):
        for mode, host, arm, reason in (("wrong_model", "codex", "off", "model_mismatch"),
                                        ("unrouted", "codex", "candidate", "routing_injection_mismatch"),
                                        ("error", "opencode", "off", "agent_error")):
            with self.subTest(mode=mode):
                self.argv[1] = str(self.tmp / f"out-{mode}")
                self.out = Path(self.argv[1])
                self.assertEqual(self.main("--arms", arm, host=host, model="p/m", mode=mode)[0], 0)
                self.assertIn(reason, self.records()[arm]["invalid_reasons"])

    def test_a_timeout_is_recorded_as_one(self):
        run_agent = TOOL.run_agent
        with mock.patch.object(TOOL, "run_agent", lambda *args: run_agent(*args[:4], 1)):
            self.assertEqual(self.main("--arms", "off", mode="hang")[0], 0)
        record = self.records()["off"]
        self.assertEqual(record["invalid_reasons"], ["timeout"])
        self.assertEqual(record["checks"]["c"]["result"], "pass")  # graded anyway; the summary decides

    def test_a_rerun_keeps_records_and_refuses_another_plan(self):
        self.assertEqual(self.main("--arms", "off")[0], 0)
        count = len(self.calls())
        self.assertEqual(self.main("--arms", "off")[0], 0)
        self.assertEqual(len(self.calls()), count)
        code, err = self.main("--arms", "off", model="another")
        self.assertEqual(code, 2)
        self.assertIn("plan differs", err)

    def test_an_edited_export_is_refused_on_resume(self):
        self.assertEqual(self.main("--arms", "base")[0], 0)
        (self.out / "arms/base/skills/go-dev/SKILL.md").write_text("edited")
        self.assertEqual(self.main("--arms", "base")[0], 2)

    def test_a_directory_of_someone_else_is_refused_untouched(self):
        kept = self.out / "runs/t/off/1/notes.txt"
        kept.parent.mkdir(parents=True)
        kept.write_text("mine")
        self.assertEqual(self.main()[0], 2)
        self.assertEqual(kept.read_text(), "mine")

    def test_an_interrupt_ends_running_agents_and_starts_no_more(self):
        self.addCleanup(TOOL.STOP.clear)

        def interrupted(futures):
            while not TOOL.LIVE:
                time.sleep(0.01)
            raise KeyboardInterrupt
            yield
        started = time.monotonic()
        with mock.patch.object(TOOL.cf, "as_completed", interrupted):
            self.assertEqual(self.main("--jobs", "1", mode="hang")[0], 130)
        self.assertLess(time.monotonic() - started, 30)
        self.assertEqual((TOOL.LIVE, self.records()), (set(), {}))

    def test_a_bad_sample_count_is_refused(self):
        for count in ("0", "-1"):
            self.assertEqual(self.main("--samples", count)[0], 2)
        self.assertFalse(self.out.exists())

    def test_output_inside_the_repository_is_refused(self):
        self.argv[1] = str(self.tmp / "repo/out")
        self.assertEqual(self.main()[0], 2)


if __name__ == "__main__":
    unittest.main()
