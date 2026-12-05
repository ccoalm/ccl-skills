"""Agent Client Protocol (ACP) transport for review_diff_clients.py.

Drives one reviewer agent over JSON-RPC 2.0 on its stdio (ACP protocol
version 1): initialize, session/new, an optional session/set_mode, then one
session/prompt. While the turn runs, the agent's thoughts, tool calls and
message text stream into a private Markdown transcript the caller can follow.

The client advertises no file-system or terminal capability, refuses every
permission request and answers every other agent-to-client request with
"method not found". Agents read their working directory without asking, so a
refusal only stops a shell, an edit, a fetch or a read outside the copy. That
is one layer of the read-only boundary, not all of it: some agents write
without asking, so the caller also runs the agent in a scratch copy and checks
the copy and the candidate afterwards. A timed-out, cancelled, crashed or
garbled turn carries no answer.

With `packet` (packet input for the packet controller) the prompt is sent as
is, there is no follow-up turn, every tool call, permission request or other
agent request is recorded for the caller to judge, the JSON-RPC error code is
kept, every streamed message chunk is returned whatever the outcome, and
after the turn the agent's output is read until it exits, so a message sent
after the response is still seen and the agent's own exit status is known.
"""
# Loaded by path and never registered in sys.modules, so no string annotations
# (and no `from __future__ import annotations`) in dataclasses here.
import json
import os
import queue
import re
import select
import signal
import subprocess
import threading
import time
from contextlib import nullcontext
from dataclasses import dataclass, field
from typing import Callable, Optional

PROTOCOL_VERSION = 1
LINE_LIMIT = 8 * 1024 * 1024  # one JSON-RPC message; a longer line voids the stream
QUEUE_LIMIT = 32  # messages read ahead of the client; the reader waits beyond that
TOOL_LIMIT = 10000  # tool calls tracked for read evidence; calls beyond that are not tracked
READ_LIMIT = 16 * 1024 * 1024  # characters of read output kept per call; a longer one is not kept
READ_TOTAL = 64 * 1024 * 1024  # characters of read output kept per prompt; beyond that nothing more is kept
ANSWER_LIMIT = 1024 * 1024  # characters of answer; a longer answer voids the turn
TRANSCRIPT_LIMIT = 8 * 1024 * 1024  # bytes written to the live transcript
STDERR_LIMIT = 20000  # bytes of the agent's stderr kept for diagnostics (the tail)
CANCEL_GRACE = 5  # seconds an agent gets to wind down after session/cancel
PACKET_GRACE = 3  # packet input: seconds an agent gets to exit after its turn, and to wind down after a cancel
SAID_LIMIT = 1024 * 1024  # characters of streamed message text kept for the caller (packet input)
# Never `reject_always`: a remembered refusal would outlive the review in the
# agent's own settings. Without `reject_once` the request is cancelled instead.
REJECT_KIND = "reject_once"
METHOD_NOT_FOUND = -32601
BOUNDARY_NOTE = ("This review has no shell, no command execution, no file edits and no network: "
                 "such requests are refused. Use only reading and search tools.")
# Some agents end the turn without an answer when a request is refused (an
# empty `end_turn`, or a `cancelled` nobody sent). They get one follow-up.
FOLLOW_UP = ("Your last tool request was refused: this review has no shell, no command execution, "
             "no file edits and no network. Do not request them again. Using what you have read, "
             "give your final answer now, in the output format given earlier.")
# C0 controls other than tab and newline, DEL and C1 controls. The transcript is
# followed in a terminal, so reviewer text must not carry escape sequences.
CONTROL = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f]")


