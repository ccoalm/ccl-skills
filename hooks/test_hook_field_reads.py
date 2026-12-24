#!/usr/bin/env python3
"""Differential test for the hooks' payload field reads.

Four scripts read PreToolUse payload fields with jq:

- ``scripts/owner-dispatch/owner-dispatch.sh pretool``;
- ``hooks/guard-merge-authorization.sh``;
- ``hooks/guard-broad-local-test.sh``;
- ``hooks/guard-edit-isolation.sh``.

Each case feeds one payload to one script and records stdout, stderr, the exit
code and the state the script leaves behind: owner-dispatch markers and the
following Stop verdict. The merge guard answers differently from the baseline by
design, so only its jq count and peak memory are compared; what it decides for
odd payloads is pinned in test_merge_guard_grant.py. The expected results come from the
pinned baseline ``788470c`` and live in ``test_hook_field_reads.expected.json``,
so a shallow clone can run the test. Both sides run in the same sandbox layout,
and the sandbox path is replaced by ``<T>`` before comparison. The baseline wrote
its messages in Chinese, so each message is mapped back through ``TRANSLATED``
first; only a whole message in its exact current wording is mapped.

The test also counts jq processes for one ordinary payload per script. Each
script must read its payload fields with one jq call, so the count must fall
by the number of reads merged.

    python3 hooks/test_hook_field_reads.py               # check the working tree
    python3 hooks/test_hook_field_reads.py --regenerate  # rewrite the fixture from 788470c
    python3 hooks/test_hook_field_reads.py --dump FILE   # write full candidate results
    python3 hooks/test_hook_field_reads.py --dump-baseline FILE
"""

import argparse
import errno
import concurrent.futures
import hashlib
import json
import os
import platform
import re
import signal
import shutil
import stat
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = "788470c"
BASELINE_COMMIT = "788470c31d70de3c11ef1a5e2df9c95a57916b94"
EXPECTED = os.path.join(REPO, "hooks", "test_hook_field_reads.expected.json")
COPIED = ("hooks", "scripts/owner-dispatch")
ENGINE = "scripts/owner-dispatch/owner-dispatch.sh"
MERGE = "hooks/guard-merge-authorization.sh"
BROAD = "hooks/guard-broad-local-test.sh"
EDIT = "hooks/guard-edit-isolation.sh"
STOP = "hooks/owner-dispatch-stop.sh"
# jq processes each script stops starting for the counted payload: the engine
# merges 5 reads on Edit and skips jq altogether (saving all 5) on non-opted-in
# Bash, the merge guard reads 2 where the baseline read 4, the broad-test guard 2, the edit guard 2.
JQ_SAVED = {"engine-edit": 4, "engine-bash": 5, "merge": 3, "merge-trailing-newline": 3,
            "broad": 1, "edit": 1}
# Half the 10 s timeout hooks.json gives every PreToolUse hook: a hook that
# outlives the host timeout does not block. Both sides finish in under 1 s.
STALL_SECONDS = 5
# Bash prefixes its own diagnostics with "<script>: line N:", followed for an
# exec failure by the program's path, which depends on PATH order.
BASH_DIAGNOSTIC_LINE = re.compile(r"(\.sh): line [0-9]+: (?:/[^:\s]*/)?")
SECRET = "SECRETMARK"
# The baseline wrote these messages in Chinese. (baseline text, current text); {} is a value.
TRANSLATED = (
    ("这条命令会跑一整组测试，已拦下，命令没有执行。全量通常由 CI 跑，本地按改动选用例：Go 用 "
     "-run，pytest 用 -k 或文件路径，Node 与前端用文件路径或 --test-nam"
     "e-pattern。仓库有 RUN= 这类入口时用它。\n确实要跑这一组时，在命令前写明原因再执行"
     "：CCL_BROAD_TEST_REASON=user-request（用户要求）、ci-fai"
     "lure（排查 CI 失败）、repo-wide（改动波及全仓）、repo-required（仓"
     "库约定本地必跑）。",
     "Blocked: this runs a whole group of tests. Nothing was run. CI usually runs the full set, "
     "so run only the tests your change affects: -run for Go, -k or a file path for pytest, a "
     "file path or --test-name-pattern for Node and front-end tests. If the repository has an "
     "entry such as RUN=, use it.\nIf you do need the whole group, run the command again with "
     "the reason in front: CCL_BROAD_TEST_REASON=user-request (the user asked for it), "
     "ci-failure (investigating a CI failure), repo-wide (the change affects the whole "
     "repository) or repo-required (the repository requires this run locally)."),
    ("隔离闸：[{}] 标记为共享仓库（.worktree-only），禁止直接改主检出，与分支无关。"
     "先建独立 worktree 再改：git worktree add -b <new-branch"
     "> <path>，在 worktree 里编辑、提交、走 MR。（确需直接改请 /hooks 关"
     "闭） 当前分支:",
     "Edit-isolation guard: [{}] is a shared repository (.worktree-only), so its main checkout "
     "must not be edited, whatever branch it is on. Create a worktree first: git worktree add "
     "-b <new-branch> <path>. Edit and commit there, then open a pull request. (To edit here "
     "anyway, the user can turn this guard off in /hooks.) Current branch: "),
    ("并发隔离闸：[{}] 存在 {} 个活动 worktree（有并行开发），别直接改主检出——在对"
     "应 worktree 里改，或新建：git worktree add -b <new-branc"
     "h> <path>。（确需直接改请 /hooks 关闭） 当前分支:",
     "Edit-isolation guard: [{}] has {} active worktree(s), so other work is in progress and "
     "its main checkout must not be edited. Edit in the matching worktree, or create one: git "
     "worktree add -b <new-branch> <path>. (To edit here anyway, the user can turn this guard "
     "off in /hooks.) Current branch: "),
)
MISSING = object()
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
}


