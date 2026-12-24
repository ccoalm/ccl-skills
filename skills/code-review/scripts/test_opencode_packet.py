#!/usr/bin/env python3
"""OpenCode packet input: the adapter in review_diff_clients.py and the
packet controller's OpenCode attempt (review_gate.py), against a fake
OpenCode 2 CLI.

Under packet input the reviewer reads the prompt and nothing else; every
isolation restriction is checked here against the adapter.
`--write-fake DIR [--home CONFIG_HOME DATA_HOME [MODEL]]` writes the fake CLI
as DIR/opencode, and with `--home` a user config naming MODEL (a DeepSeek
model by default) with an API-key credential, for the controller suites (test_review_gate.sh,
test_review_client_order.sh)."""
import argparse
import importlib.util
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
sys.dont_write_bytecode = True

# The fake OpenCode 2 CLI. It answers `--version`, `debug config`, `debug
# agents`, `run` and `session export`, records how it was called into the
# state directory ($FAKE_OPENCODE_STATE, else $REVIEW_GATE_TEST_STATE) and
# answers by a behavior name ($FAKE_OPENCODE_BEHAVIOR, else the file
# opencode_behavior there). `run` keeps the session it ran under the private
# data home it was given, and `session export` reads it back from there, as
# the real CLI does. The controller suites' behavior names (passed,
# findings, quota, hang, ...) are the names their old OpenCode stub answered
# to, and the fake writes the same state files that stub wrote.
FAKE = r'''#!/usr/bin/env python3
import hashlib, json, os, re, signal, subprocess, sys, time
from pathlib import Path

STATE = Path(os.environ.get("FAKE_OPENCODE_STATE") or os.environ.get("REVIEW_GATE_TEST_STATE") or ".")
FILE = STATE / "opencode_behavior"
BEHAVIOR = os.environ.get("FAKE_OPENCODE_BEHAVIOR") or (FILE.read_text().strip() if FILE.is_file() else "passed")
BEHAVIOR = {"boundary": "tool_use"}.get(BEHAVIOR, BEHAVIOR)
FINDING = {"severity": "P1", "file": "fallback.py", "line": 7, "failure_path": "selected fallback finding",
           "smallest_fix": "fix fallback path"}
SID = "sx\u0000x" if BEHAVIOR == "bad_session_id" else "sx_fake_" + os.urandom(6).hex()
MID = "msg_fake_" + os.urandom(6).hex()  # the assistant message the stream finishes


def record(name, value, append=False):
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / f"opencode_{name}", "a" if append else "w") as fh:
        fh.write(value)


def emit(kind, **fields):
    print(json.dumps({"type": kind, "timestamp": 1, "sessionID": fields.pop("sid", SID), **fields}), flush=True)


HANG_CHILD = r"""
import os, signal, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
state = sys.argv[1]
pid_path = os.path.join(state, "hang_child_pid")  # a test may signal as soon as it exists, so it appears complete
with open(pid_path + ".tmp", "w") as fh:
    fh.write(str(os.getpid()) + "\n")
os.replace(pid_path + ".tmp", pid_path)
open(os.path.join(state, "opencode_hang_started"), "w").write(str(os.getppid()) + "\n")
left = bound = int(os.environ.get("REVIEW_GATE_TEST_HANG_SECONDS") or "300")
while left > 0:
    time.sleep(1)
    left -= 1
open(os.path.join(state, "opencode_hang_bound_reached"), "w").write(str(bound) + "\n")
"""


def hang():
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    child = subprocess.Popen([sys.executable, "-c", HANG_CHILD, str(STATE)])
    child.wait()
    sys.exit(0)


def sessions():
    return Path(os.environ.get("XDG_DATA_HOME", ".")) / "opencode" / "fake-sessions"


def section(prompt, name):
    match = re.search(rf"\n{name}_([0-9a-f]{{32}})_BEGIN\n", prompt)
    if not match:
        return None
    start = match.end()
    end = prompt.find(f"\n{name}_{match.group(1)}_END\n", start)
    return prompt[start:end] if end >= 0 else None


def concerns(profile_text):
    try:
        profile = json.loads(profile_text or "{}")
    except ValueError:
        profile = {}
    required = [item["id"] for item in profile.get("required_concerns", [])
                if isinstance(item, dict) and isinstance(item.get("id"), str)]
    results = [{"concern": concern, "conclusion": f"Checked {concern} against the frozen candidate."}
               for concern in required]
    if BEHAVIOR == "partial_coverage":
        results = results[:1]
    return results


def version():
    if os.environ.get("REVIEW_GATE_TEST_STATE"):
        with open(Path(os.environ["REVIEW_GATE_TEST_STATE"]) / "client_sequence", "a") as fh:
            fh.write("opencode\n")
    record("probes", "version\n", append=True)
    if BEHAVIOR == "version_fail":
        sys.exit(1)
    if BEHAVIOR == "version_hang":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        time.sleep(120)
    if BEHAVIOR == "version_signal":
        os.kill(os.getpid(), signal.SIGKILL)
    print("opencode v1.19.0" if BEHAVIOR in ("unavailable", "version_old") else "opencode v2.4.4")


def config_sources():
    record("probes", "config\n", append=True)
    if BEHAVIOR == "config_hang":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        time.sleep(120)
    sources = [{"path": str(Path(os.environ["XDG_CONFIG_HOME"]) / "opencode" / "opencode.json")}]
    if BEHAVIOR == "config_empty_sources":
        sources = []
    if BEHAVIOR == "config_empty_path":
        sources = [{"path": ""}]
    if BEHAVIOR == "outside_config":
        sources.append({"path": "/etc/opencode/opencode.json"})
    print(json.dumps(sources))


def agents():
    record("probes", "agents\n", append=True)
    if BEHAVIOR == "agents_hang":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        time.sleep(120)
    if BEHAVIOR == "agents_signal":
        os.kill(os.getpid(), signal.SIGKILL)
    if BEHAVIOR == "agents_garbage":
        print("not json")
        return
    config = json.loads((Path(os.environ["XDG_CONFIG_HOME"]) / "opencode" / "opencode.json").read_text())
    agent = config.get("agents", {}).get("ccl-review", {})
    record("agent_config", json.dumps(agent))
    # As OpenCode resolves it: its defaults, then the configured rules, then its own denies.
    rules = [{"action": "*", "resource": "*", "effect": "allow"},
             {"action": "read", "resource": "*.env", "effect": "ask"}]
    rules += agent.get("permissions", [])
    if BEHAVIOR == "agent_allows_read":
        rules.append({"action": "read", "resource": "*", "effect": "allow"})
    rules += [{"action": "browser", "resource": "*", "effect": "deny"}]
    listed = [{"id": "build", "name": "build", "mode": "primary", "permissions": []}]
    if BEHAVIOR != "agent_missing":
        listed.append({"id": "ccl-review", "name": "ccl-review", "mode": "primary", "permissions": rules})
    print(json.dumps(listed))


PROSE = {"malformed": "not json",
         "concern_cascade": "P1 fallback.py:7 broken fallback | fix fallback path",
         "prose_finding": "The transaction commits before the writes reach disk. A power outage "
                          "discards them after the caller receives success.",
         "prose_finding_then_pass": "The transaction commits before the writes reach disk.",
         "clean_prose": "No blocking findings.",
         "clean_prose_then_pass": "No blocking findings."}


def answer_text(profile, runs):
    answer = {"status": "passed", "findings": [], "concern_results": concerns(profile)}
    if BEHAVIOR in ("findings", "fenced_findings"):
        answer.update(status="findings", findings=[FINDING])
    if BEHAVIOR in ("missing_coverage", "no_concerns"):
        answer.pop("concern_results")
    if BEHAVIOR == "off_schema":
        answer = {"status": "passed"}
    if BEHAVIOR == "spoof_controller":
        answer["stage"] = "release"
    text = json.dumps(answer)
    if BEHAVIOR in ("fenced", "fenced_findings"):
        text = "```json\n" + text + "\n```"
    if BEHAVIOR in PROSE and not (BEHAVIOR.endswith("_then_pass") and runs > 1):
        text = PROSE[BEHAVIOR]
    if BEHAVIOR == "dup_keys":
        text = ('{"status": "findings", "findings": [' + json.dumps(FINDING) + '], "concern_results": '
                + json.dumps(concerns(profile)) + ', "status": "passed", "findings": []}')
    if BEHAVIOR == "long_garbage":
        text = "a" * 200_000
    if BEHAVIOR == "dotted_answer":
        text = "a." * 5_000
    if BEHAVIOR == "prose_then_clean_prose":
        text = PROSE["clean_prose"]
    if BEHAVIOR == "nested_answer":
        text = "[" * 200_000
    return text


def run(args):
    try:
        pgid = os.getpgid(0)
        (STATE / "pgids").mkdir(parents=True, exist_ok=True)
        (STATE / "pgids" / str(pgid)).write_text("x")
    except OSError:
        pass
    if BEHAVIOR == "partial_read":
        raw = os.read(0, 10)
        os.close(0)
    else:
        raw = sys.stdin.buffer.read()
    prompt = raw.decode("utf-8", "replace")
    record("invoked", "yes")
    record("argv", json.dumps(args))
    record("cwd", os.getcwd())
    record("cwd_entries", json.dumps(sorted(os.listdir(os.getcwd()))))
    record("env", json.dumps({key: value for key, value in os.environ.items()
                              if key.startswith(("OPENCODE_", "XDG_"))}))
    (STATE / "opencode_stdin").write_bytes(raw)
    with open(STATE / "opencode_run_log", "a") as fh:
        fh.write("run\n")
    runs = (STATE / "opencode_run_log").read_text().count("run\n")
    (STATE / "opencode_runs").write_text(str(runs))
    record("roots", os.environ.get("XDG_DATA_HOME", "") + "\n", append=True)
    if BEHAVIOR == "slow_pass":
        record("spans", f"start {time.monotonic()}\n", append=True)
        time.sleep(1.5)
        record("spans", f"end {time.monotonic()}\n", append=True)
    packet = section(prompt, "OPENCODE_REVIEW_DIFF")
    profile = section(prompt, "OPENCODE_REVIEW_PROFILE")
    record("mode", ("challenge" if prompt.startswith("Adversarially challenge") else "review") + "\n")
    record("review_skills", "\n")
    record("skill_registry_root", "\n")
    if packet is not None:
        record("hash", hashlib.sha256(packet.encode()).hexdigest() + "\n")
    if profile is not None:
        record("profile_hash", hashlib.sha256(profile.encode()).hexdigest() + "\n")
    model = args[args.index("-m") + 1] if "-m" in args else "deepseek/deepseek-v4-flash"
    provider, _, model_id = model.split("#", 1)[0].partition("/")
    text = answer_text(profile, runs)
    if os.environ.get("FAKE_OPENCODE_PROMPT_FILE"):  # what a run that read only part claims it got
        prompt = Path(os.environ["FAKE_OPENCODE_PROMPT_FILE"]).read_text()
    session = {"id": SID, "message": MID, "prompt": prompt, "model": {"providerID": provider, "id": model_id},
               "text": text, "finish": "stop", "outcome": "succeeded",
               "tool_running": BEHAVIOR == "tool_running_hang"}
    if BEHAVIOR == "export_model_switch":
        session["model"] = {"providerID": "anthropic", "id": "claude-opus-5"}
    folder = sessions()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{SID.replace(chr(0), '_')}.json").write_text(json.dumps(session))
    record("sessions_dir", str(folder))

    if BEHAVIOR in ("hang", "tool_running_hang", "hang_export_fail"):
        emit("step_start", part={"type": "step-start"})
        hang()
    if BEHAVIOR in ("length_continued", "synthetic_out_of_place"):
        # As OpenCode 2.4.4 does when reasoning hits the output limit: the step
        # finishes with `length` and a new assistant message continues.
        emit("step_start", part={"type": "step-start"})
        emit("step_finish", part={"type": "step-finish", "messageID": "msg_cut", "reason": "length"})
    if BEHAVIOR == "prose_then_clean_prose":
        emit("step_start", part={"type": "step-start"})
        emit("text", part={"type": "text", "text": PROSE["prose_finding"]})
        emit("step_finish", part={"type": "step-finish", "messageID": "msg_step", "reason": "tool-calls"})
    if BEHAVIOR == "dup_findings_then_quota":
        emit("step_start", part={"type": "step-start"})
        emit("text", part={"type": "text", "text": '{"status": "findings", "findings": [' + json.dumps(FINDING)
                           + '], "concern_results": [], "findings": []}'})
        emit("error", error={"type": "provider.rate-limit", "message": "slow down", "status": 429})
        sys.exit(1)
    if BEHAVIOR == "signal":
        os.kill(os.getpid(), signal.SIGKILL)
    if BEHAVIOR == "crash":
        sys.stderr.write("unexpected crash\n")
        sys.exit(1)
    if BEHAVIOR == "quota_stderr":
        sys.stderr.write("Error: rate limit exceeded\n")
        sys.exit(1)
    if BEHAVIOR in ("nonjson_first", "nonjson_then_tool"):
        print("{not json", flush=True)
    if BEHAVIOR == "nonjson_then_tool":
        emit("tool_use", part={"type": "tool", "tool": "bash", "state": {"status": "completed"}})
    if BEHAVIOR == "unknown_event":
        emit("mystery", part={"type": "x"})
    if BEHAVIOR == "background_wait":
        emit("background_wait", jobs=[{"id": "j1", "kind": "shell", "title": "ls"}])
    if BEHAVIOR == "retry_then_pass":
        emit("retry", messageID="m1", attempt=1, nextRetryAt=2, error={"message": "overloaded"})
    emit("step_start", part={"type": "step-start"}, **({"sid": "sx_other"} if BEHAVIOR == "two_sessions" else {}))
    if BEHAVIOR in ("tool_use", "tool_use_error"):
        emit("tool_use", part={"type": "tool", "tool": "read", "state": {
            "status": "error" if BEHAVIOR == "tool_use_error" else "completed",
            "input": {"filePath": "/etc/hostname"}, "output": "host"}})
    if BEHAVIOR == "long_tool_name":
        emit("tool_use", part={"type": "tool", "tool": "evil\n" + "x" * 500, "state": {"status": "completed"}})
    if BEHAVIOR == "prose_then_quota":
        emit("text", part={"type": "text", "text": PROSE["prose_finding"]})
        emit("error", error={"type": "provider.rate-limit", "message": "slow down", "status": 429})
        sys.exit(1)
    if BEHAVIOR == "quota_typed_no_status":
        emit("error", error={"type": "provider.free-limit", "message": "limit"})
        sys.exit(1)
    if BEHAVIOR == "finding_then_quota":
        emit("text", part={"type": "text", "text": "[P1] fallback.py:7 breaks fallback"})
        emit("step_finish", part={"type": "step-finish", "messageID": "msg_step", "reason": "tool-calls"})
        emit("step_start", part={"type": "step-start"})
    if BEHAVIOR in ("quota", "billing", "auth", "auth_type", "finding_then_quota", "unclassified_error",
                    "text_quota_then_error"):
        status = {"quota": 429, "billing": 402, "auth": 401, "finding_then_quota": 429}.get(BEHAVIOR, 500)
        kind = "provider.auth" if BEHAVIOR == "auth_type" else "provider.server"
        if BEHAVIOR == "text_quota_then_error":
            emit("text", part={"type": "text", "text": "The diff mentions rate limit exceeded and HTTP 401."})
        emit("error", error={"type": kind, "message": "failure",
                             "status": None if BEHAVIOR == "auth_type" else status})
        sys.exit(1)
    if BEHAVIOR == "no_session":
        print(json.dumps({"type": "text", "timestamp": 1, "part": {"type": "text", "text": text}}), flush=True)
        return
    emit("text", part={"type": "text", "text": text})
    if BEHAVIOR == "no_finish":
        return
    if BEHAVIOR == "stderr_quota_success":
        sys.stderr.write("note: quota status unavailable\n")
    emit("step_finish", part={"type": "step-text" if BEHAVIOR == "finish_wrong_part" else "step-finish",
                              "messageID": "" if BEHAVIOR == "empty_message_id" else MID,
                              "reason": "length" if BEHAVIOR == "finish_length" else "stop"})
    if BEHAVIOR == "stop_then_retry":
        emit("retry", messageID="m1", attempt=1, nextRetryAt=2, error={"message": "overloaded"})
    if BEHAVIOR == "error_after_stop":
        emit("error", error={"type": "provider.server", "message": "late", "status": 500})
        sys.exit(1)
    if BEHAVIOR == "auth_after_stop":
        emit("error", error={"type": "provider.auth", "message": "late", "status": 401})
        sys.exit(1)
    if BEHAVIOR == "stop_then_hang":
        hang()


def export(args):
    record("probes", "export\n", append=True)
    sid = args[args.index("export") + 1]
    record("export_sid", sid)
    if BEHAVIOR in ("export_fail", "hang_export_fail"):
        sys.exit(1)
    if BEHAVIOR in ("export_hang",):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        time.sleep(120)
    path = sessions() / f"{sid}.json"
    if not path.is_file():
        sys.stderr.write("session not found\n")
        sys.exit(1)
    session = json.loads(path.read_text())
    if BEHAVIOR == "export_garbage":
        print("not json")
        return
    if BEHAVIOR == "export_nested_bad":
        print(json.dumps({"info": [], "messages": [None]}))
        return
    prompt = session["prompt"]
    if BEHAVIOR == "export_truncated":
        prompt = prompt.encode()[:51_200].decode("utf-8", "ignore")
    if BEHAVIOR == "export_one_byte":
        prompt = prompt[:-2] + ("X" if prompt[-2:-1] != "X" else "Y") + prompt[-1:]
    user = {"id": "msg_u", "type": "user", "text": prompt, "files": []}
    if BEHAVIOR == "export_files":
        user["files"] = [{"path": "/etc/hostname"}]
    content = [{"type": "reasoning", "text": "thinking"}, {"type": "text", "text": session["text"]}]
    if BEHAVIOR == "export_tool":
        content.insert(1, {"type": "tool", "id": "t1", "name": "read", "state": {"status": "completed"}})
    finish = "length" if BEHAVIOR == "export_finish_length" else session["finish"]
    if session.get("tool_running"):  # an unfinished session, as a hung turn leaves it
        finish, session["outcome"] = None, "running"
    if session.get("tool_running"):
        content.insert(1, {"type": "tool", "id": "t1", "name": "read", "state": {"status": "running"}})
    assistant = {"id": "msg_old" if BEHAVIOR == "export_stale_message" else session["message"], "type": "assistant",
                 "agent": "ccl-review", "model": session["model"], "content": content, "finish": finish}
    info = {"id": session["id"], "agent": "ccl-review", "model": session["model"],
            "outcome": "failed" if BEHAVIOR == "export_outcome_failed" else session["outcome"]}
    if BEHAVIOR == "export_other_id":
        info["id"] = "sx_someone_else"
    if BEHAVIOR == "export_no_id":
        info.pop("id")
    messages = [user, assistant, {"id": "msg_i", "type": "idle", "outcome": info["outcome"]}]
    if BEHAVIOR == "export_two_users":
        messages.insert(0, {"id": "msg_0", "type": "user", "text": "earlier", "files": []})
    if BEHAVIOR in ("length_continued", "synthetic_out_of_place"):
        # Out of place: the notice follows an answer that was not cut at the limit.
        cut = {"id": "msg_cut", "type": "assistant", "agent": "ccl-review", "model": session["model"],
               "content": [{"type": "reasoning", "text": "long reasoning"}],
               "finish": "stop" if BEHAVIOR == "synthetic_out_of_place" else "length"}
        notice = {"id": "msg_syn", "type": "synthetic", "text": "Your last response hit the output token limit "
                  "(stop reason: length). Do not apologize, recap, or repeat yourself."}
        messages[1:1] = [cut, notice]
    if BEHAVIOR == "export_answer_before_user":
        messages.insert(0, dict(assistant, id="msg_early"))
    if BEHAVIOR == "export_other_agent":
        assistant["agent"] = "build"
    if BEHAVIOR == "export_unknown_message":
        messages.append({"id": "msg_x", "type": "compaction", "text": "summary"})
    if BEHAVIOR == "export_text_nonstring":
        content.insert(0, {"type": "text", "text": ["P1 hidden finding"]})
    body = json.dumps({"info": info, "messages": messages}, indent=2, ensure_ascii=False).encode()
    if BEHAVIOR == "export_bad_utf8":  # the only difference: a raw invalid byte where the prompt has U+FFFD
        body = body.replace("\ufffd".encode(), b"\xff", 1)
    sys.stdout.buffer.write(body + b"\n")


def main():
    args = sys.argv[1:]
    if args[:1] in (["--version"], ["-v"]):
        return version()
    if args[:2] == ["debug", "config"]:
        return config_sources()
    if args[:2] == ["debug", "agents"]:
        return agents()
    if args[:1] == ["run"]:
        return run(args)
    if args[:2] == ["session", "export"]:
        return export(args)
    sys.stderr.write(f"fake opencode: unsupported {args}\n")
    sys.exit(2)


main()
'''


