#!/usr/bin/env python3
"""code-quality-agents.py — run eval/code-quality-tasks with agents other than Claude Code.

skill-paired-eval.py proves its isolation from Claude Code's own events, so it only drives Claude
Code. This runner drives Codex and OpenCode on the same tasks with the same worlds, graders and arm
names, and writes plan.json, record.json and the raw events in the layout that code-quality-summary.py
reads. Arms:
  - `off`       : the agent with an empty home, so no plugin and none of the operator's own skills.
  - `base`      : only the skills of --base, copied into the agent's skill directory (no hooks).
  - `candidate` : --candidate installed the way the host installs it (skills, hooks, routing text).

WHAT THE NUMBER IS NOT:
- Not a merge gate and not a ranking of agents. Compare arms within one agent only.
- Isolation is bubblewrap's (see confined.py): a run sees system files, its tools, its login
  and its own directory, and the hidden tests run its work confined as well. The network is open.
  Paths outside that an agent still names are recorded as suspect. A run is invalid when the host's own session shows another model, or when the
  routing text is present or absent against the arm; for OpenCode, whose events do not show system
  text or model, only the installed files are checked.
- Not the full plugin experience. The home holds only this host's login, so reviewers from other
  vendors that the plugin asks for find no login and are skipped.
- Skill counts are OpenCode `skill` calls, and for Codex commands that name a skill's
  SKILL.md; a name the command builds from a variable is missed.
- Web tools are off, as they are in skill-paired-eval.py.
- Codex and subscription providers report no cost; tokens are recorded instead.

Safety: agents run without approval prompts as the current OS user, in synthetic worlds under --out,
which must be outside every checkout. Codex's login file is linked into the temporary home, never copied.
OpenCode's holds the logins of every provider, and OpenCode copies them into its database, so that file is
never shown: only the key of the tested provider is passed, in the environment. Claude models are refused,
because a Claude login may not leave its place; variables that hold a Claude key are not passed on either.

Usage: python3 eval/code-quality-agents.py --host codex|opencode --model M --out DIR --base REF
         --candidate REF [--arms off,base,candidate] [--tasks a,b] [--samples N] [--jobs N]
Rerunning the same command continues an interrupted batch. To replace an unusable sample, move its
directory from runs/ to replaced/ and rerun. Exit: 0 every sample recorded; 1 a sample
could not be run; 2 invalid input or a different plan under --out.
"""
import argparse
import concurrent.futures as cf
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from confined import confined, tool_dirs  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
RUNNER = REPO / "skills/skill-extraction-workflow/scripts/skill-paired-eval.py"
TEST_WRAPPER = (sys.executable, str(Path(__file__).resolve().with_name("confined.py")))
ROUTING = "<ccl-skills-routing"
ARMS = ("off", "base", "candidate")
CLAUDE_KEY = "sk-ant-"
NO_WEB = ("websearch", "webfetch", "question")  # as in skill-paired-eval.py; nobody can answer a question either