@dataclass
class Outcome:
    """One ACP turn. outcome: ran, timeout, missing (could not start) or
    ineligible (accept_model refused the session's model before the prompt)."""
    outcome: str
    returncode: Optional[int] = None
    answer: str = ""
    stderr: str = ""
    model: str = ""
    reason: str = ""
    reads: list = field(default_factory=list)  # {"paths", "output"} of read tool calls that completed
    # Packet input only.
    said: str = ""  # every message chunk the agent streamed, on every outcome
    stop: str = ""  # the turn's stopReason
    session: str = ""  # the session id session/new returned
    calls: list = field(default_factory=list)  # tools the agent called or asked for, in order
    prompted: bool = False  # session/prompt was sent
    exit: Optional[int] = None  # the agent's own exit status after the turn; None when it was killed
    code: Optional[int] = None  # the JSON-RPC error code of a refused request
    stage: str = ""  # the request that failed: initialize, session/new or session/prompt
    overflow: bool = False  # streamed message text went past SAID_LIMIT; `said` keeps its first part


class AgentGone(Exception):
    """The agent closed its stdout or its stdin pipe broke."""


class ProtocolError(Exception):
    """The agent sent something that is not ACP; the stream can't be trusted."""


class RpcError(Exception):
    """The agent answered one of our requests with a JSON-RPC error."""

    def __init__(self, message: str, code=None):
        super().__init__(message)
        self.code = code if isinstance(code, int) and not isinstance(code, bool) else None


class Expired(Exception):
    """The attempt's deadline passed."""


def clean(text: str) -> str:
    return CONTROL.sub("", text)


def permission_outcome(options: list) -> dict:
    """The answer to every session/request_permission: a refusal.

    Uses the agent's own reject option id. With no reject option on offer the
    request is cancelled, which ACP defines as not granted."""
    for option in options:
        if isinstance(option, dict) and option.get("kind") == REJECT_KIND and isinstance(option.get("optionId"), str):
            return {"outcome": "selected", "optionId": option["optionId"]}
    return {"outcome": "cancelled"}


class AnswerState:
    """The agent's message text after its last tool call.

    Agents narrate between tool calls ("let me read the diff"); only the
    message after the last tool call is the answer."""

    def __init__(self):
        self.tool_call()

    def tool_call(self) -> None:
        self.parts, self.size, self.overflow = [], 0, False

    def message(self, text: str) -> None:
        if self.size + len(text) > ANSWER_LIMIT:
            self.overflow = True  # never cut: a cut answer could read as a verdict
            return
        self.parts.append(text)
        self.size += len(text)

    def answer(self) -> str:
        return "".join(self.parts)


class Transcript:
    """A private Markdown log of the turn, flushed per event so it can be followed."""

    def __init__(self, path: Optional[str]):
        self.fh, self.written, self.last = None, 0, None
        if path:
            # The caller may have created it already (empty, mode 600) so a follower can open it.
            flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
            try:
                # errors="replace": a lone surrogate from the agent's JSON must not end the transcript
                self.fh = os.fdopen(os.open(path, flags, 0o600), "w", encoding="utf-8", errors="replace")
            except OSError:
                self.fh = None  # no transcript; the review itself goes on

    def write(self, text: str, block: Optional[str] = None) -> None:
        """Append text; `block` starts a new labelled section when the kind changes."""
        if self.fh is None or self.written >= TRANSCRIPT_LIMIT:
            return
        if block and block != self.last:
            text = f"\n\n**{block}**\n\n" + text
        self.last = block
        data = clean(text).encode("utf-8", "replace")
        if self.written + len(data) >= TRANSCRIPT_LIMIT:
            data = data[: TRANSCRIPT_LIMIT - self.written] + b"\n\n[transcript truncated]\n"
        self.written += len(data)
        try:
            self.fh.write(data.decode("utf-8", "ignore"))
            self.fh.flush()
        except (OSError, ValueError):
            self.fh = None  # a full disk ends the transcript, never the review

    def line(self, text: str) -> None:
        self.write(f"\n{text}\n")
        self.last = None

    def close(self) -> None:
        if self.fh is not None:
            try:
                self.fh.close()
            except OSError:
                pass
            self.fh = None