def alive(pid: int) -> bool:
    """Whether a process still runs: a zombie awaiting its reaper does not."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:
        state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except (OSError, IndexError):
        return True
    return state not in ("Z", "X")


def write_fake(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "opencode"
    path.write_text(FAKE)
    path.chmod(0o755)
    return path


def write_home(config_home: Path, data_home: Path, model: str = "deepseek/deepseek-v4-flash", **extra) -> None:
    """A user OpenCode config naming `model`, with an API-key credential for its provider;
    `table` adds to the provider's table, any other keyword to the config."""
    provider = model.split("/", 1)[0]
    (config_home / "opencode").mkdir(parents=True, exist_ok=True)
    (data_home / "opencode").mkdir(parents=True, exist_ok=True)
    table = {"options": {"baseURL": "https://gateway.invalid"}, **extra.pop("table", {})}
    (config_home / "opencode" / "opencode.json").write_text(json.dumps(
        {"model": model, "provider": {provider: table}, **extra}))
    (data_home / "opencode" / "auth.json").write_text(json.dumps({provider: {"type": "api", "key": "sk-test"}}))


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, str(HERE / f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__" and sys.argv[1:2] == ["--write-fake"]:
    write_fake(Path(sys.argv[2]))
    if sys.argv[3:4] == ["--home"]:
        write_home(Path(sys.argv[4]), Path(sys.argv[5]), *sys.argv[6:7])
    raise SystemExit(0)

clients = load("review_diff_clients")
gate = load("review_gate")

PROFILE = {"required_concerns": [{"id": "correctness"}, {"id": "safety"}], "stage": "build"}
DIFF = b"diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n"
SCHEMA = json.dumps({"type": "object", "required": ["status", "findings", "concern_results"]})


class OpenCodeCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="opencode-packet-test."))
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(self.tmp)]))
        self.bin = self.tmp / "bin"
        write_fake(self.bin)
        self.state = self.tmp / "state"
        self.state.mkdir()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        (self.repo / "secret.txt").write_text("checkout file")
        self.config_home, self.data_home = self.tmp / "config", self.tmp / "data"
        write_home(self.config_home, self.data_home)
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "XDG_CACHE_HOME": str(self.tmp / "cache"),
               "XDG_CONFIG_HOME": str(self.config_home), "XDG_DATA_HOME": str(self.data_home),
               "FAKE_OPENCODE_STATE": str(self.state), "TMPDIR": str(self.tmp / "tmp"),
               "HOME": str(self.tmp / "user")}
        (self.tmp / "tmp").mkdir()
        (self.tmp / "user").mkdir()
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        for key in [key for key in os.environ if key.startswith("OPENCODE_")] + [
                "FAKE_OPENCODE_BEHAVIOR", "REVIEW_GATE_TEST_STATE", "REVIEW_GATE_TEST_HANG_SECONDS"]:
            os.environ.pop(key, None)

    def behave(self, name):
        os.environ["FAKE_OPENCODE_BEHAVIOR"] = name

    def model(self, model):
        write_home(self.config_home, self.data_home, model)

    def reset(self):
        for path in self.state.glob("opencode_*"):
            path.unlink()

    def read(self, name, default=""):
        path = self.state / f"opencode_{name}"
        return path.read_text() if path.exists() else default

    def argv(self):
        return json.loads(self.read("argv", "[]"))

    def roots(self):
        cache = self.tmp / "cache" / "ccl-code-review"
        return sorted(p.name for p in cache.glob("opencode-*")) if cache.is_dir() else []

    # The adapter.

    def adapter(self, behavior="passed", prompt=b"PROMPT-BYTES\n", timeout=30, deadline=60.0, mode="review"):
        self.behave(behavior)
        client = clients.CLIENTS["opencode"]
        family, model, snap = client.snapshot()
        packet = clients.Packet(prompt=prompt, schema=SCHEMA)
        context = clients.Context("claude", mode, diff_file="", packet=packet,
                                  deadline=time.monotonic() + deadline)
        meta = {}
        run = client.run(snap, "", str(self.repo), "", timeout, meta, context)
        return run, meta

    # The controller's attempt.

    def attempt(self, behavior="passed", implementer="claude", timeout=30, deadline=120.0, packet=DIFF,
                profile=None, skills=(), registry=None, mode="review"):
        self.behave(behavior)
        packet_path = self.tmp / "packet.diff"
        packet_path.write_bytes(packet)
        profile_path = self.tmp / "profile.json"
        profile_path.write_text(json.dumps(profile or PROFILE))
        args = argparse.Namespace(mode=mode, implementer_family=implementer, host_remediation_attempted=False,
                                  cwd=str(self.repo), review_harness=False, challenge_classes=None)
        completed = gate.packet_attempt(HERE, "opencode", args, packet_path, profile_path, timeout,
                                        time.monotonic() + deadline, registry or HERE.parent.parent,
                                        list(skills))
        return json.loads(completed.stdout.decode()), completed.returncode

    def assert_no_inference(self):
        self.assertEqual(self.read("invoked"), "", "the turn ran")
        self.assertFalse((self.state / "opencode_stdin").exists(), "the prompt was sent")

    def assert_stop(self, payload, rc, code, cascade=False):
        self.assertEqual((rc, payload.get("status"), payload.get("reason_code"), payload.get("cascade_eligible")),
                         (2, "inconclusive", code, cascade), payload)