def load_runner():
    spec = importlib.util.spec_from_file_location("skill_paired_eval", RUNNER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


paired = load_runner()


def json_lines(path):
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def copy_skills(arm_dir, dest):
    shutil.copytree(arm_dir / "skills", dest, dirs_exist_ok=True)


def link_login(source, dest):
    if not source.is_file():
        raise paired.TaskError(f"no login at {source}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.symlink_to(source)


def install(command, env, cwd):
    done = subprocess.run(command, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          timeout=180)
    if done.returncode != 0:
        raise paired.TaskError(f"{' '.join(command[:4])} failed: {(done.stderr or done.stdout).strip()[-300:]}")


class Codex:
    binary = "codex"

    def __init__(self, model):
        self.model = model
        self.login = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "auth.json"

    def logins(self):
        return {self.login: self.login}

    def prepare(self, home, arm, arm_dir, env):
        config = home / ".codex"
        link_login(self.login, config / "auth.json")
        env["CODEX_HOME"] = str(config)
        (config / "config.toml").write_text('web_search = "disabled"\n', encoding="utf-8")
        if arm == "base":
            copy_skills(arm_dir, config / "skills")
        elif arm == "candidate":
            install([self.binary, "plugin", "marketplace", "add", str(arm_dir)], env, home)
            install([self.binary, "plugin", "add", "ccl-skills@ccl-skills"], env, home)

    def command(self, prompt):
        return [self.binary, "exec", "--json", "-m", self.model, "--dangerously-bypass-approvals-and-sandbox",
                "--dangerously-bypass-hook-trust", prompt]

    def read(self, events, home, arm):
        """What the run shows about itself: reasons it is invalid, skills, tokens and cost."""
        reasons, skills, models, routed = [], [], set(), False
        thread = next((str(row.get("thread_id")) for row in events if row.get("type") == "thread.started"), "")
        for path in sorted((home / ".codex/sessions").rglob(f"*{thread}.jsonl")):  # not those of its subagents
            for row in json_lines(path):
                payload = row.get("payload")
                if not isinstance(payload, dict):
                    continue
                if row.get("type") == "turn_context":
                    models.add(payload.get("model"))
                elif payload.get("type") == "message":
                    routed = routed or ROUTING in json.dumps(payload.get("content"))
        if models != {self.model}:
            reasons.append("model_mismatch")
        if routed != (arm == "candidate"):
            reasons.append("routing_injection_mismatch")
        usage = [row["usage"] for row in events
                 if row.get("type") == "turn.completed" and isinstance(row.get("usage"), dict)]
        if not usage:
            reasons.append("no_result")
        for row in events:
            item = row.get("item") or {}
            if row.get("type") == "item.completed" and item.get("type") == "command_execution":
                failed = "" if item.get("exit_code") in (0, None) else " (failed)"
                for names in re.findall(r"(\{[\w,-]+\}|[\w-]+)/SKILL\.md", str(item.get("command"))):  # or $dir/{a,b}/
                    skills += [name + failed for name in names.strip("{}").split(",")]
        tokens = {"input": sum(u.get("input_tokens", 0) for u in usage),
                  "output": sum(u.get("output_tokens", 0) for u in usage)}
        return reasons, sorted(set(skills)), tokens, None


class OpenCode:
    binary = "opencode"

    def __init__(self, model):
        self.model = model
        if re.search("claude|anthropic", model, re.IGNORECASE):
            raise paired.TaskError("Claude models run only through Claude Code with its own login")
        config = Path.home() / ".config/opencode/opencode.json"
        provider = model.split("/", 1)[0]
        user = json.loads(config.read_text(encoding="utf-8")) if config.is_file() else {}
        data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
        if not data.is_absolute():
            raise paired.TaskError("XDG_DATA_HOME must be an absolute path")
        login = data / "opencode/auth.json"
        stored = (json.loads(login.read_text(encoding="utf-8")) if login.is_file() else {}).get(provider) or {}
        entry = json.loads(json.dumps((user.get("provider") or {}).get(provider) or {}))
        options = entry.setdefault("options", {})
        self.key = options.get("apiKey") or (stored.get("key") if stored.get("type") == "api" else None) or ""
        variable = re.fullmatch(r"\{env:(\w+)\}", self.key)
        if variable:
            self.key = os.environ.get(variable.group(1), "")
        if CLAUDE_KEY in self.key:
            raise paired.TaskError(f"{provider} uses a Claude key, which may not be passed on")
        if not self.key or self.key.startswith("{"):
            raise paired.TaskError(f"no API key for {provider} in the OpenCode configuration or login file")
        options["apiKey"] = "{env:CODE_QUALITY_PROVIDER_KEY}"
        self.config = {"$schema": "https://opencode.ai/config.json", "permission": {t: "deny" for t in NO_WEB},
                       "provider": {provider: entry}}

    def logins(self):
        return {}

    def prepare(self, home, arm, arm_dir, env):
        env["OPENCODE_CONFIG_CONTENT"] = json.dumps(self.config)
        env["CODE_QUALITY_PROVIDER_KEY"] = self.key
        config = home / ".config/opencode"
        if arm == "base":
            copy_skills(arm_dir, config / "skills")
        elif arm == "candidate":
            install(["bash", str(arm_dir / "scripts/install-opencode.sh"), "--no-agent"], env, home)
            if ROUTING not in (config / "ccl-skills/bootstrap.md").read_text(encoding="utf-8"):
                raise paired.TaskError("the installed OpenCode plugin has no routing text")

    def command(self, prompt):
        return [self.binary, "run", "--standalone", "--auto", "--format", "json", "-m", self.model, prompt]

    def read(self, events, home, arm):
        reasons, skills, cost = [], [], 0.0
        tokens = {"input": 0, "output": 0}
        finished = False
        for row in events:
            part = row.get("part") or {}
            if row.get("type") == "step_finish":
                used = part.get("tokens") or {}
                tokens["input"] += used.get("input", 0) + (used.get("cache") or {}).get("read", 0)
                tokens["output"] += used.get("output", 0) + used.get("reasoning", 0)
                cost += part.get("cost") or 0
                finished = part.get("reason") == "stop"
            elif row.get("type") == "tool_use" and part.get("tool") == "skill":
                state = part.get("state") or {}
                name = str((state.get("input") or {}).get("id") or (state.get("input") or {}).get("name"))
                skills.append(name if state.get("status") == "completed" else f"{name} (failed)")
            elif row.get("type") == "error":
                reasons.append("agent_error")
        if not finished:
            reasons.append("no_result")
        return sorted(set(reasons)), sorted(set(skills)), tokens, cost or None


HOSTS = {"codex": Codex, "opencode": OpenCode}
LIVE = set()  # running agents, so an interrupt can end them
STOP = threading.Event()


def tool_inputs(events):
    """What the agent's own tool calls asked for, in the shape outside_paths() reads."""
    for row in events:
        item, state = row.get("item") or {}, (row.get("part") or {}).get("state") or {}
        if row.get("type") == "item.completed":
            yield {"input": {k: v for k, v in item.items() if k in ("command", "changes", "path")}}
        elif row.get("type") == "tool_use":
            yield {"input": state.get("input") or {}}


def run_agent(command, cwd, env, sample_dir, timeout):
    if STOP.is_set():
        raise InterruptedError("the batch was interrupted")
    started = time.monotonic()
    with open(sample_dir / "stream.jsonl", "wb") as out, open(sample_dir / "stderr.txt", "wb") as err:
        proc = subprocess.Popen(command, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                start_new_session=True)
        LIVE.add(proc)
        timed_out = False
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            seconds = round(time.monotonic() - started, 1)
            cleaned = paired.kill_group(proc)
            LIVE.discard(proc)
    if STOP.is_set():
        raise InterruptedError("the batch was interrupted")
    return {"seconds": seconds, "timed_out": timed_out, "cleaned": cleaned, "exit_code": proc.returncode}


def run_sample(host, task, arm, index, out, arm_dirs, plan_hash):
    sample_dir = out / "runs" / task["id"] / arm / str(index)
    if sample_dir.exists():
        shutil.rmtree(sample_dir)  # left by an interrupted run; a finished one has a record and is not rerun
    world, gitconfig, snapshot, _ = paired.build_world(task, sample_dir, canary=False)
    home = sample_dir / "home"
    home.mkdir(mode=0o700)
    env = paired.clean_env(gitconfig, sample_dir)
    for name in [n for n, value in env.items() if CLAUDE_KEY in value
                 or n.startswith(("ANTHROPIC_", "CODEX_", "OPENCODE", "XDG_", "ORCA_"))]:
        del env[name]
    env.update(HOME=str(home), PYTHONDONTWRITEBYTECODE="1", GOTOOLCHAIN="local", GOPROXY="off")
    env.pop("GOCACHE", None)
    host.prepare(home, arm, arm_dirs.get(arm), env)
    shown = [arm_dirs[arm]] if arm in arm_dirs else []
    cwd = world / task["cwd"]
    run = run_agent(confined(host.command(task["prompt"]), sample_dir, cwd, host.logins(), readable=shown), cwd, env,
                    sample_dir, task["timeout_seconds"])
    shutil.rmtree(home / ".cache/go-build", ignore_errors=True)
    events = json_lines(sample_dir / "stream.jsonl")
    reasons, skills, tokens, cost = host.read(events, home, arm)
    suspects = paired.outside_paths(tool_inputs(events), [str(p) for p in (sample_dir, *shown, *tool_dirs())],
                                    [str(Path.home()), str(REPO), str(out)], str(home))
    if run["timed_out"]:
        reasons = [r for r in reasons if r != "no_result"] + ["timeout"]
    elif run["exit_code"] != 0:
        reasons.append("agent_failed")
    if not run["cleaned"]:
        reasons.append("process_cleanup_unconfirmed")
    record = {"plan_hash": plan_hash, "task": task["id"], "arm": arm, "sample": index, "valid": not reasons,
              "invalid_reasons": reasons, "checks": paired.grade(task, world, snapshot, [], TEST_WRAPPER), "seconds": run["seconds"],
              "exit_code": run["exit_code"], "cost_usd": cost, "tokens": tokens, "skills_invoked": skills,
              "suspect_paths": suspects[:10]}
    paired.write_atomic(sample_dir / "record.json", json.dumps(record, ensure_ascii=False, indent=1))
    return record


def make_plan(args, tasks, commits, arm_dirs):
    sources = [Path(__file__), Path(__file__).with_name("confined.py"), RUNNER]
    version = subprocess.run([HOSTS[args.host].binary, "--version"], stdin=subprocess.DEVNULL, capture_output=True,
                             text=True, timeout=60).stdout.strip()
    plan = {"host": args.host, "host_version": version, "model": args.model, "effort": None, "max_budget_usd": None,
            "tool_sha256": hashlib.sha256(b"".join(p.read_bytes() for p in sources)).hexdigest(),
            "arms": {arm: {"commit": commits.get(arm), "export_digest": paired.tree_digest(arm_dirs[arm])
                           if arm in arm_dirs else None} for arm in args.arms},
            "tasks": [{"id": t["id"], "sha256": t["_sha256"], "samples": args.samples or t["samples"],
                       "checks": [{"id": c["id"]} for c in t["checks"]]} for t in tasks]}
    plan["plan_hash"] = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
    return plan


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the code quality tasks with Codex or OpenCode.")
    parser.add_argument("--host", choices=sorted(HOSTS), required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--arms", default=",".join(ARMS))
    parser.add_argument("--tasks")
    parser.add_argument("--tasks-dir", type=Path, default=REPO / "eval/code-quality-tasks")
    parser.add_argument("--samples", type=int)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args(argv)
    args.arms = args.arms.split(",")
    try:
        if len(set(args.arms)) != len(args.arms) or not set(args.arms) <= set(ARMS) or args.jobs < 1 \
                or (args.samples is not None and args.samples < 1):
            raise paired.TaskError("--arms, --samples or --jobs is not valid")
        if not shutil.which("bwrap"):
            raise paired.TaskError("bubblewrap (bwrap) is needed to hide the answers from the agent")
        tasks = paired.load_tasks(args.tasks_dir, args.tasks.split(",") if args.tasks else None)
        out = args.out.resolve()
        if any(out.is_relative_to(root) for root in paired.checkout_roots(REPO)):
            raise paired.TaskError("--out must be outside every checkout of the repository")
        if out.is_dir() and not (out / "plan.json").is_file() and any(p.name != ".lock" for p in out.iterdir()):
            raise paired.TaskError("--out is not empty and holds no plan from this tool")
        host = HOSTS[args.host](args.model)
        commits = {arm: paired.resolve_commit(REPO, getattr(args, arm)) for arm in args.arms if arm != "off"}
        out.mkdir(mode=0o700, parents=True, exist_ok=True)
        with paired.lock_output(out):
            arm_dirs = {arm: out / "arms" / arm for arm in commits}
            for arm, dest in arm_dirs.items():
                if not dest.exists():
                    paired.export_arm(REPO, commits[arm], dest)
            plan, old = make_plan(args, tasks, commits, arm_dirs), paired.read_json(out / "plan.json")
            if old is not None and old != plan:
                raise paired.TaskError("the plan differs from the one frozen under --out")
            paired.write_atomic(out / "plan.json", json.dumps(plan, indent=1))
            return run_batch(host, plan, tasks, arm_dirs, out, args.jobs)
    except KeyboardInterrupt:
        print("interrupted: rerun the same command to resume", file=sys.stderr)
        return 130
    except (paired.TaskError, OSError, subprocess.SubprocessError) as error:
        print(f"code-quality-agents: {error}", file=sys.stderr)
        return 2


def results(futures):
    """Finished futures; an interrupt cancels what has not started and ends what is running."""
    try:
        yield from cf.as_completed(futures)
    except BaseException:
        STOP.set()
        for future in futures:
            future.cancel()
        for proc in list(LIVE):
            paired.kill_group(proc)
        raise


def run_batch(host, plan, tasks, arm_dirs, out, jobs):
    by_id = {t["id"]: t for t in tasks}
    done = {(r["task"], r["arm"], r["sample"]) for r in paired.load_records(out, plan)}
    todo = [(entry["id"], arm, i) for i in range(1, max(e["samples"] for e in plan["tasks"]) + 1)
            for entry in plan["tasks"] for arm in plan["arms"]
            if i <= entry["samples"] and (entry["id"], arm, i) not in done]
    failed = 0
    with cf.ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(run_sample, host, by_id[t], arm, i, out, arm_dirs, plan["plan_hash"]): (t, arm, i)
                   for t, arm, i in todo}
        for future in results(futures):
            name = "{} {} #{}".format(*futures[future])
            try:
                record = future.result()
            except Exception as error:  # one sample that cannot run must not lose the others
                failed += 1
                print(f"{name}: not run: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
                continue
            wrong = [c for c, v in record["checks"].items() if v["result"] != "pass"]
            print(f"{name}: {record['seconds']}s "
                  + (f"invalid {record['invalid_reasons']} " if not record["valid"] else "")
                  + ("all checks passed" if not wrong else f"failed {', '.join(wrong)}"), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