class Connection:
    """JSON-RPC over the agent's stdio. Reads arrive through a bounded,
    thread-fed queue and writes wait on select, so every wait honors the
    attempt's deadline.

    The pipes are unbuffered and read with os.read: a buffered reader holds a
    lock across its blocking read, so closing it while a child the agent left
    behind still holds the pipe would hang the run. Each reader thread holds its
    pipe object, so the pipe cannot be closed under it by garbage collection."""

    def __init__(self, proc, transcript: Transcript, answer: AnswerState, packet: bool = False):
        self.proc, self.transcript, self.answer, self.packet = proc, transcript, answer, packet
        self.lines = queue.Queue(maxsize=QUEUE_LIMIT)
        self.stopping = threading.Event()
        self.next_id = 0
        self.denied = 0
        self.deadline = time.monotonic()
        self.session = None  # set by session/new; until then nothing is ours
        self.early = []  # (sessionId, update) of model updates sent before session/new answered
        self.models = []  # models the agent switched to during the turn
        self.tools = {}  # toolCallId -> {"kind", "paths", "status", "content", "raw"}, read evidence
        self.kept = 0  # characters of read output held in self.tools
        self.said, self.said_size, self.said_overflow = [], 0, False  # every message chunk (packet input)
        self.calls = []  # tools called or asked for, whatever session they name (packet input)
        os.set_blocking(proc.stdin.fileno(), False)
        self.reader = threading.Thread(target=self._read, args=(proc.stdout,), daemon=True)
        self.reader.start()

    def _put(self, item) -> bool:
        while not self.stopping.is_set():
            try:
                self.lines.put(item, timeout=0.5)
                return True
            except queue.Full:
                continue
        return False

    def _read(self, pipe) -> None:
        pending = b""
        try:
            while True:
                chunk = os.read(pipe.fileno(), 65536)
                if not chunk:
                    break
                pending += chunk
                *lines, pending = pending.split(b"\n")
                for line in lines + [pending]:
                    if len(line) > LINE_LIMIT:
                        self._put(("too_long", None))
                        return
                for line in lines:
                    if not self._put(("line", line)):
                        return
        except (OSError, ValueError):
            pass
        if pending.strip():
            self._put(("line", pending))
        self._put(("eof", None))

    def send(self, message: dict, deadline: Optional[float] = None) -> None:
        """Write one message, giving up (Expired) at the deadline: an agent that
        stops reading its stdin must not hold the run past its timeout."""
        deadline = self.deadline if deadline is None else deadline
        message["jsonrpc"] = "2.0"
        data = memoryview((json.dumps(message) + "\n").encode("utf-8"))
        try:
            fd = self.proc.stdin.fileno()
            while data:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise Expired()
                if not select.select([], [fd], [], min(left, 1.0))[1]:
                    continue
                try:
                    data = data[os.write(fd, data):]
                except BlockingIOError:
                    continue
        except (OSError, ValueError) as exc:
            raise AgentGone(f"agent stdin closed: {exc}") from exc

    def notify(self, method: str, params: dict, deadline: Optional[float] = None) -> None:
        self.send({"method": method, "params": params}, deadline)

    def request(self, method: str, params: dict, deadline: float) -> dict:
        self.deadline = deadline
        self.next_id += 1
        wanted = self.next_id
        self.send({"id": wanted, "method": method, "params": params})
        while True:
            message = self.receive(deadline)
            if message.get("method") is not None:
                self.handle(message)
            elif message.get("id") == wanted:
                if message.get("error") is not None:
                    error = message["error"] if isinstance(message["error"], dict) else {}
                    raise RpcError(f"{method}: {error.get('message', 'error')} ({error.get('code')})",
                                   error.get("code"))
                result = message.get("result")
                if not isinstance(result, dict):
                    raise ProtocolError(f"{method}: result is not an object")
                return result
            # A response to an id we never sent or no longer wait for: ignore.

    def receive(self, deadline: float) -> dict:
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise Expired()
            try:
                kind, line = self.lines.get(timeout=min(left, 1.0))
            except queue.Empty:
                continue
            if kind == "eof":
                raise AgentGone("agent closed its output")
            if kind == "too_long":
                raise ProtocolError(f"a message longer than {LINE_LIMIT} bytes")
            if not line.strip():
                continue
            try:
                message = json.loads(line.decode("utf-8"), object_pairs_hook=_unique if self.packet else None)
            except (UnicodeDecodeError, ValueError, RecursionError):
                raise ProtocolError("a line that is not JSON, or one with a repeated key") from None
            if not isinstance(message, dict):
                raise ProtocolError("a JSON-RPC message that is not an object")
            return message

    def ours(self, params: dict) -> bool:
        return self.session is not None and params.get("sessionId") == self.session

    def handle(self, message: dict) -> None:
        """A notification or a request from the agent."""
        method, params = message.get("method"), message.get("params")
        params = params if isinstance(params, dict) else {}
        if message.get("id") is None:  # a notification
            update = params.get("update")
            if method == "session/update" and isinstance(update, dict):
                if (self.packet and not self.ours(params)
                        and update.get("sessionUpdate") in ("tool_call", "tool_call_update")):
                    self.note_call(update.get("title") or update.get("kind") or update.get("toolCallId"))
                if self.ours(params):
                    self.update(update)
                elif (self.session is None and update.get("sessionUpdate") == "config_option_update"
                      and len(self.early) < QUEUE_LIMIT):
                    self.early.append((params.get("sessionId"), update))  # may be for the session to come
            return
        if method == "session/request_permission":
            tool_call = params.get("toolCall") if isinstance(params.get("toolCall"), dict) else {}
            options = params.get("options") if isinstance(params.get("options"), list) else []
            if self.ours(params):
                self.denied += 1
            self.note_call(tool_call.get("title") or tool_call.get("kind"))
            kind = tool_call.get("kind") if isinstance(tool_call.get("kind"), str) else "unknown"
            title = str(tool_call.get("title") or tool_call.get("toolCallId") or "")
            self.transcript.line(f"- permission for {kind} `{title}`: refused")
            self.send({"id": message["id"], "result": {"outcome": permission_outcome(options)}})
            return
        # File system, terminal and anything else: this client offers none of it.
        self.denied += 1
        self.note_call(method)
        self.send({"id": message["id"], "error": {"code": METHOD_NOT_FOUND, "message": f"{method} is not offered"}})

    def update(self, update: dict) -> None:
        kind = update.get("sessionUpdate")
        content = update.get("content") if isinstance(update.get("content"), dict) else {}
        text = content.get("text") if content.get("type") == "text" and isinstance(content.get("text"), str) else ""
        if kind == "agent_message_chunk":
            if self.packet:
                kept = text[:max(0, SAID_LIMIT - self.said_size)]
                self.said.append(kept)
                self.said_size += len(kept)
                self.said_overflow = self.said_overflow or len(kept) < len(text)
            self.answer.message(text)
            self.transcript.write(text, "reviewer")
        elif kind == "agent_thought_chunk":
            self.transcript.write(text, "thinking")
        if kind in ("tool_call", "tool_call_update"):
            self.note_call(update.get("title") or update.get("kind") or update.get("toolCallId"))
        if kind in ("tool_call", "tool_call_update") and isinstance(update.get("toolCallId"), str):
            self.track(update)
        if kind == "tool_call":
            self.answer.tool_call()
            self.transcript.line(f"- tool: {update.get('title') or update.get('toolCallId') or ''}"
                                 f" ({update.get('kind') or 'other'}) {update.get('status') or ''}".rstrip())
        elif kind == "tool_call_update" and update.get("status"):
            self.transcript.line(f"  - {update.get('title') or update.get('toolCallId') or ''}: {update['status']}")
        elif kind == "config_option_update":
            model = session_model({"configOptions": update.get("configOptions")})
            if model:
                self.models.append(model)
                self.transcript.line(f"model switched to {model}")
        elif kind == "plan" and isinstance(update.get("entries"), list):
            entries = [e for e in update["entries"] if isinstance(e, dict)]
            self.transcript.line("**plan**\n" + "\n".join(
                f"- [{e.get('status', '')}] {e.get('content', '')}" for e in entries))


    def note_call(self, name) -> None:
        """Record a tool the agent called or asked for (packet input only; bounded)."""
        if self.packet and len(self.calls) < TOOL_LIMIT:
            self.calls.append(str(name) if name else "unnamed tool")

    def track(self, update: dict) -> None:
        """Keep each tool call's kind, the paths it names, its last status and
        the text it returned (a later update replaces the earlier content)."""
        if len(self.tools) >= TOOL_LIMIT and update["toolCallId"] not in self.tools:
            return
        call = self.tools.setdefault(update["toolCallId"], {"kind": None, "paths": set(), "status": None,
                                                            "content": "", "raw": ""})
        if isinstance(update.get("kind"), str):
            call["kind"] = update["kind"]
        if isinstance(update.get("status"), str):
            call["status"] = update["status"]
        for location in update.get("locations") or []:
            if isinstance(location, dict) and isinstance(location.get("path"), str):
                call["paths"].add(location["path"])
        raw = update.get("rawInput")
        if isinstance(raw, dict):  # only fields named as a path: a description is not a target
            call["paths"].update(v for k, v in raw.items()
                                 if isinstance(k, str) and "path" in k.lower() and isinstance(v, str) and len(v) < 4096)
        if call["kind"] != "read":
            return  # only a read's output is evidence; nothing else is held
        if isinstance(update.get("content"), list):
            texts = [item["content"]["text"] for item in update["content"]
                     if isinstance(item, dict) and isinstance(item.get("content"), dict)
                     and isinstance(item["content"].get("text"), str)]
            self.keep(call, "content", "\n".join(texts))
        if isinstance(update.get("rawOutput"), str):
            self.keep(call, "raw", update["rawOutput"])

    def keep(self, call: dict, slot: str, text: str) -> None:
        """Replace a call's output, within the per-call and per-prompt bounds."""
        self.kept -= len(call[slot])
        call[slot] = text if len(text) <= READ_LIMIT and self.kept + len(text) <= READ_TOTAL else ""
        self.kept += len(call[slot])

    def completed_reads(self) -> list:
        return [{"paths": sorted(call["paths"]), "output": f"{call['content']}\n{call['raw']}"}
                for call in self.tools.values() if call["kind"] == "read" and call["status"] == "completed"]