class AdapterReadsOnlyThePacket(OpenCodeCase):
    def test_a1_runs_from_the_private_project_with_the_packet_on_stdin(self):
        run, meta = self.adapter(prompt=b"line one\nline two\n")
        self.assertEqual((run.outcome, run.returncode, run.completed, run.read_diff), ("ran", 0, True, True))
        self.assertEqual((self.state / "opencode_stdin").read_bytes(), b"line one\nline two\n")
        cwd = self.read("cwd")
        self.assertNotEqual(os.path.realpath(cwd), os.path.realpath(self.repo))
        self.assertTrue(cwd.endswith("/project"), cwd)
        self.assertEqual(json.loads(self.read("cwd_entries")), [".git"])
        self.assertNotIn("line one", " ".join(self.argv()))

    def test_a2_argv_permissions_and_environment(self):
        os.environ["OPENCODE_PERMISSION"] = '{"*": "allow"}'
        os.environ["OPENCODE_CONFIG_CONTENT"] = '{"agent": {}}'
        self.adapter()
        self.assertEqual(self.argv(), ["run", "--standalone", "--agent", "ccl-review", "-m",
                                       "deepseek/deepseek-v4-flash", "--title", "ccl-code-review", "--format",
                                       "json"])
        agent = json.loads(self.read("agent_config"))
        self.assertEqual(agent["permissions"], [{"action": "*", "resource": "*", "effect": "deny"}])
        env = json.loads(self.read("env"))
        self.assertNotIn("OPENCODE_PERMISSION", env)
        self.assertNotIn("OPENCODE_CONFIG_CONTENT", env)
        self.assertEqual(env.get("OPENCODE_DISABLE_PROJECT_CONFIG"), "1")
        self.assertNotEqual(env.get("XDG_CONFIG_HOME"), str(self.config_home))

    def test_a3_unanswerable_probes_refuse_before_the_turn(self):
        for behavior in ("agent_missing", "agents_garbage", "outside_config"):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertEqual(run.outcome, "missing", behavior)
            self.assertIn(run.reason, ("opencode_agent_not_deny_all", "opencode_config_outside_private_home"),
                          behavior)
            self.assertEqual(run.violation, "", behavior)
            self.assert_no_inference()

    def test_a3_a_resolved_allow_after_the_deny_all_is_a_breach(self):
        run, _ = self.adapter("agent_allows_read")
        self.assertEqual(run.violation, "read")
        self.assert_no_inference()

    def test_a3_a13_a_hanging_probe_is_cut_to_the_attempt(self):
        started = time.monotonic()
        run, _ = self.adapter("agents_hang", timeout=4)
        self.assertLess(time.monotonic() - started, 15)
        self.assertNotEqual(run.outcome, "ran")
        self.assert_no_inference()

    def test_a4_any_tool_use_is_a_boundary_violation(self):
        for behavior in ("tool_use", "tool_use_error", "export_tool", "background_wait"):
            run, _ = self.adapter(behavior)
            self.assertTrue(run.violation, behavior)

    def test_a4_a_tool_name_is_bounded(self):
        run, _ = self.adapter("long_tool_name")
        self.assertEqual(run.violation, "unnamed tool")

    def test_a5_an_unauditable_stream_is_never_complete(self):
        for behavior in ("unknown_event", "nonjson_first", "two_sessions"):
            run, _ = self.adapter(behavior)
            self.assertEqual(run.reason, "invalid_event_stream", behavior)
            self.assertFalse(run.completed, behavior)

    def test_a5_a_provider_retry_is_benign(self):
        run, _ = self.adapter("retry_then_pass")
        self.assertEqual((run.completed, run.read_diff, run.violation, run.reason), (True, True, "", ""))

    def test_a7_no_positive_stop_or_no_whole_input_is_never_complete(self):
        cases = ("no_finish", "finish_length", "error_after_stop", "no_session", "export_fail", "export_garbage",
                 "export_finish_length", "export_outcome_failed", "export_truncated", "export_one_byte",
                 "export_files", "export_other_id", "export_no_id", "export_nested_bad", "export_two_users",
                 "partial_read", "stop_then_retry", "finish_wrong_part", "export_answer_before_user",
                 "export_other_agent", "export_unknown_message", "export_text_nonstring")
        control, _ = self.adapter("passed", prompt=b"P" * 60_000 + b"\ntail\n")
        self.assertIsNone(clients.run_failure(control), "the control run should count")
        for behavior in cases:
            run, _ = self.adapter(behavior, prompt=b"P" * 60_000 + b"\ntail\n")
            self.assertIsNotNone(clients.run_failure(run), behavior)

    def test_a7_invalid_export_bytes_are_never_decoded_into_a_match(self):
        prompt = "review \ufffd marker\n".encode()
        control, _ = self.adapter("passed", prompt=prompt)
        self.assertIsNone(clients.run_failure(control))
        run, _ = self.adapter("export_bad_utf8", prompt=prompt)
        self.assertEqual(run.reason, "export_unreadable")

    def test_a7_a_short_pipe_read_fails_even_when_the_export_claims_the_whole_prompt(self):
        prompt = b"P" * 60_000 + b"\ntail\n"
        whole = self.tmp / "whole-prompt.txt"
        whole.write_bytes(prompt)
        os.environ["FAKE_OPENCODE_PROMPT_FILE"] = str(whole)
        run, _ = self.adapter("partial_read", prompt=prompt)
        self.assertIs(run.read_diff, False)
        self.assertEqual(clients.run_failure(run), "diff_not_read")

    def test_a3_a_config_listing_must_name_a_private_source(self):
        for behavior in ("config_empty_sources", "config_empty_path"):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertEqual((run.outcome, run.reason), ("missing", "opencode_config_outside_private_home"), behavior)
            self.assert_no_inference()

    def test_a4_a_breach_after_an_unreadable_line_still_decides(self):
        run, _ = self.adapter("nonjson_then_tool")
        self.assertEqual(run.violation, "bash")

    def test_a5_a_malformed_session_id_is_unverifiable_not_a_crash(self):
        run, _ = self.adapter("bad_session_id")
        self.assertEqual(run.reason, "invalid_event_stream")

    def test_a10_stderr_never_classifies_a_successful_turn(self):
        run, _ = self.adapter("stderr_quota_success")
        self.assertEqual((run.failure, run.completed, clients.run_failure(run)), ("", True, None))

    def test_a10_a_typed_usage_limit_without_a_status_is_quota(self):
        run, _ = self.adapter("quota_typed_no_status")
        self.assertEqual(run.failure, "quota")

    def test_a11_the_version_probe_runs_the_binary_the_turn_runs(self):
        rel = self.tmp / "rel"
        rel.mkdir()
        (rel / "opencode").write_text("#!/bin/sh\necho opencode v1.0.0\n")
        (rel / "opencode").chmod(0o755)
        # Relative to `/`, where the version probe used to run, this entry is the stale one.
        os.environ["PATH"] = f"{rel.relative_to('/')}:{self.bin}:/usr/bin:/bin"
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, str(HERE))
        family, model, _ = clients.CLIENTS["opencode"].snapshot()
        self.assertEqual(family, "deepseek")

    def test_a11_an_unusable_config_override_or_model_refuses(self):
        (self.tmp / "override-dir").mkdir()
        os.environ["OPENCODE_CONFIG"] = str(self.tmp / "override-dir")
        with self.assertRaises(ValueError):
            clients.CLIENTS["opencode"].snapshot()
        os.environ.pop("OPENCODE_CONFIG")
        for model in (123, "deepseek/x\nP1 injected", "x" * 300):
            path = self.config_home / "opencode" / "opencode.json"
            path.write_text(json.dumps({"model": model}))
            with self.assertRaises(ValueError, msg=repr(model)[:40]):
                clients.CLIENTS["opencode"].snapshot()

    def test_a7_the_export_must_end_in_the_answer_the_stream_finished(self):
        run, _ = self.adapter("export_stale_message")
        self.assertEqual(run.reason, "export_session_mismatch")

    def test_a4_a_tool_left_running_at_a_timeout_is_a_breach(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        run, _ = self.adapter("tool_running_hang", timeout=8)
        self.assertEqual((run.outcome, run.violation), ("timeout", "read"))

    def test_a11_a_provider_alias_is_judged_by_its_upstream_model(self):
        write_home(self.config_home, self.data_home, "gw/review",
                   table={"models": {"review": {"id": "claude-sonnet-4-6"}}})
        family, model, _ = clients.CLIENTS["opencode"].snapshot()
        self.assertEqual((family, model), ("claude", "gw/review"))
        write_home(self.config_home, self.data_home, "gw/deepseek-review",
                   table={"models": {"deepseek-review": {"id": "claude-sonnet-4-6"}}})
        self.assertIsNone(clients.CLIENTS["opencode"].snapshot()[0])

    def test_a20_a_disabled_provider_is_never_used(self):
        for extra in ({"disabled_providers": ["deepseek"]}, {"enabled_providers": ["openai"]},
                      {"disabled_providers": ["deep*"]}):
            write_home(self.config_home, self.data_home, **extra)
            with self.assertRaises(clients.Unavailable, msg=str(extra)):
                clients.CLIENTS["opencode"].snapshot()
        write_home(self.config_home, self.data_home, enabled_providers=["deep*"])
        self.assertEqual(clients.CLIENTS["opencode"].snapshot()[0], "deepseek")
        # Two files that each enable another provider: refused, never the last one alone.
        (self.config_home / "opencode" / "opencode.jsonc").write_text(json.dumps({"enabled_providers": ["openai"]}))
        write_home(self.config_home, self.data_home, enabled_providers=["deepseek"])
        with self.assertRaises(clients.Unavailable):
            clients.CLIENTS["opencode"].snapshot()

    def test_a11_an_opencode_2_model_id_alias_and_conflicting_ids(self):
        write_home(self.config_home, self.data_home, "gw/deepseek-review",
                   table={"models": {"deepseek-review": {"modelID": "claude-sonnet-4-6"}}})
        self.assertEqual(clients.CLIENTS["opencode"].snapshot()[0], None)  # name and upstream disagree
        write_home(self.config_home, self.data_home, "gw/review",
                   table={"models": {"review": {"modelID": "claude-sonnet-4-6"}}})
        self.assertEqual(clients.CLIENTS["opencode"].snapshot()[0], "claude")
        run, meta = self.adapter()
        self.assertEqual(meta["model"], "gw/claude-sonnet-4-6")

    def test_a5_an_empty_message_id_is_unverifiable(self):
        run, _ = self.adapter("empty_message_id")
        self.assertEqual(run.reason, "invalid_event_stream")

    def test_a7_a_turn_continued_after_the_output_limit_counts(self):
        run, _ = self.adapter("length_continued")
        self.assertEqual((run.completed, run.read_diff, run.reason, run.violation), (True, True, "", ""))
        run, _ = self.adapter("synthetic_out_of_place")
        self.assertEqual(run.reason, "export_unreadable")

    def test_a7_the_export_is_read_from_the_streamed_session(self):
        self.adapter()
        self.assertTrue(self.read("export_sid").startswith("sx_fake_"))
        self.assertEqual(self.read("probes").splitlines()[-1], "export")

    def test_a10_typed_errors_choose_the_failure_class(self):
        for behavior, failure in (("quota", "quota"), ("billing", "quota"), ("auth", "auth"), ("auth_type", "auth"),
                                  ("quota_stderr", "quota"), ("auth_after_stop", "auth"),
                                  ("unclassified_error", ""), ("text_quota_then_error", "")):
            run, _ = self.adapter(behavior)
            self.assertEqual(run.failure, failure, behavior)

    def test_a10_a_stop_then_a_hang_keeps_the_verdict(self):
        run, meta = self.adapter("stop_then_hang", timeout=8)
        self.assertEqual((run.outcome, run.completed, run.read_diff), ("timeout", True, True))
        self.assertTrue(meta.get("transport_tail_timeout"))
        self.assertIn('"status": "passed"', run.answer)

    def test_a11_the_launched_model_has_no_variant(self):
        self.model("openai/gpt-5.2#sonnet")
        run, meta = self.adapter()
        self.assertEqual(meta["model"], "openai/gpt-5.2")
        self.assertEqual(self.argv()[self.argv().index("-m") + 1], "openai/gpt-5.2#sonnet")

    def test_a11_an_exported_model_other_than_the_launched_one_is_a_mismatch(self):
        run, _ = self.adapter("export_model_switch")
        self.assertEqual(run.reason, "model_mismatch")

    def test_a11_broken_override_json_refuses(self):
        override = self.tmp / "override.json"
        override.write_text("{not json")
        os.environ["OPENCODE_CONFIG"] = str(override)
        with self.assertRaises((OSError, ValueError)):
            clients.CLIENTS["opencode"].snapshot()

    def test_a14_an_interrupt_during_the_turn_kills_the_group_and_cleans_up(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        old = signal.signal(signal.SIGALRM, lambda *_: clients.interrupt())
        self.addCleanup(signal.signal, signal.SIGALRM, old)
        signal.setitimer(signal.ITIMER_REAL, 3.0)
        try:
            with self.assertRaises(clients.Interrupted):
                self.adapter("hang", timeout=30)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        child = int((self.state / "hang_child_pid").read_text())
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and alive(child):
            time.sleep(0.1)
        self.assertFalse(alive(child), "the hanging child outlived the interrupt")
        self.assertEqual(self.roots(), [])

    def test_a14_concurrent_turns_overlap_in_their_own_roots(self):
        client = clients.CLIENTS["opencode"]
        family, model, snap = client.snapshot()
        results = {}

        def one(tag):
            packet = clients.Packet(prompt=f"PROMPT {tag}\n".encode(), schema=SCHEMA)
            context = clients.Context("claude", "review", packet=packet, deadline=time.monotonic() + 60)
            results[tag] = client.run(snap, "", str(self.repo), "", 30, {}, context)

        self.behave("slow_pass")
        threads = [threading.Thread(target=one, args=(tag,)) for tag in ("a", "b", "c")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)
        self.assertEqual(sorted(results), ["a", "b", "c"])
        for tag, run in results.items():
            self.assertEqual((run.completed, run.read_diff), (True, True), tag)
        roots = self.read("roots").split()
        self.assertEqual(len(roots), 3)
        self.assertEqual(len(set(roots)), 3, roots)
        spans = [line.split() for line in self.read("spans").splitlines()]
        starts = sorted(float(v) for k, v in spans if k == "start")
        ends = sorted(float(v) for k, v in spans if k == "end")
        self.assertLess(starts[-1], ends[0], "the three turns never overlapped")
        self.assertEqual(self.roots(), [])

    def test_a14_concurrent_turns_use_their_own_roots(self):
        client = clients.CLIENTS["opencode"]
        family, model, snap = client.snapshot()
        results = {}

        def one(tag):
            packet = clients.Packet(prompt=f"PROMPT {tag}\n".encode(), schema=SCHEMA)
            context = clients.Context("claude", "review", packet=packet, deadline=time.monotonic() + 60)
            results[tag] = client.run(snap, "", str(self.repo), "", 30, {}, context)

        self.behave("passed")
        threads = [threading.Thread(target=one, args=(tag,)) for tag in ("a", "b", "c")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)
        self.assertEqual(sorted(results), ["a", "b", "c"])
        for tag, run in results.items():
            self.assertEqual((run.completed, run.read_diff), (True, True), tag)
        self.assertEqual(self.roots(), [])

    def test_a17_bytes_reach_stdin_unchanged_past_the_argument_limit(self):
        prompt = b"head\r\n" + b"+line of a large packet\r\n" * 10_000 + b"tail-marker\n"
        self.assertGreater(len(prompt), 131_072)
        run, _ = self.adapter(prompt=prompt)
        self.assertEqual((self.state / "opencode_stdin").read_bytes(), prompt)
        self.assertEqual((run.completed, run.read_diff), (True, True))

    def test_relative_path_entries_are_not_used(self):
        write_fake(self.tmp / "rel")
        os.environ["PATH"] = "rel:/usr/bin:/bin"
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, str(HERE))
        client = clients.CLIENTS["opencode"]
        packet = clients.Packet(prompt=b"x\n", schema=SCHEMA)
        context = clients.Context("claude", "review", packet=packet, deadline=time.monotonic() + 30)
        run = client.run(("deepseek/deepseek-v4-flash", None, None, None), "", str(self.repo), "", 10, {}, context)
        self.assertEqual((run.outcome, run.reason), ("missing", "opencode_not_installed"))


class ControllerAttempt(OpenCodeCase):
    def test_a16_a_passing_attempt_has_the_packet_payload_fields(self):
        payload, rc = self.attempt()
        self.assertEqual(rc, 0, payload)
        self.assertEqual((payload["reviewer"], payload["status"], payload["reviewer_family"], payload["provider"],
                          payload["model"], payload["native_skill_binding"]),
                         ("opencode", "passed", "deepseek", "deepseek", "deepseek/deepseek-v4-flash",
                          "not_requested"))
        self.assertEqual([item["concern"] for item in payload["concern_results"]], ["correctness", "safety"])

    def test_a1_the_prompt_carries_the_schema_and_sentinels(self):
        payload, rc = self.attempt(mode="challenge")
        stdin = (self.state / "opencode_stdin").read_bytes().decode()
        self.assertTrue(stdin.startswith("Adversarially challenge"))
        self.assertIn('"required":["status","concern_results","findings"]', stdin)
        self.assertRegex(stdin, r"\nOPENCODE_REVIEW_DIFF_[0-9a-f]{32}_BEGIN\n")
        self.assertIn(DIFF.decode(), stdin)
        self.assertEqual(rc, 0, payload)

    def test_a4_a6_a_boundary_violation_is_terminal(self):
        for behavior in ("tool_use", "agent_allows_read", "background_wait"):
            payload, rc = self.attempt(behavior)
            self.assert_stop(payload, rc, "tool_boundary_violation")
            self.assertTrue(payload.get("attempted_tool"), behavior)

    def test_a3_a_probe_that_cannot_answer_falls_back(self):
        for behavior in ("agent_missing", "outside_config"):
            payload, rc = self.attempt(behavior)
            self.assert_stop(payload, rc, "capability_missing", cascade=True)

    def test_a7_unverifiable_turns_stop_fallback(self):
        control, rc = self.attempt("passed")
        self.assertEqual((rc, control["status"]), (0, "passed"), control)
        for behavior in ("unknown_event", "no_finish", "export_truncated", "export_other_id", "export_fail",
                         "export_nested_bad", "partial_read", "no_session"):
            payload, rc = self.attempt(behavior, packet=b"diff --git a/x b/x\n+" + b"x" * 60_000 + b"\n")
            self.assert_stop(payload, rc, "transport_unverifiable")

    def test_a8_malformed_answers(self):
        payload, rc = self.attempt("concern_cascade")
        self.assert_stop(payload, rc, "invalid_model_output")
        self.assertTrue(payload["concern_evidence"])
        payload, rc = self.attempt("prose_finding", mode="challenge")
        self.assert_stop(payload, rc, "invalid_model_output")
        self.assertTrue(payload["concern_evidence"])
        payload, rc = self.attempt("clean_prose", mode="challenge")
        self.assert_stop(payload, rc, "invalid_model_output", cascade=True)

    def test_a8_a_prose_finding_is_never_retried(self):
        payload, rc = self.attempt("prose_finding_then_pass")
        self.assert_stop(payload, rc, "invalid_model_output")
        self.assertEqual(self.read("runs"), "1")

    def test_a8_a_clean_prose_review_reply_is_tried_once_more(self):
        payload, rc = self.attempt("clean_prose_then_pass")
        self.assertEqual((rc, payload["status"]), (0, "passed"), payload)
        self.assertEqual(self.read("runs"), "2")

    def test_a8_a_fenced_answer_is_read(self):
        payload, rc = self.attempt("fenced_findings")
        self.assertEqual((rc, payload["status"], len(payload["findings"])), (0, "findings", 1), payload)

    def test_a8_a_finding_said_before_quota_holds_the_lane(self):
        payload, rc = self.attempt("quota")
        self.assert_stop(payload, rc, "quota", cascade=True)
        payload, rc = self.attempt("finding_then_quota")
        self.assert_stop(payload, rc, "quota")
        self.assertTrue(payload["concern_evidence"])

    def test_a8_a_repeated_key_cannot_hide_a_finding(self):
        payload, rc = self.attempt("dup_keys")
        self.assert_stop(payload, rc, "invalid_model_output")
        self.assertTrue(payload["concern_evidence"])

    def test_a8_prose_before_a_quota_holds_the_lane(self):
        payload, rc = self.attempt("prose_then_quota")
        self.assert_stop(payload, rc, "quota")
        self.assertTrue(payload["concern_evidence"])
        # The stop says why without relaying the prose itself.
        excerpt = json.dumps(payload.get("concern_excerpt", []))
        self.assertIn("unclear prose", excerpt)
        self.assertNotIn("power outage", excerpt)
        payload, rc = self.attempt("prose_finding", mode="challenge")
        self.assertIn("unclear prose", json.dumps(payload.get("concern_excerpt", [])))

    def test_a8_a_long_or_nested_answer_is_judged_quickly_and_structured(self):
        for behavior in ("long_garbage", "nested_answer"):
            self.reset()
            started = time.monotonic()
            payload, rc = self.attempt(behavior, mode="challenge")
            self.assertLess(time.monotonic() - started, 20, behavior)
            self.assert_stop(payload, rc, "invalid_model_output")
            self.assertTrue(payload["concern_evidence"], behavior)

    def test_a8_prose_in_an_earlier_step_survives_a_clean_final_reply(self):
        payload, rc = self.attempt("prose_then_clean_prose")
        self.assert_stop(payload, rc, "invalid_model_output")
        self.assertTrue(payload["concern_evidence"])
        self.assertEqual(self.read("runs"), "1")

    def test_a8_a_repeated_findings_key_before_a_quota_holds_the_lane(self):
        payload, rc = self.attempt("dup_findings_then_quota")
        self.assert_stop(payload, rc, "quota")
        self.assertTrue(payload["concern_evidence"])

    def test_a13_a_dotted_answer_is_judged_quickly(self):
        started = time.monotonic()
        payload, rc = self.attempt("dotted_answer", mode="challenge")
        self.assertLess(time.monotonic() - started, 15)
        self.assert_stop(payload, rc, "invalid_model_output")
        self.assertTrue(payload["concern_evidence"])

    def test_a13_the_version_probe_is_capped_whatever_the_budget(self):
        limits = []
        adapters = gate.load_review_clients()  # the copy the controller runs
        real = adapters.opencode_version

        def probe(limit=clients.OPENCODE_PROBE_TIMEOUT):
            limits.append(limit)
            return real(limit)

        with mock.patch.object(adapters, "opencode_version", probe):
            payload, rc = self.attempt("passed", timeout=120, deadline=200, mode="challenge")
        self.assertEqual(rc, 0, payload)
        self.assertEqual(len(limits), 1)
        self.assertLessEqual(limits[0], clients.OPENCODE_PROBE_TIMEOUT)

    def test_a7_a_timed_out_session_that_cannot_be_audited_never_falls_back(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        payload, rc = self.attempt("hang_export_fail", timeout=8)
        self.assert_stop(payload, rc, "transport_unverifiable")

    def test_a8_scanned_text_keeps_whole_locators_and_stays_bounded(self):
        line = "x" * 189 + " foo.py:1982 breaks"
        self.assertNotIn("foo.py:1", gate.opencode_scanned(line))
        self.assertIn("foo.py:1982", gate.opencode_scanned("a foo.py:1982 breaks"))
        started = time.monotonic()
        self.assertEqual(len(gate.opencode_scanned("a\n" * 3_000_000).splitlines()), gate.OPENCODE_SCAN_LINES)
        self.assertLess(time.monotonic() - started, 2)

    def test_a8_a_repeated_key_answer_shows_its_finding_in_the_excerpt(self):
        payload, rc = self.attempt("dup_findings_then_quota")
        # The shared excerpt withholds text and names the severity it saw.
        self.assertIn("P1", json.dumps(payload.get("concern_excerpt", [])))

    def test_a7_an_error_after_the_stop_is_unverifiable_and_not_retried(self):
        payload, rc = self.attempt("error_after_stop")
        self.assert_stop(payload, rc, "transport_unverifiable")
        self.assertEqual(self.read("runs"), "1")

    def test_a10_an_export_timeout_reports_no_transport_exit(self):
        payload, rc = self.attempt("export_hang", timeout=40)
        self.assert_stop(payload, rc, "timeout", cascade=True)
        self.assertNotIn("transport_exit_code", payload)
        self.assertEqual(self.roots(), [])

    def test_a20_a_missing_binary_is_unavailable(self):
        os.environ["PATH"] = "/usr/bin:/bin"
        payload, rc = self.attempt()
        self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                         ("opencode_not_installed", "client_unavailable", True))

    def test_a10_transport_failures(self):
        expected = {"quota": ("opencode_quota", "quota", True),
                    "auth": ("opencode_auth_unavailable", "provider_unavailable", True),
                    "auth_after_stop": ("opencode_auth_unavailable", "provider_unavailable", True),
                    "unclassified_error": ("opencode_run_failed", "local_tool_failure", False),
                    "text_quota_then_error": ("opencode_run_failed", "local_tool_failure", False),
                    "signal": ("opencode_process_interrupted", "operator_interrupt", False),
                    "version_signal": ("opencode_review_terminated", "operator_interrupt", False),
                    "unavailable": ("client_version_unsupported", "client_unavailable", True)}
        for behavior, (reason, code, cascade) in expected.items():
            self.reset()
            payload, rc = self.attempt(behavior, mode="challenge")
            self.assertEqual((payload.get("reason"), payload.get("reason_code"), payload.get("cascade_eligible")),
                             (reason, code, cascade), behavior)
            self.assertNotIn("transport_run_dir", payload, behavior)

    def test_a10_a_timeout_falls_back_and_keeps_nothing(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        payload, rc = self.attempt("hang", timeout=6)
        self.assert_stop(payload, rc, "timeout", cascade=True)
        self.assertEqual(payload["reason"], "opencode_timeout")
        self.assertNotIn("transport_run_dir", payload)

    def test_a10_a_stop_then_a_hang_is_credited(self):
        payload, rc = self.attempt("stop_then_hang", timeout=8)
        self.assertEqual((rc, payload["status"], payload.get("transport_tail_timeout")), (0, "passed", True), payload)

    def test_a11_the_launched_model_decides_the_family(self):
        for model in ("openai/claude-opus-5", "custom-gw/claude-sonnet-5"):
            self.model(model)
            self.reset()
            payload, rc = self.attempt(implementer="claude")
            self.assertEqual((payload["reason_code"], payload["cascade_eligible"]),
                             ("same_family_as_implementer", True), model)
            self.assert_no_inference()
        self.model("mystery/llama-x")
        payload, rc = self.attempt(implementer="claude")
        self.assertEqual(payload["reason_code"], "missing_or_unmapped_reviewer_family")
        self.assert_no_inference()
        self.model("openai/gpt-5.2#sonnet")
        payload, rc = self.attempt(implementer="claude")
        self.assertEqual((rc, payload["reviewer_family"], payload["model"], payload["provider"]),
                         (0, "openai", "openai/gpt-5.2", "openai"), payload)

    def test_a11_an_exported_model_switch_is_a_binding_mismatch(self):
        payload, rc = self.attempt("export_model_switch")
        self.assert_stop(payload, rc, "binding_mismatch")

    def test_a11_an_unreadable_config_falls_back(self):
        (self.config_home / "opencode" / "opencode.json").write_text("{broken")
        payload, rc = self.attempt()
        self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                         ("opencode_home_preferences_unreadable", "capability_missing", True))

    def test_a12_owner_skills_are_unavailable_without_a_tool(self):
        profile = dict(PROFILE, selected_skills=[{"name": "code-review"}, {"name": "python-service-dev"}])
        with mock.patch.object(gate, "run", return_value=subprocess.CompletedProcess([], 0, b"", b"")):
            payload, rc = self.attempt(profile=profile, skills=["python-service-dev"])
        self.assertEqual((rc, payload["native_skill_binding"]), (0, "unavailable"), payload)
        stdin = (self.state / "opencode_stdin").read_bytes().decode()
        head = stdin.split("REVIEW PROFILE", 1)[0]
        self.assertNotIn("python-service-dev", head)
        self.assertNotIn("skill", head.lower())
        self.reset()
        with mock.patch.object(gate, "run", return_value=subprocess.CompletedProcess([], 1, b"", b"")):
            payload, rc = self.attempt(profile=profile, skills=["python-service-dev"])
        self.assert_stop(payload, rc, "binding_mismatch")
        self.assert_no_inference()

    def test_a13_setup_and_turn_end_by_the_deadline(self):
        started = time.monotonic()
        payload, rc = self.attempt("version_hang", timeout=30, deadline=16)
        self.assertLess(time.monotonic() - started, 25)
        self.assertEqual(payload["status"], "inconclusive")
        self.assert_no_inference()

    def test_a14_sigterm_to_the_controller_stops_opencode(self):
        env = dict(os.environ, FAKE_OPENCODE_BEHAVIOR="hang", REVIEW_GATE_TEST_HANG_SECONDS="60")
        packet_path = self.tmp / "packet.diff"
        packet_path.write_bytes(DIFF)
        profile_path = self.tmp / "profile.json"
        profile_path.write_text(json.dumps(PROFILE))
        code = (
            "import argparse, importlib.util, sys, time\n"
            "from pathlib import Path\n"
            f"spec = importlib.util.spec_from_file_location('g', {str(HERE / 'review_gate.py')!r})\n"
            "g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)\n"
            "args = argparse.Namespace(mode='review', implementer_family='claude', host_remediation_attempted=False, "
            f"cwd={str(self.repo)!r}, review_harness=False, challenge_classes=None)\n"
            f"done = g.packet_attempt(Path({str(HERE)!r}), 'opencode', args, Path({str(packet_path)!r}), "
            f"Path({str(profile_path)!r}), 60, time.monotonic() + 120, Path({str(HERE.parent.parent)!r}), [])\n"
            "sys.stdout.write(done.stdout.decode())\n"
        )
        proc = subprocess.Popen([sys.executable, "-c", code], env=env, stdout=subprocess.PIPE, text=True)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and not (self.state / "hang_child_pid").exists():
            time.sleep(0.1)
        proc.send_signal(signal.SIGTERM)
        out, _ = proc.communicate(timeout=30)
        self.assertEqual(json.loads(out)["reason_code"], "operator_interrupt")
        child = int((self.state / "hang_child_pid").read_text())
        time.sleep(0.5)
        self.assertFalse(alive(child))
        self.assertEqual(self.roots(), [])

    def test_a17_the_prompt_cap_and_text_check(self):
        with mock.patch.object(gate, "PACKET_PROMPT_LIMIT", 4_000):
            payload, rc = self.attempt(packet=b"diff --git a/x b/x\n" + b"+" * 5_000 + b"\n")
        self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                         ("packet_too_large", "invalid_input", False))
        self.assert_no_inference()
        for packet in (b"diff --git a/x b/x\n+\xff\n", b"diff --git a/x b/x\n+\x00\n"):
            payload, rc = self.attempt(packet=packet)
            self.assertEqual((payload["reason_code"], payload["cascade_eligible"]), ("invalid_input", False), packet)
            self.assert_no_inference()

    def test_a17_a_packet_at_the_packet_cap_fits_the_real_prompt_cap(self):
        packet = b"diff --git a/x b/x\n" + b"+" * 199_000 + b"\n"
        payload, rc = self.attempt(packet=packet)
        self.assertEqual(rc, 0, payload)
        self.assertGreater(len((self.state / "opencode_stdin").read_bytes()), 199_000)

    def test_a17_a_crlf_packet_over_the_argument_limit_passes(self):
        packet = b"diff --git a/x b/x\r\n" + b"+line\r\n" * 25_000 + b"END_OF_PACKET_MARKER\n"
        self.assertGreater(len(packet), 131_072)
        payload, rc = self.attempt(packet=packet)
        self.assertEqual(rc, 0, payload)
        self.assertIn(packet, (self.state / "opencode_stdin").read_bytes())