def jtext(value):
    if isinstance(value, dict):
        return "{" + ",".join(
            json.dumps(k) + ":" + jtext(v) for k, v in value.items() if v is not MISSING) + "}"
    if isinstance(value, list):
        return "[" + ",".join(jtext(v) for v in value) + "]"
    return json.dumps(value)


def variants(base):
    """Field values that main reads in ways one merged read could get wrong.

    No number whose printed form differs between jq 1.6 and 1.7 (such as
    1e1000): the fixture must hold on both, and non-string values take the
    per-field reads anyway."""
    # Relative, so the value is the same in every sandbox; any PWNED file
    # anywhere under the sandbox means a value was executed.
    pwn = "$(touch PWNED)`touch PWNED`"
    return [
        ("base", base), ("absent", MISSING), ("null", None), ("false", False),
        ("true", True), ("int", 7), ("float", 1.5),
        ("array", [base, "x; touch PWNED"]), ("object", {"k": base}), ("empty", ""),
        ("nul-mid", base[:2] + "\0" + base[2:]), ("nul-only", "\0"), ("nul-tail", base + "\0"),
        ("nl-tail", base + "\n\n"), ("nl-16", base + "\n" * 16), ("nl-17", base + "\n" * 17), ("nl-mid", base[:2] + "\n" + base[2:]),
        ("nl-lead", "\n" + base), ("nl-nul-tail", base + "\n\0\n"),
        ("quotes", base + "'\"\\ " + pwn + " " + SECRET), ("unicode", base + "é提交"),
        # Base64 of this suffix contains "+" and "/", which the agent key maps.
        ("base64-specials", base + "???~~~"),
    ]


def whole_payloads(base_text):
    """Payloads that fail or partly fail to parse."""
    return [
        ("empty-input", ""), ("garbage", "not json " + SECRET), ("truncated", base_text[:-3]),
        ("two-docs", base_text + base_text), ("trailing-garbage", base_text + " x"),
        ("array", "[]"), ("string", '"' + SECRET + '"'), ("null", "null"),
    ]


def utf8_locale():
    """Hosts run hooks under a UTF-8 locale, where Bash's quote handling is
    slower than under C; the stall cases are only meaningful there."""
    listed = subprocess.run(["locale", "-a"], capture_output=True, text=True).stdout.split()
    norm = {name.lower().replace("-", ""): name for name in listed}
    for want in ("C.UTF-8", "en_US.UTF-8"):
        if want.lower().replace("-", "") in norm:
            return norm[want.lower().replace("-", "")]
    raise SystemExit("FAIL: no C.UTF-8 or en_US.UTF-8 locale; the stall cases need one")