def _unique(pairs):
    """A JSON object in which a repeated key is an error (packet input)."""
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("repeated key")
    return dict(pairs)


def session_model(result: dict) -> str:
    """The model a new session runs: the models state, else the model config option."""
    models = result.get("models")
    if isinstance(models, dict) and isinstance(models.get("currentModelId"), str) and models["currentModelId"]:
        return models["currentModelId"]
    options = result.get("configOptions")
    for option in options if isinstance(options, list) else []:
        if isinstance(option, dict) and (option.get("id") == "model" or option.get("category") == "model"):
            value = option.get("currentValue")
            if isinstance(value, str) and value:
                return value
    return ""


def run(cmd: list, prompt: str, cwd: str, env: dict, timeout: int, transcript_path: Optional[str],
        accept_model: Callable[[str], Optional[str]], mode: Optional[str] = None,
        shield: Callable = nullcontext, packet: bool = False) -> Outcome:
    """Run one review turn. accept_model(model) returns None to go ahead or the
    reason the session's model may not review. An interrupt propagates after the
    agent's process group is killed; `shield()` wraps that teardown so a second
    interrupt cannot cut it short."""
    deadline = time.monotonic() + timeout
    transcript = Transcript(transcript_path)
    try:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, bufsize=0, start_new_session=True)
    except OSError as exc:
        transcript.close()
        return Outcome("missing", stderr=str(exc))
    errors = Tail()  # only the tail is kept, however much the agent writes
    drain = threading.Thread(target=errors.drain, args=(proc.stderr,), daemon=True)
    drain.start()
    conn = Connection(proc, transcript, AnswerState(), packet)
    outcome = None
    try:
        if packet:
            outcome = _packet_turn(conn, prompt, cwd, deadline, accept_model)
        else:
            outcome = _turn(conn, prompt, cwd, deadline, accept_model, mode)
        return outcome
    finally:
        with shield():
            conn.stopping.set()
            stop_agent(proc)
            # EOF arrives once the group is dead, unless a child that left the
            # group still holds a pipe; then its reader is left to finish on its
            # own and keeps its pipe open, since closing an fd another thread is
            # reading could hand that number to an unrelated file.
            for thread, pipe in ((conn.reader, proc.stdout), (drain, proc.stderr)):
                thread.join(timeout=PACKET_GRACE if packet else 5)
                if not thread.is_alive():
                    pipe.close()
            transcript.close()
            tail = errors.text()
            if outcome is not None and tail:  # still the object being returned
                outcome.stderr = f"{outcome.stderr}\n{tail}".strip()
            if outcome is not None and packet:
                outcome.said, outcome.calls = "".join(conn.said), list(conn.calls)
                outcome.overflow = conn.said_overflow