class Retired(unittest.TestCase):
    def test_a15_the_opencode_wrapper_and_its_helpers_are_gone(self):
        gone = ("opencode_review.sh", "parse_opencode_review.py", "egress_schema.py",
                "test_parse_opencode_review.sh", "test_opencode_review_retry.sh",
                "test_opencode_review_concurrency.sh", "test_egress_schema.sh")
        for name in gone:
            self.assertFalse((HERE / name).exists(), name)
        # Kimi's wrapper and its helpers went in slice 8c (test_kimi_packet.py).
        self.assertIn("opencode", gate.PACKET_CLIENTS)
        paths = [*HERE.glob("*.py"), *HERE.glob("*.sh"), HERE / "AGENTS.md", HERE.parent / "SKILL.md",
                 HERE.parent / "agents" / "openai.yaml", *(HERE.parent / "references").glob("*.md"),
                 REPO / "Makefile", REPO / "scripts" / "select-affected-tests.py",
                 REPO / "scripts" / "check-repo-hygiene.py", REPO / "scripts" / "test_lane_isolation.py",
                 REPO / "skills" / "skill-extraction-workflow" / "references" / "dual-track-review-gate.md"]
        for path in paths:
            if path.name == "test_opencode_packet.py":
                continue
            text = path.read_text()
            for name in gone:
                self.assertNotIn(name, text, f"{path.relative_to(REPO)} still names {name}")


if __name__ == "__main__":
    unittest.main()
