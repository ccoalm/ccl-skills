#!/usr/bin/env python3
"""Prove that the abort probe selects a fixture that has entered its hang."""
import contextlib
import os
from pathlib import Path
import shlex
import signal
import subprocess
import tempfile
import time
import unittest

SCRIPTS = Path(__file__).resolve().parent
CONTROLLER = """import json, os, subprocess, sys
kimi = os.environ["FAKE_KIND"] == "kimi"
if kimi:  # the fake Kimi CLI over ACP, run as the adapter runs it
    command = ["python3", os.environ["WRAPPER_ARG"], "acp"]
else:  # the fake Claude CLI, run as the adapter runs it
    command = ["python3", os.environ["WRAPPER_ARG"], "-p", "--tools", "", "--output-format", "stream-json"]
p = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
print(p.pid, flush=True)
def send(message):
    p.stdin.write((json.dumps(dict(message, jsonrpc="2.0")) + "\\n").encode())
    p.stdin.flush()
if kimi:
    send({"id": 1, "method": "initialize", "params": {"protocolVersion": 1, "clientCapabilities": {}}})
    send({"id": 2, "method": "session/new", "params": {"cwd": os.getcwd(), "mcpServers": []}})
line = sys.stdin.readline()  # the barrier
if kimi:
    send({"id": 3, "method": "session/prompt", "params": {"sessionId": "s", "prompt": [
        {"type": "text", "text": "Review this diff.\\nsynthetic packet\\n"}]}})
else:
    p.stdin.write(line.encode())
    p.stdin.flush()
    p.stdin.close()
p.wait(timeout=30)
"""


class ReadinessTests(unittest.TestCase):
    @contextlib.contextmanager
    def fixture(self, client):
        with tempfile.TemporaryDirectory(prefix="abort-readiness-") as temporary:
            root = Path(temporary)
            work = root / "review-gate-test.synthetic"
            state = work / "state"
            state.mkdir(parents=True)
            if client == "claude":
                # The fake Claude CLI the suite puts on its harness PATH. It reads
                # its whole stdin (the prompt) before it acts, which is the barrier.
                subprocess.run(["python3", str(SCRIPTS / "test_claude_packet.py"), "--write-fake",
                                str(work / "harness/bin")], check=True)
                wrapper_arg = str(work / "harness/bin/claude")
                ready = state / "pgids"
            else:
                # The fake Kimi CLI (test_kimi_packet.py) with its own Kimi Code
                # home. The barrier holds the packet prompt, which starts the hang.
                subprocess.run(["python3", str(SCRIPTS / "test_kimi_packet.py"), "--write-fake",
                                str(work / "harness/bin"), "--home", str(work / "kimi-home")], check=True)
                wrapper_arg = str(work / "harness/bin/kimi")
                ready = state / "kimi_argv"
            (state / f"{client}_behavior").write_text("hang")
            packet = root / "packet.patch"
            packet.write_text("synthetic packet\n")
            profile = root / "profile.json"
            profile.write_text('{"required_concerns": []}\n')
            environment = {
                "PATH": os.environ["PATH"],
                "REVIEW_GATE_TEST_STATE": str(state),
                "REVIEW_GATE_TEST_HANG_SECONDS": "20",
                "FAKE_KIND": client,
                "KIMI_CODE_HOME": str(work / "kimi-home"),
                "WRAPPER_ARG": wrapper_arg,
                "PACKET": str(packet),
                "PROFILE": str(profile),
            }
            controller = subprocess.Popen(
                ["python3", "-c", CONTROLLER, str(work / "review_gate.py")],
                env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, text=True)
            wrapper = None
            try:
                wrapper = int(controller.stdout.readline())
                self.wait_for(ready.exists)
                yield root, work, state, controller, wrapper, environment
            finally:
                # This group was created by this test; never scan or signal strangers.
                if wrapper is not None:
                    try:
                        os.killpg(wrapper, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                controller.kill()
                controller.wait(timeout=5)
                controller.stdin.close()
                controller.stdout.close()

    def wait_for(self, predicate):
        deadline = time.monotonic() + 5
        while not predicate():
            self.assertLess(time.monotonic(), deadline, "fixture readiness timed out")
            time.sleep(0.01)  # Bounded process-readiness polling, not a timing assertion.

    def select(self, fixture, client):
        root, work, _, _, _, environment = fixture
        probe = (SCRIPTS / "test_review_gate_abort_leak.sh").read_text()
        start = probe.index("live_wrapper() {")
        function = probe[start:probe.index("\n}\n", start) + 3]
        variables = {
            "PROBE_TMP": str(root),
            "PROBE_TMP_REAL": str(root),
            "PROBE_WRAPPER": f"harness/bin/{client}",
            "PROBE_BEHAVIOR_FILE": f"{client}_behavior",
            "PROBE_STARTED_MARKER": f"{client}_hang_started",
        }
        source = "\n".join(f"{key}={shlex.quote(value)}"
                           for key, value in variables.items())
        source += "\nsuite_work_dir() { printf '%s\\n' " + shlex.quote(str(work)) + "; }\n"
        result = subprocess.run(
            ["bash", "-c", source + function + "\nlive_wrapper"],
            env=environment, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def test_startup_wrapper_is_not_a_hanging_fixture(self):
        for client in ("claude", "kimi"):
            with self.subTest(client=client), self.fixture(client) as fixture:
                self.assertEqual(self.select(fixture, client), "")

    def test_actual_hang_is_selectable(self):
        for client in ("claude", "kimi"):
            with self.subTest(client=client), self.fixture(client) as fixture:
                _, _, state, controller, wrapper, _ = fixture
                controller.stdin.write("start\n")
                controller.stdin.flush()
                self.wait_for(lambda: (state / f"{client}_hang_started").exists())
                self.assertEqual(self.select(fixture, client), str(wrapper))


if __name__ == "__main__":
    unittest.main()