def _turn(conn: Connection, prompt: str, cwd: str, deadline: float,
          accept_model: Callable[[str], Optional[str]], mode: Optional[str]) -> Outcome:
    proc, transcript, answer = conn.proc, conn.transcript, conn.answer
    session, stage = None, "initialize"
    try:
        init = conn.request("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "clientCapabilities": {"fs": {"readTextFile": False, "writeTextFile": False}, "terminal": False},
            "clientInfo": {"name": "ccl-code-review", "version": "1"}}, deadline)
        if init.get("protocolVersion") != PROTOCOL_VERSION:
            return Outcome("missing", stderr=f"agent speaks ACP protocol version {init.get('protocolVersion')!r}, "
                                             f"not {PROTOCOL_VERSION}")
        stage = "session/new"
        new = conn.request("session/new", {"cwd": cwd, "mcpServers": []}, deadline)
        session = new.get("sessionId")
        if not isinstance(session, str):
            raise ProtocolError("session/new returned no sessionId")
        conn.session = session
        for early_session, update in conn.early:  # a switch announced before the answer
            if early_session == session:
                conn.update(update)
        conn.early = []
        model = session_model(new)
        refused = accept_model(model)
        if refused:
            transcript.line(f"model {model or 'unknown'}: not used ({refused})")
            return Outcome("ineligible", model=model, reason=refused)
        transcript.line(f"model: {model or 'unknown'}")
        switched_out = switched_model(conn, accept_model)
        if switched_out:
            return switched_out
        if mode:
            try:
                conn.request("session/set_mode", {"sessionId": session, "modeId": mode}, deadline)
            except RpcError as exc:
                transcript.line(f"mode {mode} not set: {exc}")
        stage = "session/prompt"
        text = f"{prompt}\n{BOUNDARY_NOTE}\n"
        for turn in (1, 2):
            conn.denied = 0
            answer.tool_call()  # nothing said in an earlier turn is the answer
            done = conn.request("session/prompt", {
                "sessionId": session, "prompt": [{"type": "text", "text": text}]}, deadline)
            stop = done.get("stopReason")
            transcript.line(f"---\nstop: {stop}")
            switched_out = switched_model(conn, accept_model)  # before any follow-up reaches it
            if switched_out:
                return switched_out
            unanswered = stop == "cancelled" or (stop == "end_turn" and not answer.answer().strip())
            if turn == 2 or not (conn.denied and unanswered):
                break
            transcript.line("a refused request ended the turn; asking once for the final answer")
            text = FOLLOW_UP
        if stop == "end_turn" and answer.overflow:
            return Outcome("ran", 1, stderr=f"answer longer than {ANSWER_LIMIT} characters", model=model)
        if stop == "end_turn":
            return Outcome("ran", 0, answer.answer(), model=model, reads=conn.completed_reads())
        # cancelled without our session/cancel, refusal, max_tokens, max_turn_requests
        return Outcome("ran", 1, stderr=f"turn ended with stopReason {stop!r}", model=model)
    except Expired:
        transcript.line("---\nstop: timed out")
        if session:
            try:
                conn.notify("session/cancel", {"sessionId": session}, time.monotonic() + CANCEL_GRACE)
                proc.wait(timeout=CANCEL_GRACE)
            except (AgentGone, Expired, subprocess.TimeoutExpired):
                pass
        return Outcome("timeout")
    except RpcError as exc:
        # The agent refused to start a session (not logged in, bad config)...
        if stage != "session/prompt":
            return Outcome("missing", stderr=str(exc))
        return Outcome("ran", 1, stderr=str(exc))  # ...or failed the turn itself.
    except (ProtocolError, TypeError, AttributeError, KeyError) as exc:
        # A message of an unexpected shape: the stream can't be trusted.
        transcript.line(f"---\nstop: protocol error: {exc}")
        return Outcome("ran", 1, stderr=f"protocol error: {exc}")
    except AgentGone as exc:
        transcript.line(f"---\nstop: {exc}")
        try:
            code = proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            code = None
        return Outcome("ran", code if code else 1, stderr=str(exc))


