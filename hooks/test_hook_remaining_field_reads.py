#!/usr/bin/env python3
"""Differential, stall, RSS, and jq-count suite for the remaining four multi-jq hooks.

Four shipped hooks read stdin JSON payloads (and local JSON state) with jq:

- ``hooks/skill-extraction-gate-stop.sh``;
- ``hooks/remind-review-covers-head.sh``;
- ``hooks/remind-post-merge-cleanup.sh``;
- ``hooks/remind-unverified-cli-flag.sh``.

Unlike ``test_hook_field_reads.py`` (which compares against a static multi-OS
hash file), this suite executes both the reference implementation (extracted
from pinned baseline ``788470c`` when available in local git history, or a
per-field-fallback copy on shallow clones unless ``REQUIRE_BASELINE=1``) and
the working-tree candidate live on the current host, asserting byte-for-byte
agreement on ``(rc, stdout, stderr, filesystem state)``, ``<5s`` stall bounds,
``exported-fields`` / env-poisoning immunity, ``PWNED`` non-execution,
``SECRETMARK`` stderr hygiene, 800k-NUL ``RUSAGE_CHILDREN`` peak-RSS bounds,
and exact ``jq`` process-spawn reductions.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

REPO = Path(__file__).resolve().parents[1]
BASELINE = "788470c"
BASELINE_COMMIT = "788470c31d70de3c11ef1a5e2df9c95a57916b94"

EXTRACTION_STOP = "hooks/skill-extraction-gate-stop.sh"
REVIEW_COVERS = "hooks/remind-review-covers-head.sh"
POST_MERGE = "hooks/remind-post-merge-cleanup.sh"
CLI_FLAG = "hooks/remind-unverified-cli-flag.sh"

TARGET_HOOKS = (
    EXTRACTION_STOP,
    REVIEW_COVERS,
    POST_MERGE,
    CLI_FLAG,
)

# Exact jq processes eliminated per counted scenario relative to 788470c.
JQ_SAVED = {
    "extraction-stop-blocked": 3,
    "extraction-stop-nosession-blocked": 4,
    "extraction-stop-invoked": 3,
    "extraction-stop-nosession-active": 1,
    "review-covers-head-passed": 5,
    "review-covers-head-remind": 5,
    "post-merge-cleanup-remind": 3,
    "unverified-cli-flag-remind": 1,
}

STALL_SECONDS = 5
BASH_DIAGNOSTIC_LINE = re.compile(r"(\.sh): line [0-9]+: (?:/[^:\s]*/)?")
EPOCH_TOKEN_RE = re.compile(r"\.epoch\.[A-Za-z0-9_.-]+")
SECRET = "SECRETMARK"
# The baseline wrote these messages in Chinese, and a few instructions changed since.
# (baseline text, current text); {} is a value.
TRANSLATED = (
    ("code-review development-completion「Before a pull request or a ready report」",
     "code-review development-completion \"Before a pull request or a ready report\""),
    ("⚠️ 已注入 code-review 覆盖检查：这个 worktree 没有结论性评审记录。",
     "⚠️ No finished code review was found for this worktree."),
    ("⚠️ code-review 覆盖检查（自动）：这个 worktree 没有记录到任何结论性的 "
     "code-review 结果（检查的收据：{}），就要开 / 就绪 / 合并 PR。别处保存的评"
     "审结果文件不算收据，也不说明链已处置——打开它看 status 与 next_action。若本"
     "次改了代码或可执行测试，先按 {} 由你自己跑评审，不交给人工 review；确实不需要评审（纯"
     "文档且不属共享技能改动等）就在报告里写明理由。",
     "⚠️ No finished code review was found for this worktree (looked in {}), and this command "
     "opens, readies or merges a pull request. A review result saved somewhere else does not "
     "count, because it does not show that its findings were dealt with; open it and read "
     "status and next_action. If this change touches code or executable tests, run the review "
     "yourself first, following {}; do not hand it to a human reviewer. If it really needs no "
     "review (for example, documentation only and not a shared-skill change), say why in your "
     "report."),
    ("⚠️ 已注入 code-review 覆盖检查：最后一次评审覆盖了当前 HEAD，但结论不是 p"
     "assed。",
     "⚠️ The last code review covers the current HEAD but did not pass."),
    ("有发现未处置就要开 / 就绪 / 合并 PR：先逐条对照实际调用路径核验——确认的缺陷修掉（re"
     "view 之后的修复由接着跑的 challenge 覆盖；challenge 之后的修复配先红后"
     "绿的测试或从源码驳回；challenge 之后又改了豁免以外内容的（会影响行为的文档也算），攒齐"
     "后再跑一次只看这些修复的增量复查；这次增量复查已经跑过的，它的发现不再送评审，只配先红后绿的测试"
     "或从源码驳回）；全部源头驳回的，按 code-review staged contract 跑 "
     "--mode complete，成功后收据记为 passed。",
     "The pull request is about to be opened, readied or merged with findings still open. First "
     "check each finding against the actual call path. Fix the confirmed ones: the challenge "
     "that runs next covers fixes made after the review; for a fix made after the challenge, "
     "use a test that fails before it and passes after, or refute the finding from the source. "
     "If anything outside the exemptions changed after the challenge (documents that affect "
     "behavior count), collect the fixes and run one delta review of those fixes only. If that "
     "delta review has already run, do not send its findings back to a reviewer; settle them "
     "with a test that fails first and then passes, or refute them from the source. If every "
     "finding is refuted from the source, run --mode complete as the code-review staged "
     "contract describes; when it succeeds, the review record says passed. "),
    ("收据没有记录可识别的结论，无法确认这条评审链已处置：打开对应的评审结果看 status 与 ne"
     "xt_action，必要时重跑评审。",
     "The review record does not say how the review ended, so nothing shows that it was "
     "finished. Open the review result, read status and next_action, and run the review again "
     "if needed. "),
    ("⚠️ code-review 覆盖检查（自动）：收据 {} 记录的最后一次评审（{}, {}, "
     "{}）覆盖了当前 HEAD {}，但结论是 {}，不是 passed。\n{}按 {}，未处置的 "
     "P0/P1 不能报告就绪，也不交给人工 review。",
     "⚠️ Code review check: the last review recorded in {} ({}, {}, {}) covers the current HEAD "
     "{}, but it ended with {}, not passed.\n{}Follow {}. While a P0/P1 is still open, do not "
     "report the change as ready and do not hand it to a human reviewer."),
    ("这条命令会先改动 HEAD（commit / rebase / reset 等）再开 / 就绪 "
     "/ 合并 PR，本 hook 看不到新产生的提交，无法确认它们被评审过；拆开执行，先提交，再让评"
     "审覆盖新 HEAD。",
     "This command changes HEAD (commit, rebase, reset or similar) and then opens, readies or "
     "merges the pull request, so nothing can show that the new commits were reviewed. Split "
     "it: commit first, then have a review cover the new HEAD."),
    ("评审时工作区有未提交改动，之后 HEAD 没动；确认那批改动就是现在要提交的内容。",
     "The worktree had uncommitted changes during the review, and HEAD has not moved since. "
     "Confirm that what you are submitting now is exactly those changes."),
    ("评审之后又有这些提交（最多列 20 条）：\n{}\n",
     "These commits were made after the review (up to 20 are listed):\n{}\n"),
    ("\n（评审时工作区还有未提交改动：若这些提交正是那批改动，内容可能已被评审过，逐条核对。）",
     "\n(The worktree also had uncommitted changes during the review. If these commits are those "
     "changes, their content may already have been reviewed; check them one by one.)"),
    ("评审过的提交 {} 已不在当前 HEAD 的历史里（rebase / amend / 换了分支）"
     "，无法证明现在的内容被评审过。",
     "The current HEAD no longer contains the reviewed commit {} (after a rebase, an amend or a "
     "branch switch), so nothing shows that the current code was reviewed."),
    ("⚠️ 已注入 code-review 覆盖检查：当前 HEAD 没有被最后一次评审覆盖。",
     "⚠️ The last code review does not cover the current HEAD."),
    ("⚠️ code-review 覆盖检查（自动）：收据 {} 记录的最后一次结论性评审（{}, {"
     "}, {}）覆盖的是 {}，当前 HEAD 是 {}。\n{}\n按 {}（高风险改动和技能提炼线按"
     "各自的闸走，不适用下面的日常预算；没打风险标签、但属于删除/迁移数据、鉴权、计费这类高风险形态的"
     "也算高风险）：评审后改了实现代码的，若还没跑 challenge，就由你对修复后的版本跑 cha"
     "llenge；日常开发 review + challenge 两次用完后，不再调评审器，由你逐条"
     "处置（修复要有先红后绿的测试，或从源码驳回，或写明理由挂账）；challenge 之后又改了东西"
     "的（本提醒末尾列的可忽略情形除外，会影响行为的文档也算；不论修的是几级发现），攒齐后对这些修复跑"
     "一次增量复查（--base 指向 challenge 时的提交），那是最后一次，未处置的 P0/"
     "P1 在报告和 PR 里标为阻塞（只写理由的挂账不算处置）；challenge 之后新增的行为或"
     "范围算新改动，对该增量重走 review 和 challenge。不交给人工 review，也不"
     "能说 HEAD 已评审。只多了评审记录文件、日常开发中只改了不影响 agent 或运行行为的文档"
     "/changelog/注释（技能文本、agent 指令、prompt、runbook 不算）、或"
     "只新增/加强了测试且已跑绿时可忽略本提醒（删除、跳过或放宽断言不在此列）。",
     "⚠️ Code review check: the last finished review recorded in {} ({}, {}, {}) covers {}, but "
     "HEAD is now {}.\n{}\nFollow {}:\n- High-risk changes and skill extraction follow their own "
     "gates, not the steps below. A change that deletes or migrates data, or touches "
     "authentication or billing, is high-risk even without a risk label.\n- If implementation "
     "code changed after the review and the challenge has not run, run the challenge yourself "
     "on the fixed version.\n- In everyday development, once the review and the challenge have "
     "both run, do not call a reviewer again. Settle each finding yourself: a fix with a test "
     "that fails first and then passes, a refutation from the source, or a recorded deferral "
     "with its reason.\n- If anything changed after the challenge, collect those fixes, whatever "
     "their severity, and run one delta review of them, with --base at the commit the challenge "
     "reviewed. Documents that affect behavior count; the cases listed at the end of this "
     "reminder do not. That review is the last one: mark any P0/P1 that is still open as "
     "blocking in the report and the pull request. A deferral with only a reason does not "
     "settle a P0/P1.\n- Behavior or scope added after the challenge is a new change: run review "
     "and challenge again for that part.\n- Do not hand the change to a human reviewer, and do "
     "not say that HEAD has been reviewed.\nYou can ignore this reminder when only review record "
     "files were added, or when everyday development changed only documents, changelogs or "
     "comments that do not affect agent or runtime behavior (skill text, agent instructions, "
     "prompts and runbooks do affect it). When everyday development changed only tests, run "
     "check_test_delta.py as the completion procedure describes. You can skip another review "
     "only if it proves that, between the challenged commit and the current HEAD, the tests "
     "still run, were only strengthened, and pass; deleting, skipping or loosening an assertion "
     "is not strengthening. If it did not run, failed or could not decide, review again."),
    ("🧹 worktree-isolation 收尾提醒（自动）：检测到 MR/PR 合并命令。动手前"
     "先读 worktree-isolation/references/merge-and-teard"
     "own.md 的「收尾」节，按其「已集成判据」确认这次合并**已真正完成**（平台 MR/PR "
     "已在当前 head SHA 上 merged；仅授权、仅排队 auto-merge、或合并失败都"
     "不算已集成）；确认后，若源分支是临时 feature 分支就立即清理三侧，别攒：\n  git -"
     "C <path> status --ignored -s  # 删 worktree 前必须先跑"
     "且必须 exit 0；非空先按重算代价判定，贵的产物先救回主检出\n  git worktree "
     "remove <path>        # 不加 --force（脏树/未合并被拒=安全网）\n"
     "  git branch -d <branch>            # 不加 -D（未合并被"
     "拒=安全网）\n  git push origin --delete <branch> # 远端源"
     "分支——破坏性，务必先确认已集成再删\n  git worktree prune && git w"
     "orktree list && git branch   # 验证三侧都没了\n不删的例外：① 源"
     "分支本身是永久/集成分支（如 dev→main promotion，源是 dev）；② 分支名含"
     " release 的分支（大小写不敏感，如 release/*、hotfix-release），"
     "要删由用户显式指名。squash 合并测不到祖先则保守保留、先确认已集成；worktree 里仍"
     "有未完成的外部副作用任务（迁移/部署等）时，等它完成再清。",
     "🧹 You ran a merge command, so the pull request's worktree and branch may need cleaning "
     "up. First confirm that the merge **has really completed**, using the criteria in the "
     "teardown section of worktree-isolation/references/merge-and-teardown.md: the platform "
     "shows the pull request merged at the current head SHA. A merge that was only authorized, "
     "only queued for auto-merge, or that failed does not count. Once it is confirmed, handle "
     "the remote copy of a temporary branch as authorized. If another session or process still "
     "uses the worktree, keep the local worktree and branch. The worktree this session works in "
     "does not count as in use; clean it up yourself. Then run the cleanup that applies:\n  git "
     "-C <path> status --ignored -s  # run this before removing a worktree; it must exit 0. If "
     "it lists files, judge them by the cost of recreating them and move costly ones to the "
     "main checkout first\n  <skills root>/worktree-isolation/scripts/worktree-self-cleanup.sh "
     "<path>  # the worktree this session works in: under Orca, run it right after the merge, "
     "and it closes this pane and removes the workspace 3 minutes after everything is done; on "
     "other hosts, make it the last command of this turn\n  git worktree remove <path>        # "
     "other worktrees: without --force (a refusal for a dirty or unmerged worktree is the "
     "safety net)\n  git branch -d <branch>            # not -D (a refusal for an unmerged "
     "branch is the safety net)\n  git push origin --delete <branch> # the remote source branch: "
     "this cannot be undone, so confirm the merge first\n  git worktree prune && git worktree "
     "list && git branch   # verify that all three are gone\nDo not delete a source branch that "
     "stays in use after the merge (such as dev when dev is merged into main); judge by use, "
     "not by name. A squash merge leaves no ancestor to test, so keep the branch until the "
     "merge is confirmed. If a task that affects other systems (a migration, a deploy) is still "
     "running in the worktree, wait for it to finish before cleaning up."),
    ("\n当前 worktrees（挑出刚合并的那个源 worktree 清理）：\n",
     "\nCurrent worktrees (pick the source worktree that was just merged):\n"),
    ("🧹 合并后清理提醒已注入（worktree-isolation 收尾）。",
     "🧹 Added a reminder to clean up after the merge."),
    ("🔎 CLI flag 核验提醒（本会话对 `{}` 只提示一次）：`{}` 的 flag 词表*"
     "*跨版本/跨平台差异很大**，凭记忆用 flag 是本仓记录中最高频的机械失败类之一——同一个 "
     "`glab mr list --state` 在 8 个独立会话里各踩一次，每次都只修了当次那一"
     "条。\n这条命令里的 flag 若**本会话还没在本机确认过**，先读一次对应子命令的 help "
     "再用。\n已确认过就照常执行，忽略本提示。命令因无法识别的 flag 失败时，先怀疑这版不支持它，"
     "而不是先改用法之外的东西。",
     "🔎 Check the flags of `{}` before you run this (shown once per session for `{}`). They "
     "**differ a lot between versions and platforms**, and flags used from memory are one of "
     "the most frequent failures on record: `glab mr list --state` alone failed in 8 separate "
     "sessions, and each one fixed only its own command.\nIf you have **not confirmed a flag in "
     "this command on this machine in this session**, read the help of that subcommand "
     "first.\nIf you have, run the command and ignore this. When a command fails on an "
     "unrecognized flag, suspect first that this version does not support it, before you change "
     "anything else."),
)
MISSING = object()

GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
    "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
}


def jtext(value):
    if isinstance(value, dict):
        return "{" + ",".join(
            json.dumps(k) + ":" + jtext(v) for k, v in value.items() if v is not MISSING
        ) + "}"
    if isinstance(value, list):
        return "[" + ",".join(jtext(v) for v in value) + "]"
    return json.dumps(value)


def variants(base: str):
    pwn = "$(touch PWNED)`touch PWNED`"
    return [
        ("base", base),
        ("absent", MISSING),
        ("null", None),
        ("false", False),
        ("true", True),
        ("int", 7),
        ("float", 1.5),
        ("array", [base, "x; touch PWNED"]),
        ("object", {"k": base}),
        ("empty", ""),
        ("nul-mid", base[:2] + "\0" + base[2:] if len(base) >= 2 else "a\0b"),
        ("nul-only", "\0"),
        ("nul-tail", base + "\0"),
        ("nl-tail", base + "\n\n"),
        ("nl-16", base + "\n" * 16),
        ("nl-17", base + "\n" * 17),
        ("nl-mid", base[:2] + "\n" + base[2:] if len(base) >= 2 else "a\nb"),
        ("nl-lead", "\n" + base),
        ("nl-nul-tail", base + "\n\0\n"),
        ("quotes", base + "'\"\\ " + pwn + " " + SECRET),
        ("unicode", base + "é提交"),
        ("base64-specials", base + "???~~~"),
    ]


def whole_payloads(base_text: str):
    return [
        ("empty-input", ""),
        ("garbage", "not json " + SECRET),
        ("truncated", base_text[:-3]),
        ("two-docs", base_text + base_text),
        ("trailing-garbage", base_text + " x"),
        ("array", "[]"),
        ("string", '"' + SECRET + '"'),
        ("null", "null"),
    ]


def utf8_locale() -> str:
    listed = subprocess.run(["locale", "-a"], capture_output=True, text=True).stdout.split()
    norm = {name.lower().replace("-", ""): name for name in listed}
    for want in ("C.UTF-8", "en_US.UTF-8"):
        if want.lower().replace("-", "") in norm:
            return norm[want.lower().replace("-", "")]
    raise SystemExit("FAIL: no C.UTF-8 or en_US.UTF-8 locale; stall cases require UTF-8")


def git_env(home: str | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    if home:
        env.update(GIT_ENV, HOME=home, XDG_CONFIG_HOME=os.path.join(home, ".config"))
    return env


def has_baseline_commit() -> bool:
    proc = subprocess.run(
        ["git", "-c", f"safe.directory={REPO}", "-C", str(REPO), "cat-file", "-e", f"{BASELINE_COMMIT}^{{commit}}"],
        env=git_env(),
        capture_output=True,
    )
    return proc.returncode == 0


def put(obj, path, value):
    copied = json.loads(json.dumps(obj))
    cur = copied
    for key in path[:-1]:
        cur = cur.setdefault(key, {})
    cur[path[-1]] = value
    return copied


def dig(obj, path):
    for key in path:
        obj = obj[key]
    return obj


def field_cases(name: str, base: dict, fields: list[tuple[str, ...]]):
    cases = []
    for path in fields:
        for label, value in variants(str(dig(base, path))):
            cases.append((f"{name}/{'.'.join(path)}/{label}", jtext(put(base, path, value))))
    for label, text in whole_payloads(jtext(base)):
        cases.append((f"{name}/whole/{label}", text))
    return cases


class Sandbox:
    def __init__(self, mode: str, locale_name: str):
        self.mode = mode
        self.root = os.path.realpath(tempfile.mkdtemp(prefix=f"hook-rem-reads-{mode}."))
        self.plugin = os.path.join(self.root, "plugin")
        self.uid = str(os.getuid())
        self.locale = locale_name
        for rel in ("tmp", "home", "shim", "git-home/.config"):
            os.makedirs(os.path.join(self.root, rel), exist_ok=True)
        self._install(mode)
        self._fixtures()

    def _install(self, mode: str) -> None:
        os.makedirs(self.plugin, exist_ok=True)
        shutil.copytree(
            REPO / "hooks",
            os.path.join(self.plugin, "hooks"),
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        if mode == "baseline":
            archive = subprocess.run(
                ["git", "-c", f"safe.directory={REPO}", "-C", str(REPO), "archive", BASELINE_COMMIT, *TARGET_HOOKS],
                check=True,
                capture_output=True,
                env=git_env(),
            ).stdout
            subprocess.run(["tar", "-x", "-C", self.plugin], input=archive, check=True)
        elif mode == "fallback":
            # Bypass merged jq calls completely so every hook executes only its per-field jq fallback.
            for rel in TARGET_HOOKS:
                target = Path(self.plugin) / rel
                text = target.read_text(encoding="utf-8")
                text = text.replace("\nfields=$(", '\nfields=""; false && fields=$(')
                text = text.replace("\nsummary_fields=$(", '\nsummary_fields=""; false && summary_fields=$(')
                text = text.replace("\n  receipt_fields=$(", '\n  receipt_fields=""; false && receipt_fields=$(')
                target.write_text(text, encoding="utf-8")

    def git(self, *args: str, cwd: str | None = None) -> str:
        proc = subprocess.run(
            ["git", *args],
            cwd=cwd,
            env=git_env(os.path.join(self.root, "git-home")),
            check=True,
            capture_output=True,
            text=True,
        )
        return proc.stdout.strip()

    def _fixtures(self) -> None:
        # 1. Fake ccl-skills checkout + transcripts for skill-extraction-gate-stop.sh
        self.ccl_repo = os.path.join(self.root, "ccl-checkout")
        for slug in ("skill-extraction-workflow", "sample-skill"):
            sdir = os.path.join(self.ccl_repo, "skills", slug)
            os.makedirs(sdir, exist_ok=True)
            with open(os.path.join(sdir, "SKILL.md"), "w", encoding="utf-8") as fh:
                fh.write(f"---\nname: {slug}\n---\nbody\n")
        self.tx_uninvoked = os.path.join(self.root, "tx-uninvoked.jsonl")
        edit_target = os.path.join(self.ccl_repo, "skills/sample-skill/SKILL.md")
        uninvoked_events = [
            {"type": "user", "message": {"role": "user", "content": "edit skill"}},
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [{"type": "tool_use", "id": "e1", "name": "Edit", "input": {"file_path": edit_target}}],
                },
            },
            {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "e1", "content": "ok"}]}},
        ]
        with open(self.tx_uninvoked, "w", encoding="utf-8") as fh:
            for ev in uninvoked_events:
                fh.write(json.dumps(ev) + "\n")

        self.tx_invoked = os.path.join(self.root, "tx-invoked.jsonl")
        invoked_events = [
            *uninvoked_events,
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "sk1",
                            "name": "Skill",
                            "input": {"skill": "ccl-skills:skill-extraction-workflow"},
                        }
                    ],
                },
            },
            {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "sk1", "content": "loaded"}]}},
        ]
        with open(self.tx_invoked, "w", encoding="utf-8") as fh:
            for ev in invoked_events:
                fh.write(json.dumps(ev) + "\n")

        # 2. Git repo + linked worktree + receipt path for review-covers-head, post-merge-cleanup
        self.repo = os.path.join(self.root, "repo")
        os.makedirs(self.repo)
        self.git("init", "-q", "-b", "main", cwd=self.repo)
        self.git("remote", "add", "origin", "https://github.com/acme/demo.git", cwd=self.repo)
        with open(os.path.join(self.repo, "file.txt"), "w", encoding="utf-8") as fh:
            fh.write("v1\n")
        self.git("add", "file.txt", cwd=self.repo)
        self.git("commit", "-q", "-m", "c1", cwd=self.repo)
        self.c1 = self.git("rev-parse", "HEAD", cwd=self.repo)
        self.git("update-ref", "refs/remotes/origin/main", self.c1, cwd=self.repo)
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main", cwd=self.repo)
        with open(os.path.join(self.repo, "file.txt"), "w", encoding="utf-8") as fh:
            fh.write("v2\n")
        self.git("add", "file.txt", cwd=self.repo)
        self.git("commit", "-q", "-m", "c2", cwd=self.repo)
        self.c2 = self.git("rev-parse", "HEAD", cwd=self.repo)
        self.feat_wt = os.path.join(self.root, "repo-feat")
        self.git("worktree", "add", "-q", "-b", "feat", self.feat_wt, self.c1, cwd=self.repo)

        git_dir = self.git("rev-parse", "--absolute-git-dir", cwd=self.repo)
        self.receipt_dir = os.path.join(git_dir, "ccl-code-review")
        os.makedirs(self.receipt_dir, exist_ok=True)
        self.receipt_path = os.path.join(self.receipt_dir, "last-review.json")

        self.auth_dir = os.path.join(self.root, "tmp", f"ccl-skills-merge-auth-{self.uid}")
        shim = os.path.join(self.root, "shim", "jq")
        with open(shim, "w", encoding="utf-8") as fh:
            fh.write(f'#!/bin/sh\necho x >> "$JQ_COUNT_FILE"\nexec "{shutil.which("jq")}" "$@"\n')
        os.chmod(shim, stat.S_IRWXU)

    def write_receipt(self, text: str | None) -> None:
        if text is None:
            if os.path.lexists(self.receipt_path):
                os.unlink(self.receipt_path)
            return
        os.makedirs(self.receipt_dir, exist_ok=True)
        with open(self.receipt_path, "w", encoding="utf-8", errors="surrogatepass") as fh:
            fh.write(text.replace("<C1>", self.c1).replace("<C2>", self.c2))

    def env(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        env = {
            "PATH": os.environ["PATH"],
            "HOME": os.path.join(self.root, "home"),
            "TMPDIR": os.path.join(self.root, "tmp"),
            "LC_ALL": self.locale,
        }
        if extra:
            env.update(extra)
        return env

    def norm(self, data: bytes) -> str:
        text = data.decode("utf-8", "backslashreplace")
        for spelling in (
            json.dumps(self.root)[1:-1],
            json.dumps(self.root, ensure_ascii=False)[1:-1],
            self.root,
        ):
            text = text.replace(spelling, "<T>")
        text = text.replace(self.c2, "<C2>").replace(self.c1, "<C1>")
        text = text.replace(self.c2[:12], "<C2_SHORT>").replace(self.c1[:12], "<C1_SHORT>")
        text = text.replace(f"merge-auth-{self.uid}", "merge-auth-<UID>")
        return EPOCH_TOKEN_RE.sub(".epoch.<EPOCH>", text)

    def run(self, script: str, payload: str, cwd: str | None = None, extra_env: dict[str, str] | None = None, timeout: int = 30) -> dict:
        expanded = (
            payload.replace("<T>", json.dumps(self.root)[1:-1])
            .replace("<C1>", self.c1)
            .replace("<C2>", self.c2)
        )
        proc = subprocess.Popen(
            ["bash", os.path.join(self.plugin, script)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd or self.root,
            env=self.env(extra_env),
            start_new_session=True,
        )
        try:
            out, err = proc.communicate(expanded.encode("utf-8", "surrogatepass"), timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            return {"rc": f"timeout after {timeout}s", "stdout": "", "stderr": ""}
        return {
            "rc": proc.returncode,
            "stdout": self.norm(out),
            "stderr": BASH_DIAGNOSTIC_LINE.sub(r"\1: line <N>: ", self.norm(err)),
        }

    def tmp_markers(self) -> dict[str, str]:
        tmp_dir = os.path.join(self.root, "tmp")
        out = {}
        for name in sorted(os.listdir(tmp_dir)):
            full = os.path.join(tmp_dir, name)
            if name.startswith("skill-extraction-gate-") and os.path.isfile(full):
                with open(full, "rb") as fh:
                    out[name] = self.norm(fh.read())
            elif name == "ccl-skills-cliflag" and os.path.isdir(full):
                for sub in sorted(os.listdir(full)):
                    sfull = os.path.join(full, sub)
                    if os.path.isfile(sfull):
                        with open(sfull, "rb") as fh:
                            out[f"cliflag/{sub}"] = self.norm(fh.read())
        return out

    def grants_state(self) -> dict[str, object]:
        if not os.path.isdir(self.auth_dir):
            return {}
        raw: dict[str, str] = {}
        for name in sorted(os.listdir(self.auth_dir)):
            full = os.path.join(self.auth_dir, name)
            if os.path.isfile(full):
                with open(full, "rb") as fh:
                    raw[name] = fh.read().decode("utf-8", "backslashreplace")
        normalized: dict[str, object] = {}
        for name, val in raw.items():
            if name.endswith((".epoch", ".grant-epoch")):
                base = name.rsplit(".", 1)[0]
                normalized[f"{base}:epochs_match"] = (
                    raw.get(f"{base}.epoch") == raw.get(f"{base}.grant-epoch")
                    and bool(raw.get(f"{base}.epoch"))
                )
                normalized[f"{name}:present"] = bool(val.strip())
            else:
                normalized[name] = self.norm(val.encode("utf-8", "backslashreplace"))
        return normalized

    def check_not_executed(self) -> None:
        for top, _dirs, files in os.walk(self.root):
            if "PWNED" in files:
                raise AssertionError(f"payload text was executed: {top}/PWNED exists")

    def reset(self) -> None:
        self.check_not_executed()
        tmp_dir = os.path.join(self.root, "tmp")
        shutil.rmtree(tmp_dir, ignore_errors=True)
        os.makedirs(tmp_dir, mode=0o700, exist_ok=True)
        self.write_receipt(None)

    def close(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)


def group_extraction_stop(sb: Sandbox, record) -> None:
    base = {
        "session_id": "S-ext",
        "stop_hook_active": False,
        "transcript_path": "<T>/tx-uninvoked.jsonl",
        "cwd": "<T>/ccl-checkout",
    }
    for case_id, payload in field_cases(
        "extraction-stop",
        base,
        [("session_id",), ("stop_hook_active",), ("transcript_path",), ("cwd",)],
    ):
        sb.reset()
        res = sb.run(EXTRACTION_STOP, payload, cwd=sb.ccl_repo)
        res["again"] = sb.run(EXTRACTION_STOP, payload, cwd=sb.ccl_repo)
        res["markers"] = sb.tmp_markers()
        record(case_id, res)

    # No-session branch where stop_hook_active governs loop prevention.
    for label, val in variants("true") + [("bool-true", True), ("bool-false", False), ("str-false", "false")]:
        sb.reset()
        obj = {"transcript_path": "<T>/tx-uninvoked.jsonl", "cwd": "<T>/ccl-checkout"}
        if val is not MISSING:
            obj["stop_hook_active"] = val
        res = sb.run(EXTRACTION_STOP, jtext(obj), cwd=sb.ccl_repo)
        res["markers"] = sb.tmp_markers()
        record(f"extraction-stop/nosession-active/{label}", res)

    # Invoked transcript allows cleanly.
    sb.reset()
    inv_payload = jtext(dict(base, transcript_path="<T>/tx-invoked.jsonl"))
    res = sb.run(EXTRACTION_STOP, inv_payload, cwd=sb.ccl_repo)
    res["markers"] = sb.tmp_markers()
    record("extraction-stop/scenario/invoked", res)


def group_review_covers_head(sb: Sandbox, record) -> None:
    base_input = {"tool_input": {"command": "gh pr create --fill"}, "cwd": "<T>/repo"}
    receipt_base = {
        "head": "<C1>",
        "worktree_clean": True,
        "mode": "challenge",
        "status": "passed",
        "recorded_at": "2026-11-23T00:00:00Z",
    }
    for case_id, payload in field_cases("review-input", base_input, [("tool_input", "command"), ("cwd",)]):
        sb.reset()
        sb.write_receipt(jtext(receipt_base))
        record(case_id, sb.run(REVIEW_COVERS, payload, cwd=sb.repo))

    for case_id, receipt_text in field_cases(
        "review-receipt",
        receipt_base,
        [("head",), ("worktree_clean",), ("mode",), ("status",), ("recorded_at",)],
    ):
        sb.reset()
        sb.write_receipt(receipt_text)
        record(case_id, sb.run(REVIEW_COVERS, jtext(base_input), cwd=sb.repo))

    for s_label, r_obj in (
        ("no-receipt", None),
        ("covered-passed", dict(receipt_base, head="<C2>", status="passed")),
        ("covered-findings", dict(receipt_base, head="<C2>", status="findings")),
        ("covered-dirty", dict(receipt_base, head="<C2>", worktree_clean=False, status="passed")),
    ):
        sb.reset()
        sb.write_receipt(None if r_obj is None else jtext(r_obj))
        record(f"review-scenario/{s_label}", sb.run(REVIEW_COVERS, jtext(base_input), cwd=sb.repo))


def group_post_merge_cleanup(sb: Sandbox, record) -> None:
    base = {
        "tool_input": {"command": "gh pr merge 42 --squash"},
        "tool_response": "Merged pull request #42",
        "cwd": "<T>/repo",
    }
    for case_id, payload in field_cases(
        "post-merge",
        base,
        [("tool_input", "command"), ("tool_response",), ("cwd",)],
    ):
        sb.reset()
        record(case_id, sb.run(POST_MERGE, payload, cwd=sb.repo))

    for label, resp_obj in (
        ("obj-ok", {"exit_code": 0, "is_error": False, "output": "Merged #42"}),
        ("obj-nonzero", {"exit_code": 1, "is_error": False, "output": "Merged #42"}),
        ("obj-str-zero", {"exitCode": "0", "output": "Merged #42"}),
        ("obj-str-neg", {"returncode": "-1", "output": "Merged #42"}),
        ("obj-is-error", {"exit_code": 0, "is_error": True, "output": "Merged #42"}),
        ("obj-interrupted", {"interrupted": True, "output": "Merged #42"}),
        ("obj-queued", {"exit_code": 0, "output": "will be automatically merged when pipeline succeeds"}),
        ("obj-conflict", {"exit_code": 0, "output": "CONFLICT: cannot be merged"}),
        ("obj-quotes", {"exit_code": 0, "output": "ok '\" $(touch PWNED) " + SECRET}),
    ):
        sb.reset()
        record(
            f"post-merge/resp-obj/{label}",
            sb.run(POST_MERGE, jtext(dict(base, tool_response=resp_obj)), cwd=sb.repo),
        )


def group_unverified_cli_flag(sb: Sandbox, record) -> None:
    base = {"tool_input": {"command": "glab mr list --state opened"}, "session_id": "S-cli"}
    for case_id, payload in field_cases("cli-flag", base, [("tool_input", "command"), ("session_id",)]):
        sb.reset()
        res = sb.run(CLI_FLAG, payload, cwd=sb.repo)
        res["second"] = sb.run(CLI_FLAG, payload, cwd=sb.repo)
        res["markers"] = sb.tmp_markers()
        record(case_id, res)

    sb.reset()
    compound = jtext({"tool_input": {"command": "glab mr list --state opened && gh pr list --state open"}, "session_id": "S-two"})
    r1 = sb.run(CLI_FLAG, compound, cwd=sb.repo)
    r2 = sb.run(CLI_FLAG, compound, cwd=sb.repo)
    r3 = sb.run(CLI_FLAG, compound, cwd=sb.repo)
    record("cli-flag/scenario/compound-dedup", {"r1": r1, "r2": r2, "r3": r3, "markers": sb.tmp_markers()})


def group_stall_and_env(sb: Sandbox, record) -> None:
    for label, suffix, capped_suffix in (
        ("newlines", "\n" * 200000, "\n" * 200000),
        ("newlines-in-bound", "\n" * 60000, "\n" * 60000),
        ("nuls", "\0" * 800000, "\0" * 100000),
        ("apostrophes", "'" * 900000, "'" * 900000),
    ):
        runs = {
            "extraction-stop": (
                EXTRACTION_STOP,
                {
                    "session_id": "S-stall",
                    "transcript_path": "<T>/tx-uninvoked.jsonl",
                    "cwd": "<T>/ccl-checkout" + suffix,
                },
                sb.ccl_repo,
            ),
            "review-covers": (
                REVIEW_COVERS,
                {"tool_input": {"command": "gh pr create --fill" + suffix}, "cwd": "<T>/repo"},
                sb.repo,
            ),
            "post-merge": (
                POST_MERGE,
                {
                    "tool_input": {"command": "gh pr merge 42 --squash" + suffix},
                    "tool_response": "Merged #42",
                    "cwd": "<T>/repo",
                },
                sb.repo,
            ),
            "cli-flag": (
                CLI_FLAG,
                {"tool_input": {"command": "glab mr list --state opened" + capped_suffix}, "session_id": "S-cf"},
                sb.repo,
            ),
        }
        for name, (script, payload, cwd) in runs.items():
            sb.reset()
            if name == "review-covers":
                sb.write_receipt(jtext({"head": "<C1>", "worktree_clean": True, "mode": "review", "status": "passed", "recorded_at": "t"}))
            res = sb.run(script, jtext(payload), cwd=cwd, timeout=STALL_SECONDS)
            res["markers"] = sb.tmp_markers()
            res["grants"] = sb.grants_state()
            record(f"stall/{name}/{label}", res)

    quoted = "'" * 40000
    poison_env = {
        "fields": "inherited",
        "fields_read": "1",
        "receipt_fields": "inherited",
        "receipt_read": "1",
        "hf_cmd": "touch PWNED",
        "hf_sid": "S-poison",
        "hf_session": "S-poison",
    }
    env_runs = {
        "extraction-stop": (
            EXTRACTION_STOP,
            {"session_id": "S-env", "transcript_path": "<T>/tx-uninvoked.jsonl", "cwd": "<T>/ccl-checkout " + quoted},
            sb.ccl_repo,
        ),
        "review-covers": (
            REVIEW_COVERS,
            {"tool_input": {"command": "gh pr create --fill " + quoted}, "cwd": "<T>/repo"},
            sb.repo,
        ),
        "post-merge": (
            POST_MERGE,
            {"tool_input": {"command": "gh pr merge 42 --squash " + quoted}, "tool_response": "Merged #42", "cwd": "<T>/repo"},
            sb.repo,
        ),
        "cli-flag": (
            CLI_FLAG,
            {"tool_input": {"command": "glab mr list --state opened " + quoted}, "session_id": "S-env"},
            sb.repo,
        ),
    }
    for name, (script, payload, cwd) in env_runs.items():
        sb.reset()
        if name == "review-covers":
            sb.write_receipt(jtext({"head": "<C1>", "worktree_clean": True, "mode": "review", "status": "passed", "recorded_at": "t"}))
        res = sb.run(script, jtext(payload), cwd=cwd, extra_env=poison_env, timeout=STALL_SECONDS)
        res["markers"] = sb.tmp_markers()
        res["grants"] = sb.grants_state()
        record(f"exported-fields/{name}", res)


GROUPS = (
    group_extraction_stop,
    group_review_covers_head,
    group_post_merge_cleanup,
    group_unverified_cli_flag,
    group_stall_and_env,
)


def count_jq(sb: Sandbox) -> dict[str, int]:
    runs = {
        "extraction-stop-blocked": (
            EXTRACTION_STOP,
            {"session_id": "S-cnt", "stop_hook_active": False, "transcript_path": "<T>/tx-uninvoked.jsonl", "cwd": "<T>/ccl-checkout"},
            sb.ccl_repo,
            None,
        ),
        "extraction-stop-nosession-blocked": (
            EXTRACTION_STOP,
            {"stop_hook_active": False, "transcript_path": "<T>/tx-uninvoked.jsonl", "cwd": "<T>/ccl-checkout"},
            sb.ccl_repo,
            None,
        ),
        "extraction-stop-invoked": (
            EXTRACTION_STOP,
            {"session_id": "S-cnt2", "stop_hook_active": False, "transcript_path": "<T>/tx-invoked.jsonl", "cwd": "<T>/ccl-checkout"},
            sb.ccl_repo,
            None,
        ),
        "extraction-stop-nosession-active": (
            EXTRACTION_STOP,
            {"stop_hook_active": True, "transcript_path": "<T>/tx-uninvoked.jsonl", "cwd": "<T>/ccl-checkout"},
            sb.ccl_repo,
            None,
        ),
        "review-covers-head-passed": (
            REVIEW_COVERS,
            {"tool_input": {"command": "gh pr create --fill"}, "cwd": "<T>/repo"},
            sb.repo,
            {"head": "<C2>", "worktree_clean": True, "mode": "challenge", "status": "passed", "recorded_at": "2026-11-23T00:00:00Z"},
        ),
        "review-covers-head-remind": (
            REVIEW_COVERS,
            {"tool_input": {"command": "gh pr create --fill"}, "cwd": "<T>/repo"},
            sb.repo,
            {"head": "<C1>", "worktree_clean": True, "mode": "review", "status": "passed", "recorded_at": "2026-11-23T00:00:00Z"},
        ),
        "post-merge-cleanup-remind": (
            POST_MERGE,
            {"tool_input": {"command": "gh pr merge 42 --squash"}, "tool_response": {"exit_code": 0, "output": "Merged #42"}, "cwd": "<T>/repo"},
            sb.repo,
            None,
        ),
        "unverified-cli-flag-remind": (
            CLI_FLAG,
            {"tool_input": {"command": "glab mr list --state opened"}, "session_id": "S-cnt"},
            sb.repo,
            None,
        ),
    }
    counts: dict[str, int] = {}
    for name, (script, payload, cwd, receipt_obj) in runs.items():
        sb.reset()
        if receipt_obj is not None:
            sb.write_receipt(jtext(receipt_obj))
        count_file = os.path.join(sb.root, "jq-count")
        open(count_file, "w", encoding="utf-8").close()
        extra = {
            "PATH": os.path.join(sb.root, "shim") + os.pathsep + os.environ["PATH"],
            "JQ_COUNT_FILE": count_file,
        }
        res = sb.run(script, jtext(payload), cwd=cwd, extra_env=extra)
        with open(count_file, encoding="utf-8") as fh:
            counts[name] = len(fh.read().splitlines())
        if res["rc"] != 0 or counts[name] < 1:
            raise AssertionError(f"jq count run for {name} failed: {res}, {counts[name]} jq processes")
    return counts


PEAK_PROBE = """import resource, subprocess, sys
with open(sys.argv[1], 'rb') as fh:
    subprocess.run(sys.argv[2:], stdin=fh, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
r = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
print(r if sys.platform == 'darwin' else r * 1024)
"""


def peak_ratios(sb: Sandbox) -> dict[str, float]:
    payloads = {
        "post-merge": (
            POST_MERGE,
            {"tool_input": {"command": "gh pr merge 42 --squash"}, "tool_response": "ok" + "\0" * 800000, "cwd": "<T>/repo"},
            ".tool_response",
        ),
    }
    ratios: dict[str, float] = {}
    for name, (script, payload, jq_expr) in payloads.items():
        sb.reset()
        path = os.path.join(sb.root, "peak.json")
        with open(path, "w", encoding="utf-8", errors="surrogatepass") as fh:
            fh.write(jtext(payload).replace("<T>", json.dumps(sb.root)[1:-1]))

        def peak(*cmd: str) -> int:
            out = subprocess.run(
                [sys.executable, "-c", PEAK_PROBE, path, *cmd],
                cwd=sb.root,
                env=sb.env(),
                capture_output=True,
                text=True,
                timeout=60,
                check=True,
            )
            return int(out.stdout.strip())

        ratios[name] = round(peak("bash", os.path.join(sb.plugin, script)) / peak("jq", "-r", jq_expr), 2)
    return ratios


def walk_runs(result: dict):
    if "rc" in result:
        yield result
    for value in result.values():
        if isinstance(value, dict):
            yield from walk_runs(value)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    yield from walk_runs(item)


def run_unit(mode: str, group, locale_name: str):
    results: dict[str, dict] = {}

    def record(case_id: str, result: dict) -> None:
        if case_id in results:
            raise AssertionError(f"duplicate case id: {case_id}")
        results[case_id] = result

    sb = Sandbox(mode, locale_name)
    try:
        if group is None:
            return {}, {"jq_counts": count_jq(sb), "peak_ratios": peak_ratios(sb)}
        group(sb, record)
        sb.check_not_executed()
        return results, {}
    finally:
        sb.close()


def collect(mode: str, locale_name: str):
    results: dict[str, dict] = {}
    meta: dict[str, dict] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(GROUPS) + 1) as pool:
        for part, part_meta in pool.map(lambda g: run_unit(mode, g, locale_name), (*GROUPS, None)):
            if set(part) & set(results):
                raise AssertionError("duplicate case ids across groups")
            results.update(part)
            meta.update(part_meta)
    return results, meta


def summary(obj: dict) -> str:
    text = json.dumps(obj, sort_keys=True, ensure_ascii=False)
    return text if len(text) <= 400 else text[:400] + "..."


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


def main() -> int:
    for tool in ("jq", "git", "python3"):
        if not shutil.which(tool):
            print(f"FAIL: {tool} is required", file=sys.stderr)
            return 1

    have_baseline = has_baseline_commit()
    if os.environ.get("REQUIRE_BASELINE") == "1" and not have_baseline:
        print(
            f"FAIL: REQUIRE_BASELINE=1 set, but baseline commit {BASELINE_COMMIT} is absent",
            file=sys.stderr,
        )
        return 1

    locale_name = utf8_locale()
    ref_mode = "baseline" if have_baseline else "fallback"
    ref_results, ref_meta = collect(ref_mode, locale_name)
    cand_results, cand_meta = collect("candidate", locale_name)

    failures: list[str] = []

    timed_out = sorted(
        k
        for k, v in cand_results.items()
        if any(str(r.get("rc", "")).startswith("timeout") for r in walk_runs(v))
    )
    if timed_out:
        failures.append(f"candidate timed out in: {timed_out[:5]}")

    if sorted(ref_results) != sorted(cand_results):
        failures.append(
            f"case set differs: missing={sorted(set(ref_results) - set(cand_results))[:5]}, "
            f"extra={sorted(set(cand_results) - set(ref_results))[:5]}"
        )

    # Compare the whole output: each baseline message must equal its exact current wording.
    if have_baseline:
        for run in walk_runs(ref_results):
            run["stdout"] = retext(run["stdout"], TRANSLATED)

    for case_id in sorted(set(ref_results) & set(cand_results)):
        if cand_results[case_id] != ref_results[case_id]:
            failures.append(
                f"{case_id} differs from {ref_mode}:\n"
                f"  expected:  {summary(ref_results[case_id])}\n"
                f"  candidate: {summary(cand_results[case_id])}"
            )

    for case_id, result in sorted(cand_results.items()):
        if any(SECRET in r.get("stderr", "") for r in walk_runs(result)):
            failures.append(f"{case_id}: payload secret leaked to stderr")

    # Also verify that the fallback-forced copy matches 788470c on jq counts when 788470c is present,
    # proving shallow-clone fallback mode stays faithful to 788470c.
    if have_baseline:
        fb_sb = Sandbox("fallback", locale_name)
        try:
            fb_counts = count_jq(fb_sb)
        finally:
            fb_sb.close()
        if fb_counts != ref_meta["jq_counts"]:
            failures.append(
                f"shallow-clone fallback jq_counts drifted from {BASELINE}: "
                f"fallback={fb_counts} vs {BASELINE}={ref_meta['jq_counts']}"
            )

    for name, saved in sorted(JQ_SAVED.items()):
        base_cnt = ref_meta["jq_counts"][name]
        cand_cnt = cand_meta["jq_counts"][name]
        want = base_cnt - saved
        if cand_cnt != want:
            failures.append(
                f"{name} starts {cand_cnt} jq processes; expected {want} (reference {base_cnt}, saved {saved})"
            )

    for name, ratio in sorted(cand_meta["peak_ratios"].items()):
        base_ratio = ref_meta["peak_ratios"][name]
        limit = base_ratio * 1.25 + 0.15
        if ratio > limit:
            failures.append(
                f"{name} peaks at {ratio:.2f}x plain jq read; at most {limit:.2f}x allowed (reference {base_ratio:.2f}x)"
            )

    for failure in failures:
        print(f"FAIL: {failure}", file=sys.stderr)
    if failures:
        return 1

    print(
        f"ok: {len(cand_results)} remaining-hook differential cases match {ref_mode}, "
        f"jq counts {cand_meta['jq_counts']} (reference {ref_meta['jq_counts']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