def git_env(home=None):
    """The caller's GIT_* variables (GIT_DIR, GIT_INDEX_FILE, ...) would point
    git at the caller's repository. With `home`, fixture commands also skip
    the caller's global config (commit signing, hooks), including on git
    before 2.32, which ignores GIT_CONFIG_GLOBAL. Archiving the baseline keeps
    the caller's global config, which may hold safe.directory for a checkout
    owned by another user."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    if home:
        env.update(GIT_ENV, HOME=home, XDG_CONFIG_HOME=os.path.join(home, ".config"))
    return env


def put(obj, path, value):
    obj = json.loads(json.dumps(obj))  # deep copy
    cur = obj
    for key in path[:-1]:
        cur = cur.setdefault(key, {})
    cur[path[-1]] = value
    return obj


def dig(obj, path):
    for key in path:
        obj = obj[key]
    return obj


class Sandbox:
    def __init__(self, source):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="hook-field-reads."))
        self.plugin = os.path.join(self.root, "plugin")
        self.nopy = os.path.join(self.root, "plugin-nopy")
        self.uid = str(os.getuid())
        self.locale = utf8_locale()
        for d in ("tmp", "home/.claude/projects", "outside", "shim", "git-home/.config"):
            os.makedirs(os.path.join(self.root, d))
        self._install(source, self.plugin)
        self._install(source, self.nopy)
        os.remove(os.path.join(self.nopy, "hooks", "host-input.py"))
        self._fixtures()

    def _install(self, source, dest):
        os.makedirs(dest)
        if source == "baseline":
            archive = subprocess.run(
                ["git", "-C", REPO, "archive", BASELINE_COMMIT, *COPIED],
                check=True, capture_output=True, env=git_env()).stdout
            subprocess.run(["tar", "-x", "-C", dest], input=archive, check=True)
        else:
            for rel in COPIED:
                shutil.copytree(os.path.join(REPO, rel), os.path.join(dest, rel),
                                ignore=shutil.ignore_patterns("__pycache__"))

    def git(self, *args, cwd=None):
        subprocess.run(["git", *args], cwd=cwd, env=git_env(os.path.join(self.root, "git-home")),
                       check=True, capture_output=True)

    def _repo(self, name, files, config=None):
        path = os.path.join(self.root, name)
        os.makedirs(path)
        self.git("init", "-q", "-b", "main", cwd=path)
        for rel, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(path, rel)), exist_ok=True)
            with open(os.path.join(path, rel), "w") as fh:
                fh.write(text)
        if config is not None:
            with open(os.path.join(path, ".owner-dispatch.json"), "w") as fh:
                json.dump(config, fh)
        self.git("add", "-A", cwd=path)
        self.git("commit", "-q", "-m", "init", cwd=path)
        return path

    def _fixtures(self):
        cfg = {"enabled": True, "strict": False, "gate_bash": True,
               "product_globs": ["src/**"], "exclude_globs": ["**/*_test.*"],
               "owner_hint": "the owner"}
        self.prod = self._repo("prod", {"src/foo.go": "package x\n", "README.md": "r\n"}, cfg)
        self.strict = self._repo("strict", {"src/foo.go": "package x\n"}, dict(cfg, strict=True))
        self.plain = self._repo("plain", {"a.txt": "a\n"})
        # A regular file whose name ends in a newline, beside a symlink with the
        # trimmed name that points outside: trimming the path changes the verdict.
        self.shared = self._repo("shared", {"a.txt": "a\n", ".worktree-only": "", "nl\n": "n\n"})
        with open(os.path.join(self.root, "outside", "nl"), "w") as fh:
            fh.write("o\n")
        os.symlink(os.path.join(self.root, "outside", "nl"), os.path.join(self.shared, "nl"))
        self.main = self._repo("mr-main", {"a.txt": "a\n"})
        self.git("branch", "-q", "feature", cwd=self.main)
        self.git("worktree", "add", "-q", os.path.join(self.root, "mr-feat"), "feature",
                 cwd=self.main)
        self.auth = os.path.join(self.root, "tmp", "ccl-skills-merge-auth-" + self.uid)
        shim = os.path.join(self.root, "shim", "jq")
        with open(shim, "w") as fh:
            fh.write('#!/bin/sh\necho x >> "$JQ_COUNT_FILE"\nexec "%s" "$@"\n' % shutil.which("jq"))
        os.chmod(shim, stat.S_IRWXU)

    def env(self, extra=None):
        env = {"PATH": os.environ["PATH"], "HOME": os.path.join(self.root, "home"),
               "TMPDIR": os.path.join(self.root, "tmp"), "LC_ALL": self.locale}
        env.update(extra or {})
        return env

    def run(self, script, payload, cwd=None, args=(), extra_env=None, plugin=None, timeout=60):
        # The payload is JSON text, so the sandbox path goes in JSON-escaped.
        payload = payload.replace("<T>", json.dumps(self.root)[1:-1])
        # Own process group, so a timeout also ends jq inside the hook.
        proc = subprocess.Popen(
            ["bash", os.path.join(plugin or self.plugin, script), *args],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            cwd=cwd or self.root, env=self.env(extra_env), start_new_session=True)
        try:
            out, err = proc.communicate(payload.encode("utf-8", "surrogatepass"), timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            return {"rc": "timeout after %ds" % timeout, "stdout": "", "stderr": ""}
        # Bash diagnostics (such as the warning when $(...) drops a NUL) name
        # the script line, which inserted code moves. Only that number is
        # normalized; the diagnostic text is still compared.
        return {"rc": proc.returncode, "stdout": self.norm(out),
                "stderr": BASH_DIAGNOSTIC_LINE.sub(r"\1: line <N>: ", self.norm(err))}

    def norm(self, data):
        text = data.decode("utf-8", "backslashreplace")
        # Hook JSON output carries the path JSON-escaped.
        for spelling in (json.dumps(self.root)[1:-1],
                         json.dumps(self.root, ensure_ascii=False)[1:-1], self.root):
            text = text.replace(spelling, "<T>")
        return text.replace("merge-auth-" + self.uid, "merge-auth-<UID>")

    def state_dirs(self):
        for repo in (self.prod, self.strict):
            yield repo, os.path.join(repo, ".git", "owner-dispatch")

    def engine_state(self):
        out = {}
        for repo, d in self.state_dirs():
            if not os.path.isdir(d):
                continue
            for name in sorted(os.listdir(d)):
                key = os.path.basename(repo) + "/" + name
                with open(os.path.join(d, name), "rb") as fh:
                    out[key] = self.norm(fh.read())
        return out

    def grants(self):
        if not os.path.isdir(self.auth):
            return {}
        out = {}
        for name in sorted(os.listdir(self.auth)):
            with open(os.path.join(self.auth, name), "rb") as fh:
                out[name] = self.norm(fh.read())
        return out

    def check_not_executed(self):
        for top, _dirs, files in os.walk(self.root):
            if "PWNED" in files:
                raise AssertionError("payload text was executed: %s/PWNED exists" % top)

    def reset(self):
        self.check_not_executed()
        for repo, d in self.state_dirs():
            shutil.rmtree(d, ignore_errors=True)
            self.git("checkout", "-q", "--", ".", cwd=repo)
        shutil.rmtree(self.auth, ignore_errors=True)
        os.makedirs(self.auth, mode=0o700)
        for sid in ("SA", "SB"):
            with open(os.path.join(self.auth, sid), "w") as fh:
                fh.write("armed\n")

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def field_cases(name, base, fields):
    """One case per (field, variant), plus the whole-payload cases."""
    cases = []
    for path in fields:
        for label, value in variants(dig(base, path)):
            cases.append(("%s/%s/%s" % (name, ".".join(path), label), jtext(put(base, path, value))))
    for label, text in whole_payloads(jtext(base)):
        cases.append(("%s/whole/%s" % (name, label), text))
    return cases


def group_engine_edit(sb, record):
    # Owner-dispatch engine, Edit: the strict repo's denial names the session's
    # waiver file, and the markers name session and agent.
    edit = {"session_id": "S1", "agent_id": "A1", "tool_name": "Edit",
            "tool_input": {"file_path": "<T>/strict/src/foo.go"}}
    for case_id, payload in field_cases("engine-edit", edit, [
            ("session_id",), ("agent_id",), ("tool_name",), ("tool_input", "file_path")]):
        sb.reset()
        res = sb.run(ENGINE, payload, args=("pretool",))
        res["state"] = sb.engine_state()
        record(case_id, res)
    for key in ("notebook_path", "path"):
        for label, value in variants("<T>/strict/src/foo.go"):
            sb.reset()
            payload = jtext(dict(edit, tool_input={"file_path": None, key: value}))
            res = sb.run(ENGINE, payload, args=("pretool",))
            res["state"] = sb.engine_state()
            record("engine-edit/tool_input.%s/%s" % (key, label), res)



def group_engine_bash(sb, record):
    # Engine, Bash write heuristic: silent, so the markers are the evidence.
    bash = {"session_id": "S1", "agent_id": "A1", "tool_name": "Bash",
            "tool_input": {"command": "echo x > src/foo.go"}}
    for case_id, payload in field_cases("engine-bash", bash, [
            ("session_id",), ("agent_id",), ("tool_name",), ("tool_input", "command")]):
        sb.reset()
        res = sb.run(ENGINE, payload, cwd=sb.prod, args=("pretool",))
        res["state"] = sb.engine_state()
        record(case_id, res)



def group_stop(sb, record):
    # A real gated edit in an opted-in repository, then the Stop verdict for
    # the same session and agent. Stop must block the actor that edited.
    for field in ("session_id", "agent_id"):
        for label, value in variants("S1" if field == "session_id" else "A1"):
            sb.reset()
            pre = put({"session_id": "S1", "agent_id": "A1", "tool_name": "Edit",
                       "tool_input": {"file_path": "<T>/prod/src/foo.go"}}, (field,), value)
            first = sb.run(ENGINE, jtext(pre), args=("pretool",))
            with open(os.path.join(sb.prod, "src", "foo.go"), "a") as fh:
                fh.write("// edited\n")
            stop_payload = {k: v for k, v in pre.items() if k in ("session_id", "agent_id")}
            stop = sb.run(STOP, jtext(stop_payload), cwd=sb.prod)
            record("stop/%s/%s" % (field, label), {
                "pretool": first, "stop": stop, "state": sb.engine_state()})



def group_broad(sb, record):
    # Broad local test guard.
    broad = {"tool_name": "Bash", "tool_input": {"command": "pytest"}}
    for case_id, payload in field_cases("broad", broad, [("tool_name",), ("tool_input", "command")]):
        sb.reset()
        record(case_id, sb.run(BROAD, payload, cwd=sb.plain))
    sb.reset()
    record("broad/scenario/narrow", sb.run(
        BROAD, jtext(put(broad, ("tool_input", "command"), "pytest tests/test_x.py")), cwd=sb.plain))



def group_edit(sb, record):
    # Edit isolation guard, with and without the Python normalizer. The allowed
    # target is a feature branch in a linked worktree, which the baseline allows too.
    edit_iso = {"tool_name": "Edit", "tool_input": {"file_path": "<T>/shared/a.txt"}}

    def patch(body):
        return {"tool_name": "apply_patch", "cwd": "<T>",
                "tool_input": {"command": "*** Begin Patch\n" + body + "*** End Patch"}}

    scenarios = {
        "protected": edit_iso,
        "plain": put(edit_iso, ("tool_input", "file_path"), "<T>/mr-feat/a.txt"),
        "nl-name-beside-symlink": put(edit_iso, ("tool_input", "file_path"), "<T>/shared/nl\n"),
        "patch-malformed-empty": {"tool_name": "apply_patch", "tool_input": {"command": "nope"}},
        "patch-malformed-with-target": patch("*** Add File: mr-feat/b.txt\n+x\n*** Bogus\n"),
        "patch-second-target-protected": patch(
            "*** Add File: mr-feat/b.txt\n+x\n*** Add File: shared/b.txt\n+x\n"),
        "patch-plain": patch("*** Add File: mr-feat/b.txt\n+x\n"),
    }
    # Several documents: the jq-only normalizer emits one object for each.
    raw = {
        "two-empty-docs": "{}{}",
        "two-docs-second-protected": jtext(scenarios["plain"]) + jtext(edit_iso),
    }
    for plugin_label, plugin in (("py", sb.plugin), ("nopy", sb.nopy)):
        for label, payload in scenarios.items():
            sb.reset()
            record("edit/%s/scenario/%s" % (plugin_label, label),
                   sb.run(EDIT, jtext(payload), plugin=plugin))
        for label, text in raw.items():
            sb.reset()
            record("edit/%s/scenario/%s" % (plugin_label, label),
                   sb.run(EDIT, text, cwd=sb.shared, plugin=plugin))
        for case_id, payload in field_cases("edit/" + plugin_label, edit_iso,
                                            [("tool_name",), ("tool_input", "file_path")]):
            sb.reset()
            record(case_id, sb.run(EDIT, payload, plugin=plugin))


def group_stall(sb, record):
    """Payloads that make some jq decodings superlinear must not stall a hook.

    A hook that outlives the host's timeout does not block, so a stall would
    let the call through. Main strips these in bash at no cost."""
    # Sized so the superlinear forms take well over the limit on jq 1.6 and
    # Bash 5.2; the broad guard's payloads stay under its 1 MiB input head.
    for label, suffix, broad_suffix in (
            ("newlines", "\n" * 200000, "\n" * 200000),
            # Under the 65,536-character bound, so the trailing-newline trim runs.
            ("newlines-in-bound", "\n" * 60000, "\n" * 60000),
            ("nuls", "\0" * 800000, "\0" * 100000),
            ("apostrophes", "'" * 900000, "'" * 900000)):
        runs = {
            "engine-edit": (ENGINE, {"session_id": "S1", "tool_name": "Edit",
                                     "tool_input": {"file_path": "<T>/strict/src/foo.go" + suffix}},
                            None, ("pretool",)),
            "engine-bash": (ENGINE, {"session_id": "S1", "tool_name": "Bash",
                                     "tool_input": {"command": "echo x > src/foo.go" + suffix}},
                            sb.prod, ("pretool",)),
            "broad": (BROAD, {"tool_name": "Bash",
                              "tool_input": {"command": "pytest" + broad_suffix}},
                      sb.plain, ()),
        }
        for name, (script, payload, cwd, args) in runs.items():
            sb.reset()
            res = sb.run(script, jtext(payload), cwd=cwd, args=args, timeout=STALL_SECONDS,
                         extra_env={"CLAUDECODE": "1"})
            res["state"] = sb.engine_state()
            res["grants"] = sb.grants()
            record("stall/%s/%s" % (name, label), res)
    # An inherited exported `fields` keeps its export attribute. A command under
    # the length bound whose @sh form exceeds one environment string (128 KiB
    # on Linux) would then break every child the hook starts.
    quoted = "'" * 40000
    for name, (script, payload, cwd, args) in {
            "engine-bash": (ENGINE, {"session_id": "S1", "tool_name": "Bash",
                                     "tool_input": {"command": "echo x > src/foo.go " + quoted}},
                            sb.prod, ("pretool",)),
            "broad": (BROAD, {"tool_name": "Bash", "tool_input": {"command": "pytest " + quoted}},
                      sb.plain, ()),
    }.items():
        sb.reset()
        res = sb.run(script, jtext(payload), cwd=cwd, args=args, timeout=STALL_SECONDS,
                     extra_env={"CLAUDECODE": "1", "fields": "inherited"})
        res["state"] = sb.engine_state()
        res["grants"] = sb.grants()
        record("exported-fields/%s" % name, res)
    # The same, with an agent id: the engine converts its key with tr.
    sb.reset()
    res = sb.run(ENGINE, jtext({"session_id": "S1", "agent_id": "A1", "tool_name": "Bash",
                                "tool_input": {"command": "echo x > src/foo.go " + quoted}}),
                 cwd=sb.prod, args=("pretool",), timeout=STALL_SECONDS,
                 extra_env={"fields": "inherited"})
    res["state"] = sb.engine_state()
    record("exported-fields/engine-bash-agent", res)
    # An exported `cmd`: main never assigns it for apply_patch, so a patch longer
    # than one environment string (128 KiB on Linux) must not reach the children.
    # 40,000 four-byte characters: under the length bound, 160 KB as bytes.
    patch_text = ("*** Begin Patch\n*** Add File: src/new.go\n+" + "\U0001F600" * 40000
                  + "\n*** End Patch")
    sb.reset()
    res = sb.run(ENGINE, jtext({"session_id": "S1", "tool_name": "apply_patch", "cwd": "<T>/prod",
                                "tool_input": {"command": patch_text}}),
                 cwd=sb.prod, args=("pretool",), timeout=STALL_SECONDS,
                 extra_env={"cmd": "inherited"})
    res["state"] = sb.engine_state()
    record("exported-cmd/engine-apply-patch", res)
    # A long agent id whose base64 is full of "/" and "+".
    sb.reset()
    res = sb.run(ENGINE, jtext({"session_id": "S1", "agent_id": "?~" * 350000, "tool_name": "Bash",
                                "tool_input": {"command": "echo x > src/foo.go"}}),
                 cwd=sb.prod, args=("pretool",), timeout=STALL_SECONDS)
    res["state"] = sb.engine_state()
    record("stall/engine-bash/agent-key", res)


GROUPS = (group_engine_edit, group_engine_bash, group_stop, group_broad, group_edit,
          group_stall)


def run_group(source, group, calibrated=None):
    """Run one group in its own sandbox, so groups can run concurrently.

    The counting group (None) also reads the jq version the hooks see. It runs
    the memory probes only when `calibrated` is None (regeneration) or holds
    that version, so an uncalibrated host never depends on them."""
    results = {}

    def record(case_id, result):
        if case_id in results:
            raise AssertionError("duplicate case id " + case_id)
        results[case_id] = result

    sb = Sandbox(source)
    try:
        if group is None:
            version = calibration_key(sb)
            probe = calibrated is None or version in calibrated
            return {}, dict(count_jq(sb, source), calibration=version,
                            peak_ratios=peak_ratios(sb) if probe else None)
        group(sb, record)
        sb.check_not_executed()
        return results, {}
    finally:
        sb.close()


def count_jq(sb, source="candidate"):
    """jq processes started for one ordinary payload per script."""
    runs = {
        "engine-edit": (ENGINE, {"session_id": "S1", "tool_name": "Edit",
                                 "tool_input": {"file_path": "<T>/plain/a.txt"}}, ("pretool",)),
        "engine-bash": (ENGINE, {"session_id": "S1", "tool_name": "Bash",
                                 "tool_input": {"command": "ls"}}, ("pretool",)),
        "merge": (MERGE, {"session_id": "SA", "cwd": "<T>/mr-feat",
                          "tool_input": {"command": "ls"}}, ()),
        # A command ending in a newline keeps the one-call read.
        "merge-trailing-newline": (MERGE, {"session_id": "SA", "cwd": "<T>/mr-feat",
                                           "tool_input": {"command": "ls\n"}}, ()),
        "broad": (BROAD, {"tool_name": "Bash", "tool_input": {"command": "ls"}}, ()),
        "edit": (EDIT, {"tool_name": "Edit", "tool_input": {"file_path": "<T>/mr-feat/a.txt"}}, ()),
    }
    counts = {}
    for name, (script, payload, args) in runs.items():
        sb.reset()
        count_file = os.path.join(sb.root, "jq-count")
        open(count_file, "w").close()
        env = {"PATH": os.path.join(sb.root, "shim") + os.pathsep + os.environ["PATH"],
               "JQ_COUNT_FILE": count_file}
        res = sb.run(script, jtext(payload), args=args, extra_env=env)
        with open(count_file) as fh:
            counts[name] = len(fh.read().splitlines())
        min_jq = 0 if (source == "candidate" and name == "engine-bash") else 1
        if res["rc"] != 0 or counts[name] < min_jq:
            raise AssertionError("jq count run for %s failed: %s, %d jq processes" % (
                name, res, counts[name]))
    if source == "candidate":
        # Opted-in repos must still run the single merged jq read on Bash, and
        # find_config_dir must walk ancestors in pure Bash (0 dirname spawns).
        sb.reset()
        count_file = os.path.join(sb.root, "jq-count-opted")
        dirname_count_file = os.path.join(sb.root, "dirname-count")
        open(count_file, "w").close()
        open(dirname_count_file, "w").close()
        dirname_shim_dir = os.path.join(sb.root, "dirname-shim")
        os.makedirs(dirname_shim_dir, exist_ok=True)
        dirname_shim = os.path.join(dirname_shim_dir, "dirname")
        real_dirname = shutil.which("dirname") or "/usr/bin/dirname"
        with open(dirname_shim, "w") as fh:
            fh.write('#!/usr/bin/env bash\necho x >> "$DIRNAME_COUNT_FILE"\nexec "%s" "$@"\n' % real_dirname)
        os.chmod(dirname_shim, 0o755)
        env = {"PATH": dirname_shim_dir + os.pathsep + os.path.join(sb.root, "shim") + os.pathsep + os.environ["PATH"],
               "JQ_COUNT_FILE": count_file, "DIRNAME_COUNT_FILE": dirname_count_file}
        opted_res = sb.run(ENGINE, jtext({"session_id": "S1", "tool_name": "Bash",
                                          "tool_input": {"command": "ls"}}),
                           cwd=sb.prod, args=("pretool",), extra_env=env)
        with open(count_file) as fh:
            opted_jq = len(fh.read().splitlines())
        if opted_res["rc"] != 0 or opted_jq < 1:
            raise AssertionError("opted-in engine-bash expected >=1 jq process, got %d: %s" % (opted_jq, opted_res))
        plain_deep = os.path.join(sb.root, "plain", "a", "b", "c")
        os.makedirs(plain_deep, exist_ok=True)
        open(dirname_count_file, "w").close()
        non_opted_res = sb.run(ENGINE, jtext({"session_id": "S1", "tool_name": "Bash",
                                              "tool_input": {"command": "ls"}}),
                               cwd=plain_deep, args=("pretool",), extra_env=env)
        with open(dirname_count_file) as fh:
            dirname_spawns = len(fh.read().splitlines())
        if non_opted_res["rc"] != 0 or dirname_spawns != 0:
            raise AssertionError("find_config_dir spawned %d dirname processes (expected 0)" % dirname_spawns)
    return counts


PEAK_PROBE = """import resource, subprocess, sys
with open(sys.argv[1], 'rb') as fh:
    subprocess.run(sys.argv[2:], stdin=fh, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
r = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
print(r if sys.platform == 'darwin' else r * 1024)
"""


def peak_ratios(sb):
    """Peak memory of a hook on an 800,000-NUL field, relative to one plain
    jq read of the same payload on this host. Splitting before the length
    check would raise it without changing any output: the read falls back."""
    payloads = {
        "merge": (MERGE, {"session_id": "SA", "cwd": "<T>/mr-feat",
                          "tool_input": {"command": "gh pr merge 12 --squash" + "\0" * 800000}},
                  ()),
        "engine-bash": (ENGINE, {"session_id": "S1", "tool_name": "Bash",
                                 "tool_input": {"command": "ls" + "\0" * 800000}}, ("pretool",)),
    }
    ratios = {}
    for name, (script, payload, args) in payloads.items():
        sb.reset()
        path = os.path.join(sb.root, "peak.json")
        with open(path, "w") as fh:
            fh.write(jtext(payload).replace("<T>", json.dumps(sb.root)[1:-1]))

        def peak(*cmd):
            out = subprocess.run([sys.executable, "-c", PEAK_PROBE, path, *cmd], cwd=sb.root,
                                 env=sb.env(), capture_output=True, text=True, timeout=60)
            return int(out.stdout)
        ratios[name] = round(peak("bash", os.path.join(sb.plugin, script), *args)
                             / peak("jq", "-r", ".tool_input.command"), 2)
    return ratios


def retext(text, pairs):
    """Turn each message written as pairs[i][0] into pairs[i][1], keeping the values in {}.

    Only a whole message in its exact wording is replaced, so any other change still differs."""
    for old, new in pairs:
        old, new = (json.dumps(part, ensure_ascii=False)[1:-1] for part in (old, new))
        pattern = "(.*?)".join(re.escape(part) for part in old.split("{}"))
        pieces = new.split("{}")
        text = re.sub(pattern, lambda m: "".join(
            piece + value for piece, value in zip(pieces, m.groups() + ("",))), text)
    return text


def baseline_text(result):
    """The result with each translated message back in the baseline's wording."""
    out = {k: baseline_text(v) if isinstance(v, dict) else v for k, v in result.items()}
    if isinstance(out.get("stdout"), str):
        out["stdout"] = retext(out["stdout"], [(new, old) for old, new in TRANSLATED])
    return out


def digest(result):
    return hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()


def summary(result):
    text = json.dumps(result, sort_keys=True, ensure_ascii=False)
    return text if len(text) <= 400 else text[:400] + "..."


def fixture_key():
    """A fingerprint of the system behaviour that reaches the compared results.

    Two things differ between hosts: whether `tr -c` replaces a multibyte
    character byte by byte (GNU, uutils) or once (BSD), and how `basename` and
    `dirname` fail on a 900 KB argument (Linux caps one exec argument at 32
    pages, 128 KiB with 4 KiB pages; macOS does not, and BSD and GNU word
    their errors differently).
    Hosts that behave alike share one entry, whatever their tools are called.
    """
    env = {"PATH": os.environ["PATH"], "LC_ALL": utf8_locale()}
    tr = subprocess.run(["tr", "-c", "A-Za-z0-9._-", "_"], input="é".encode(),
                        env=env, capture_output=True)
    if tr.returncode != 0:
        raise SystemExit("FAIL: tr failed while probing the host: %s" % tr.stderr.decode().strip())
    probes = ["tr-replaces-%d" % len(tr.stdout)]
    long_arg = "/" + "a" * 900000
    for tool in ("basename", "dirname"):
        try:
            run = subprocess.run([tool, long_arg], env=env, capture_output=True, text=True)
        except OSError as exc:
            if exc.errno != errno.E2BIG:  # a broken tool is not a host behaviour
                raise SystemExit("FAIL: %s could not run while probing the host: %s" % (tool, exc))
            probes.append("%s-exec-E2BIG" % tool)  # the kernel refused the argument
            continue
        err = run.stderr.replace(long_arg, "<ARG>").split(":", 1)[-1].strip()
        probes.append("%s-rc%d-%s" % (tool, run.returncode,
                                      hashlib.sha256(err.encode()).hexdigest()[:8]))
    return platform.system() + "/" + "/".join(probes)


def calibration_key(sb):
    """What the peak-memory ratio depends on: the jq the hooks run, read in the
    sandbox's own environment, and the Python running the probe, whose own
    memory reaches the measured children."""
    out = subprocess.run(["jq", "--version"], cwd=sb.root, env=sb.env(),
                         capture_output=True, text=True)
    if out.returncode != 0 or not out.stdout.strip():
        raise SystemExit("FAIL: jq --version failed: %s" % out.stderr.strip())
    return "%s python-%d.%d" % ((out.stdout.strip(),) + tuple(sys.version_info[:2]))


def write_dump(path, results):
    with open(path, "w") as fh:
        json.dump(results, fh, indent=1, sort_keys=True, ensure_ascii=False)


def walk(result):
    """The result and the hook runs nested in it (Stop, the repeat call)."""
    yield result
    for value in result.values():
        if isinstance(value, dict) and "rc" in value:
            yield value


def stderr_texts(result):
    for run in walk(result):
        yield run.get("stderr", "")


def collect(source, calibrated=None):
    results, counts = {}, {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(GROUPS) + 1) as pool:
        for part, part_counts in pool.map(lambda g: run_group(source, g, calibrated),
                                          GROUPS + (None,)):
            if set(part) & set(results):
                raise AssertionError("duplicate case ids across groups")
            results.update(part)
            counts.update(part_counts)
    return results, counts


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--regenerate", action="store_true",
                    help="rewrite the fixture from baseline %s" % BASELINE)
    ap.add_argument("--dump", metavar="FILE", help="write the full candidate results as JSON")
    ap.add_argument("--dump-baseline", metavar="FILE",
                    help="write the full baseline results as JSON and exit")
    opts = ap.parse_args()
    for tool in ("jq", "git", "python3"):
        if not shutil.which(tool):
            print("FAIL: %s is required" % tool, file=sys.stderr)
            return 1

    if opts.dump_baseline:
        write_dump(opts.dump_baseline, collect("baseline")[0])
        return 0
    # Baseline output differs where the hooks meet system behaviour (tr on
    # multibyte text, argument-size limits), so each behaviour keeps an entry.
    system = fixture_key()
    fixture = {"baseline": BASELINE, "platforms": {}}
    if os.path.exists(EXPECTED):
        with open(EXPECTED) as fh:
            fixture = json.load(fh)
    if opts.regenerate:
        if fixture.get("baseline") != BASELINE and fixture.get("platforms"):
            print("FAIL: %s is pinned to %s; delete it to start a fixture from %s"
                  % (os.path.relpath(EXPECTED, REPO), fixture.get("baseline"), BASELINE))
            return 1
        results, counts = collect("baseline")
        timed_out = sorted(k for k, v in results.items()
                           if any(str(r.get("rc", "")).startswith("timeout") for r in walk(v)))
        if timed_out:
            print("FAIL: the baseline timed out in %s; rerun on a quieter host" % timed_out)
            return 1
        ratios = counts.pop("peak_ratios")
        version = counts.pop("calibration")
        cases = {k: digest(v) for k, v in sorted(results.items())}
        fixture["baseline"] = BASELINE
        fixture.setdefault("platforms", {})
        entry = fixture["platforms"].get(system)
        # Cases both sides hold must agree: added cases are fine, a changed
        # one means the key misses a behaviour. jq counts must agree too.
        if entry and (any(entry["cases"][k] != cases[k]
                          for k in set(entry["cases"]) & set(cases))
                      or entry["jq_counts"] != counts):
            print("FAIL: %s already holds a different baseline; the key misses a behaviour"
                  % system)
            return 1
        entry = entry or {"peak_ratios": {}}
        entry["cases"] = cases
        entry["jq_counts"] = counts
        # Peak memory depends on jq and Python versions; each pair keeps its own.
        entry["peak_ratios"][version] = ratios
        fixture["platforms"][system] = entry
        with open(EXPECTED, "w") as fh:
            json.dump(fixture, fh, indent=1, sort_keys=True, ensure_ascii=False)
            fh.write("\n")
        print("wrote %d %s cases (%s) to %s" % (
            len(results), system, version, os.path.relpath(EXPECTED, REPO)))
        return 0

    known = fixture.get("baseline") == BASELINE and system in fixture.get("platforms", {})
    if not known and not opts.dump:
        print("FAIL: no %s fixture from %s; run --regenerate on that host" % (system, BASELINE))
        return 1
    calibrated = set(fixture["platforms"][system]["peak_ratios"]) if known else set()
    results, counts = collect("candidate", calibrated)
    if opts.dump:
        write_dump(opts.dump, results)
    if not known:
        print("FAIL: no %s fixture from %s; run --regenerate on that host" % (system, BASELINE))
        return 1
    fixture = fixture["platforms"][system]

    failures = []
    expected = fixture["cases"]
    if sorted(expected) != sorted(results):
        failures.append("case set differs: missing %s, extra %s" % (
            sorted(set(expected) - set(results))[:5], sorted(set(results) - set(expected))[:5]))
    for case_id in sorted(set(expected) & set(results)):
        if digest(baseline_text(results[case_id])) != expected[case_id]:
            failures.append("%s differs from %s\n  candidate: %s" % (
                case_id, BASELINE, summary(results[case_id])))
    for case_id, result in sorted(results.items()):
        if any(SECRET in text for text in stderr_texts(result)):
            failures.append("%s: payload text reached stderr" % case_id)
    version = counts.pop("calibration")
    peak = fixture["peak_ratios"].get(version)
    if peak is None:
        print("SKIP peak memory: no %s calibration for %s; --regenerate on such a host adds one"
              % (version, system))
    for name, ratio in sorted((counts.pop("peak_ratios") or {}).items()):
        limit = peak[name] * 1.25 + 0.1
        if ratio > limit:
            failures.append("%s peaks at %.2fx a plain jq read; at most %.2fx expected (baseline %.2fx)"
                            % (name, ratio, limit, peak[name]))
    for name, saved in sorted(JQ_SAVED.items()):
        want = fixture["jq_counts"][name] - saved
        if counts[name] > want:
            failures.append("%s starts %d jq processes; at most %d expected (baseline %d)" % (
                name, counts[name], want, fixture["jq_counts"][name]))

    for failure in failures:
        print("FAIL " + failure)
    if failures:
        print("To compare in full: --dump FILE and --dump-baseline FILE")
    print("%d cases, %d failures" % (len(results), len(failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