def _packet_turn(conn: Connection, prompt: str, cwd: str, deadline: float,
                 accept_model: Callable[[str], Optional[str]]) -> Outcome:
    """One packet turn: the prompt as is, no follow-up, everything recorded.

    Before session/prompt is sent a failure is `missing` (with the JSON-RPC
    code, or the protocol version, or the agent gone) or `ineligible`; after
    it, `ran` with `returncode` 0 when the prompt was answered (whatever its
    stopReason) and 1 when it failed, or `timeout`."""
    proc = conn.proc
    out = Outcome("ran")
    stage = "initialize"
    try:
        init = conn.request("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "clientCapabilities": {"fs": {"readTextFile": False, "writeTextFile": False}, "terminal": False},
            "clientInfo": {"name": "ccl-code-review", "version": "1"}}, deadline)
        if init.get("protocolVersion") != PROTOCOL_VERSION:
            return Outcome("missing", stage=stage, reason="protocol_version",
                           stderr=f"agent speaks ACP protocol version {init.get('protocolVersion')!r}")
        stage = "session/new"
        new = conn.request("session/new", {"cwd": cwd, "mcpServers": []}, deadline)
        session = new.get("sessionId")
        if not isinstance(session, str):
            raise ProtocolError("session/new returned no sessionId")
        conn.session = out.session = session
        for early_session, update in conn.early:
            if early_session == session:
                conn.update(update)
        conn.early = []
        out.model = model = session_model(new)
        refused = accept_model(model)
        switched = switched_model(conn, accept_model)
        if refused or switched:
            return switched or Outcome("ineligible", model=model, reason=refused, session=session)
        stage = out.stage = "session/prompt"
        out.prompted = True
        try:
            done = conn.request("session/prompt", {
                "sessionId": session, "prompt": [{"type": "text", "text": prompt}]}, deadline)
            out.returncode, out.stop = 0, str(done.get("stopReason"))
            out.answer = conn.answer.answer()
            if conn.answer.overflow:
                out.reason = "answer_overflow"
        except RpcError as exc:
            out.returncode, out.code, out.stderr = 1, exc.code, str(exc)
        switched = switched_model(conn, accept_model)
        if switched:
            out.outcome, out.model, out.reason = "ineligible", switched.model, switched.reason
        _packet_finish(conn, out)
        return out
    except Expired:
        timed_out = Outcome("timeout", session=out.session, prompted=out.prompted, stage=stage)
        if out.session:
            try:
                conn.notify("session/cancel", {"sessionId": out.session}, time.monotonic() + PACKET_GRACE)
            except (AgentGone, Expired):
                pass
            _packet_finish(conn, timed_out)  # what it sends while it winds down is still read
        return timed_out
    except RpcError as exc:
        refused = Outcome("missing", stderr=str(exc), code=exc.code, stage=stage)
        _packet_finish(conn, refused)  # a tool update it sent with or after the error is still read
        return refused
    except (ProtocolError, TypeError, AttributeError, KeyError) as exc:
        return Outcome("ran", 1, stderr=f"protocol error: {exc}", reason="protocol_error", stage=stage,
                       session=out.session, prompted=out.prompted)
    except AgentGone as exc:
        try:
            code = proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            code = None
        if not out.prompted:
            return Outcome("missing", stderr=str(exc), reason="agent_gone", stage=stage, exit=code)
        return Outcome("ran", 1, stderr=str(exc), reason="agent_gone", stage=stage, session=out.session,
                       prompted=True, exit=code)


def _packet_finish(conn: Connection, out: Outcome) -> None:
    """After the turn: close the agent's stdin and read what it still sends.
    When it has not closed its output within the grace, its process group is
    killed and the output is read to its end, so nothing it already wrote is
    left unread and a chatty agent cannot hold the run open. Keeps the agent's
    own exit status (None when it had to be killed)."""
    proc = conn.proc
    until = time.monotonic() + PACKET_GRACE
    try:
        proc.stdin.close()
    except (OSError, ValueError):
        pass
    killed = False
    while True:
        try:
            message = conn.receive(until)
        except AgentGone:
            break
        except Expired:
            if killed:
                out.reason = out.reason or "protocol_error"  # a helper outside the group holds the output
                break
            killed = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            until = time.monotonic() + PACKET_GRACE
            continue
        except ProtocolError:
            out.reason = out.reason or "protocol_error"
            break
        if message.get("method") is not None:
            try:
                conn.handle(message)  # a late request is recorded, then refused if the agent still listens
            except (AgentGone, Expired):
                pass
    if killed:
        out.exit = None
        return
    try:
        out.exit = proc.wait(timeout=max(0.0, until - time.monotonic()))
    except subprocess.TimeoutExpired:
        out.exit = None


def switched_model(conn: Connection, accept_model: Callable[[str], Optional[str]]) -> Optional[Outcome]:
    """An ineligible outcome when a model the agent moved to may not review."""
    for switched in conn.models:
        refused = accept_model(switched)
        if refused:
            conn.transcript.line(f"model {switched}: not used ({refused})")
            return Outcome("ineligible", model=switched, reason=refused)
    return None


class Tail:
    """The last STDERR_LIMIT bytes of a stream, readable while it is still written."""

    def __init__(self):
        self.data, self.lock = bytearray(), threading.Lock()

    def drain(self, pipe) -> None:
        """Read `pipe` to its end; holding the pipe object keeps its fd open."""
        try:
            while True:
                chunk = os.read(pipe.fileno(), 65536)
                if not chunk:
                    return
                with self.lock:
                    self.data += chunk
                    del self.data[:-STDERR_LIMIT]
        except (OSError, ValueError):
            pass

    def text(self) -> str:
        with self.lock:
            return bytes(self.data).decode("utf-8", "replace").strip()


def stop_agent(proc) -> None:
    """Kill the agent's process group and reap it within a bound."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    try:
        proc.stdin.close()
    except OSError:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
