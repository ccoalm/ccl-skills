#!/usr/bin/env python3
"""Check WP-2b load triggers, Markdown targets, self-pointers, and CLI recipes.

Reads the tree under --repo. For `tighten-doc` and `platform-release-engineering`
it verifies that:
  1. every relocated rule section keeps a co-located 1-hop load trigger in the
     entrypoint section where the decision fires;
  2. every referenced Markdown target in `SKILL.md` and `references/*.md`
     (outside fenced code blocks) exists;
  3. no `references/*.md` file points at itself; and
  4. the embedded `compile.sh` and `build.sh` shell recipes in
     `skills/platform-release-engineering/references/deploy-cli-concrete-recipe.md`
     handle leading-dash artifact names, dotfiles, empty `./output` directories,
     and `-e`/`-n` registry passwords safely under `set -euo pipefail`.

`--self-test` proves each check can fail in isolation: every generated mutant
must fail ONLY its owning check ID.
"""

from __future__ import annotations

import argparse
import os
import posixpath
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
from collections.abc import Callable
from pathlib import Path

SKILLS = ("tighten-doc", "platform-release-engineering")
RECIPE_REL = "skills/platform-release-engineering/references/deploy-cli-concrete-recipe.md"

# check id -> (skill, slice start marker, slice end marker, needle groups).
# Every group must be satisfied by a single bullet inside the slice.
TRIGGER_CHECKS: dict[str, tuple[str, str, str, tuple[tuple[str, ...], ...]]] = {
    "tighten_delete6_dedup_trigger": (
        "tighten-doc",
        "## DELETE (废话 — cut these)",
        "## KEEP (实质 — NOT filler; deleting them drops a decision)",
        (("重复", "references/writing-judgments.md"),),
    ),
    "tighten_form_craft_triggers": (
        "tighten-doc",
        "## FORM",
        "## RESTRAINT",
        (
            ("门里若含「同类怎么做」的前提，它仍欠本条", "references/self-benchmark-baseline.md"),
            ("断言写到证据等级为止", "改写任何断言的口气", "references/writing-judgments.md"),
            ("图种由主张形态定", "references/figure-and-table-craft.md"),
        ),
    ),
    "tighten_exec_card_trigger": (
        "tighten-doc",
        "## 执行卡精简范式 (domain/execution cards only)",
        "## 句子层（吸收 Strunk 与 Google Tech Writing，仅取中文交付文档适用项）",
        (
            ("执行卡／域卡", "references/execution-card-patterns.md"),
            ("Applicability guard — this 范式 is ONLY for 执行/域卡",),
        ),
    ),
    "tighten_sentence_craft_trigger": (
        "tighten-doc",
        "## 句子层（吸收 Strunk 与 Google Tech Writing，仅取中文交付文档适用项）",
        "## 中文自然表达（吸收 humanizer-cn 的交付文档子集）",
        (
            ("歧义代词消歧：它 / 它们 / 其 必须先有名词、后有代词",),
            ("首句须准确预告本段内容，叙事或推导可按阅读目的组织",),
            ("主动语态", "references/writing-judgments.md"),
        ),
    ),
    "tighten_humanizer_cn_trigger": (
        "tighten-doc",
        "## 中文自然表达（吸收 humanizer-cn 的交付文档子集）",
        "## COMMENT-SAFE EDITING (hard rule)",
        (("AI 腔", "references/writing-judgments.md"),),
    ),
    "tighten_workflow_closeout_triggers": (
        "tighten-doc",
        "## WORKFLOW",
        "## Reference Loading",
        (
            ("每次调用都必须先读两份细则，不按场景挑", "references/writing-judgments.md", "references/closeout-reread.md"),
            ("收尾前必过 closeout 闸", "发布、同步、commit、push", "references/closeout-reread.md"),
            (
                "逐面判定，未判定不得报「已更新 / 已同步」：**①投放与定位都要回读远端",
                "旧版退役只用可逆做法，本条不授权删除",
                "references/delivery-face-closeout.md",
            ),
        ),
    ),
    "tighten_workflow_bulk_guard_before_steps": (
        "tighten-doc",
        "## WORKFLOW",
        "0. 读者批注：判根因类、全文修同类",
        (("Global boilerplate-strip + retitle = per-card guarded",),),
    ),
    "release_r2_tag_provenance_trigger": (
        "platform-release-engineering",
        "### R2 — Build pipeline is reproducible from source + version tag",
        "### R3 — Deploy is declarative; bash scripts are bootstrap, not lifecycle",
        (("committed", "git show", "references/deploy-pipeline.md"),),
    ),
    "release_r11_settings_policy_trigger": (
        "platform-release-engineering",
        "### R11 — Persisted settings migrations preserve scope and intent",
        "### R12 — CLI package distribution and self-update are release surfaces",
        (("persisted", "managed", "references/secret-and-config-management.md"),),
    ),
    "release_r12_cli_self_update_trigger": (
        "platform-release-engineering",
        "### R12 — CLI package distribution and self-update are release surfaces",
        "### R13 — Drain a job-executing worker pool before disruptive reconfig or restart",
        (("installer", "signed", "references/deploy-pipeline.md"),),
    ),
    "release_r13_worker_drain_trigger": (
        "platform-release-engineering",
        "### R13 — Drain a job-executing worker pool before disruptive reconfig or restart",
        "## Workflow",
        (("worker pool", "drain", "references/rollback-playbook.md"),),
    ),
    "release_decision_manifest_trigger": (
        "platform-release-engineering",
        "## Decision Points",
        "## Common Pitfalls (observed, not blanket-prescribed)",
        (("Cross-repo integration layer", "references/version-authority-and-deprecation.md"),),
    ),
    "release_pitfalls_ci_runner_trigger": (
        "platform-release-engineering",
        "## Common Pitfalls (observed, not blanket-prescribed)",
        "## Sanitization and Provenance",
        (("When authoring a new CI bootstrap, runner config or deploy script, changing one", "external", "runner", "references/deploy-pipeline.md"),),
    ),
}
TARGETS_CHECK = "skill_reference_targets_exist"
SELF_POINTER_CHECK = "reference_self_pointer_free"
COMPILE_RECIPE_CHECK = "deploy_cli_compile_recipe_safe"
BUILD_RECIPE_CHECK = "deploy_cli_build_recipe_safe"
CHECK_COUNT = len(TRIGGER_CHECKS) + 4

_FENCE_OPEN = re.compile(r"^([ \t]*)(`{3,}|~{3,})([^\r\n]*)$")
_BULLET_START = re.compile(r"^([ \t]*)(?:[-*+]|\d+[.)])[ \t]+(.*)$")
_MD_LINK = re.compile(r"\[[^\]]*\]\(\s*(?:<([^>\n]+)>|([^)\s]+))[^)]*\)")
_MD_REF_DEF = re.compile(r"^[ \t]{0,3}\[[^\]\n]+\]:[ \t]*(?:\n[ \t]*)?<?([^\s>]+)>?", re.MULTILINE)
_BACKTICK = re.compile(r"`([^`\n]+)`")
_PROSE_REF = re.compile(r"(?<![A-Za-z0-9_./-])((?:\./|\.\./)*references/[A-Za-z0-9_.-]+\.md)(?![A-Za-z0-9_.-])")


def skill_md(slug: str) -> str:
    return f"skills/{slug}/SKILL.md"


def strip_fenced_blocks(text: str) -> str:
    out: list[str] = []
    closer: re.Pattern[str] | None = None
    for raw in text.splitlines():
        if closer is not None:
            if closer.match(raw):
                closer = None
            out.append("")
            continue
        m = _FENCE_OPEN.match(raw)
        if m and not (m.group(2)[0] == "`" and "`" in m.group(3)):
            ch = m.group(2)[0]
            n = len(m.group(2))
            closer = re.compile(rf"^[ \t]*{re.escape(ch)}{{{n},}}[ \t]*$")
            out.append("")
            continue
        out.append(raw)
    return "\n".join(out)


def load_corpus(repo: Path) -> dict[str, str]:
    corpus: dict[str, str] = {}
    for slug in SKILLS:
        skill_dir = repo / "skills" / slug
        paths = [skill_dir / "SKILL.md", *sorted((skill_dir / "references").glob("*.md"))]
        for path in paths:
            corpus[path.relative_to(repo).as_posix()] = path.read_text(encoding="utf-8")
    return corpus


def slice_between(text: str, start_marker: str, end_marker: str) -> tuple[int, int] | None:
    start = text.find(start_marker)
    if start < 0:
        return None
    end = text.find(end_marker, start + len(start_marker))
    return None if end < 0 else (start, end)


def extract_bullets(section: str) -> list[str]:
    bullets: list[list[str]] = []
    indent = 0
    for raw in strip_fenced_blocks(section).splitlines():
        if not raw.strip():
            continue
        match = _BULLET_START.match(raw)
        if match:
            indent = len(match.group(1).expandtabs(4))
            bullets.append([match.group(2).strip()])
        elif bullets and len(raw.expandtabs(4)) - len(raw.expandtabs(4).lstrip()) > indent:
            bullets[-1].append(raw.strip())
    return [" ".join(parts) for parts in bullets]


def md_targets(text: str) -> list[str]:
    un_fenced = strip_fenced_blocks(text)
    tokens = [m.group(1) for m in _BACKTICK.finditer(un_fenced)]
    no_inline_code = _BACKTICK.sub("", un_fenced)
    links = [m.group(1) or m.group(2) for m in _MD_LINK.finditer(no_inline_code)]
    links += [m.group(1) for m in _MD_REF_DEF.finditer(no_inline_code)]
    tokens += [m.group(1) for m in _PROSE_REF.finditer(no_inline_code)]
    targets = []
    for raw, is_link in [(t, True) for t in links] + [(t, False) for t in tokens]:
        token = raw.strip().split("#", 1)[0]
        if not token.endswith(".md") or "://" in token or set(token) & set("<>* "):
            continue
        if is_link or token.startswith(("references/", "./", "../")):
            targets.append(token)
    return targets


def extract_named_shell_block(doc: str, label: str) -> str | None:
    idx = doc.find(label)
    if idx < 0:
        return None
    m = re.search(r"```(?:sh|bash)\n(.*?)\n```", doc[idx:], re.DOTALL)
    return m.group(1) if m else None


def check_compile_recipe(doc: str) -> str | None:
    script = extract_named_shell_block(doc, "Embedded compile.sh:")
    if not script:
        return "missing Embedded compile.sh block"
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "ws"
        ws.mkdir()
        compile_sh = Path(tmp) / "compile.sh"
        compile_sh.write_text(script + "\n", encoding="utf-8")
        compile_sh.chmod(stat.S_IRWXU)

        build_ok = ws / "user_build.sh"
        build_ok.write_text(
            "#!/bin/sh\nmkdir -p output\nprintf 'ok\\n' > output/bootstrap.sh\n"
            "printf 'dot\\n' > output/.env.template\n"
            "printf 'dash\\n' > output/-dash-artifact.txt\n",
            encoding="utf-8",
        )
        env = {**os.environ, "CP_WORKSPACE": str(ws), "BUILD_SCRIPT": str(build_ok)}
        proc = subprocess.run(["/bin/bash", str(compile_sh)], capture_output=True, text=True, env=env)
        if proc.returncode != 0:
            return f"compile.sh failed on leading-dash/dotfile output (rc={proc.returncode}): {proc.stderr.strip()}"
        tar_path = ws / "output.tar.gz"
        if not tar_path.is_file():
            return "compile.sh did not produce $CP_WORKSPACE/output.tar.gz"
        with tarfile.open(tar_path, "r:gz") as tf:
            names = set()
            for raw_name in tf.getnames():
                norm = posixpath.normpath(raw_name)
                if norm.startswith("./"):
                    norm = norm[2:]
                if norm not in ("", "."):
                    names.add(norm)
        if "output.tar.gz" in names:
            return "compile.sh self-included output.tar.gz inside archive"
        expected = {"bootstrap.sh", ".env.template", "-dash-artifact.txt"}
        if names != expected:
            return f"compile.sh archive members {sorted(names)} != {sorted(expected)}"

        build_empty = ws / "empty_build.sh"
        build_empty.write_text("#!/bin/sh\nmkdir -p output\n", encoding="utf-8")
        env_empty = {**os.environ, "CP_WORKSPACE": str(ws), "BUILD_SCRIPT": str(build_empty)}
        proc_empty = subprocess.run(["/bin/bash", str(compile_sh)], capture_output=True, text=True, env=env_empty)
        if proc_empty.returncode == 0:
            return "compile.sh succeeded on empty ./output directory"

        # A symlinked ./output is refused for any target (sibling, workspace, ancestor),
        # and a rerun's cleanup removes the leftover link without emptying its target.
        linked = Path(tmp) / "linked_build_dir"
        linked.mkdir()
        (linked / "bootstrap.sh").write_text("ok\n", encoding="utf-8")
        for label, target in (("sibling", str(linked)), ("workspace", "."), ("ancestor", "..")):
            build_link = ws / f"link_{label}_build.sh"
            build_link.write_text(f"#!/bin/sh\nln -s {target!r} output\n", encoding="utf-8")
            env_link = {**os.environ, "CP_WORKSPACE": str(ws), "BUILD_SCRIPT": str(build_link)}
            for attempt in ("first run", "rerun"):
                proc_link = subprocess.run(["/bin/bash", str(compile_sh)], capture_output=True, text=True, env=env_link)
                if proc_link.returncode == 0:
                    return f"compile.sh packed a ./output symlinked to the {label} ({attempt})"
                if "not a symlink" not in proc_link.stderr:
                    return f"compile.sh failed on a ./output symlinked to the {label} without its symlink guard: {proc_link.stderr.strip()}"
                if (ws / "output.tar.gz").exists() or (ws / ".output.tar.gz.tmp").exists():
                    return f"compile.sh left an archive behind after refusing a ./output symlinked to the {label}"
                if not (linked / "bootstrap.sh").is_file():
                    return f"compile.sh cleanup emptied the directory a leftover ./output link pointed to ({label}, {attempt})"

        # A missing workspace is an error: compile.sh must stop before cleanup or build,
        # create nothing, and leave the directory it was launched from untouched.
        launch = Path(tmp) / "launch"
        (launch / "output").mkdir(parents=True)
        (launch / "output" / "keep.txt").write_text("launch\n", encoding="utf-8")
        not_dir = Path(tmp) / "not_a_dir"
        not_dir.write_text("file\n", encoding="utf-8")
        # Cases run most-specific first, so a fallback limited to one path shape still meets its own case.
        split_root = Path(tmp) / "split"
        (split_root / "checkout" / "ws").mkdir(parents=True)
        (split_root / "other" / "subdir").mkdir(parents=True)
        (split_root / "checkout" / "link").symlink_to(split_root / "other" / "subdir")
        cases = (
            ("regular file", not_dir, ()),
            ("missing component before ..", split_root / "checkout" / "link" / "missing" / ".." / ".." / "ws",
             (split_root / "other" / "subdir" / "missing", split_root / "other" / "ws")),
            ("missing", Path(tmp) / "fresh" / "ws", (Path(tmp) / "fresh",)),
        )
        for label, missing, must_not_exist in cases:
            proc_missing = subprocess.run(["/bin/bash", str(compile_sh)], capture_output=True, text=True, cwd=launch,
                                          env={**os.environ, "CP_WORKSPACE": str(missing), "BUILD_SCRIPT": str(build_ok)})
            if not (launch / "output" / "keep.txt").is_file() or (launch / ".gomod").exists():
                return f"compile.sh acted on its launch directory after a {label} workspace"
            for stray in must_not_exist:
                if stray.exists():
                    return f"compile.sh created {stray.name} for a {label} workspace"
            if proc_missing.returncode == 0:
                return f"compile.sh succeeded with a {label} workspace"

        # An existing workspace reached through `link/..` must not make mkdir create the
        # physical sibling path that cd never enters.
        checkout = Path(tmp) / "checkout"
        other_sub = Path(tmp) / "other" / "subdir"
        other_sub.mkdir(parents=True)
        (checkout / "ws").mkdir(parents=True)
        (checkout / "link").symlink_to(other_sub)
        proc_split = subprocess.run(["/bin/bash", str(compile_sh)], capture_output=True, text=True,
                                    env={**os.environ, "CP_WORKSPACE": str(checkout / "link" / ".." / "ws"), "BUILD_SCRIPT": str(build_ok)})
        if (Path(tmp) / "other" / "ws").exists():
            return "compile.sh created a workspace at a path cd never entered (link/.. split)"
        if proc_split.returncode != 0 or not (checkout / "ws" / "output.tar.gz").is_file():
            return f"compile.sh failed on an existing workspace reached through link/.. (rc={proc_split.returncode}): {proc_split.stderr.strip()}"

        # A relative CP_WORKSPACE must not resolve through CDPATH to a same-named directory.
        decoy_root = Path(tmp) / "cdpath_decoy"
        (decoy_root / "ws" / "output").mkdir(parents=True)
        (decoy_root / "ws" / "output" / "keep.txt").write_text("decoy\n", encoding="utf-8")
        env_rel = {**os.environ, "CP_WORKSPACE": "ws", "BUILD_SCRIPT": str(build_ok), "CDPATH": str(decoy_root)}
        # BUILD_SCRIPT must still see the caller's CDPATH.
        cdpath_probe = Path(tmp) / "cdpath_seen.txt"
        build_rel = ws / "rel_build.sh"
        build_rel.write_text(build_ok.read_text(encoding="utf-8") + f"printf '%s' \"$CDPATH\" > {str(cdpath_probe)!r}\n", encoding="utf-8")
        env_rel["BUILD_SCRIPT"] = str(build_rel)
        proc_rel = subprocess.run(["/bin/bash", str(compile_sh)], capture_output=True, text=True, env=env_rel, cwd=tmp)
        if not (decoy_root / "ws" / "output" / "keep.txt").is_file():
            return "compile.sh followed CDPATH and cleaned a decoy workspace"
        if proc_rel.returncode != 0:
            return f"compile.sh failed on a relative CP_WORKSPACE (rc={proc_rel.returncode}): {proc_rel.stderr.strip()}"
        if not cdpath_probe.is_file() or cdpath_probe.read_text(encoding="utf-8") != str(decoy_root):
            return "compile.sh changed the CDPATH that BUILD_SCRIPT sees"
        if not (ws / ".gomod").is_dir():
            return "compile.sh did not create .gomod inside the workspace it entered"
    return None


def check_build_recipe(doc: str) -> str | None:
    script = extract_named_shell_block(doc, "Embedded build.sh:")
    if not script:
        return "missing Embedded build.sh block"
    if "pipefail" not in script:
        return "build.sh lacks pipefail"
    with tempfile.TemporaryDirectory() as tmp:
        bin_dir = Path(tmp) / "bin"
        bin_dir.mkdir()
        captured = Path(tmp) / "stdin.bin"
        docker_stub = bin_dir / "docker"
        docker_stub.write_text(
            "#!/bin/bash\nif [ \"$1\" = \"login\" ]; then cat > "
            f"{str(captured)!r}\nfi\nexit 0\n",
            encoding="utf-8",
        )
        docker_stub.chmod(stat.S_IRWXU)
        build_sh = Path(tmp) / "build.sh"
        build_sh.write_text(script + "\n", encoding="utf-8")
        build_sh.chmod(stat.S_IRWXU)
        env = {
            **os.environ,
            "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
            "REGISTRY_USERNAME": "ci-bot",
            "REGISTRY_PASSWORD": "-e",
            "REGISTRY_HOST": "registry.example.invalid",
            "IMAGE": "registry.example.invalid/ns/svc:dev-1",
        }
        proc = subprocess.run(["/bin/bash", str(build_sh)], capture_output=True, text=True, cwd=tmp, env=env)
        if proc.returncode != 0:
            return f"build.sh exited {proc.returncode}: {proc.stderr.strip()}"
        raw = captured.read_bytes() if captured.is_file() else b""
        if raw != b"-e\n":
            return f"build.sh corrupted '-e' password on stdin: got {raw!r}, expected b'-e\\n'"
    return None


def evaluate(corpus: dict[str, str], external_exists: Callable[[str], bool]) -> list[str]:
    failures: list[str] = []

    missing: list[str] = []
    for rel_path, text in sorted(corpus.items()):
        base_dir = posixpath.dirname(rel_path)
        slug = rel_path.split("/")[1]
        own_ref_alias = f"references/{posixpath.basename(rel_path)}" if "/references/" in rel_path else None
        for target in sorted(set(md_targets(text))):
            if own_ref_alias and target == own_ref_alias:
                continue  # Owned exclusively by SELF_POINTER_CHECK
            norm = posixpath.normpath(posixpath.join(base_dir, target))
            in_package = norm.startswith(f"skills/{slug}/")
            if not (norm in corpus if in_package else external_exists(norm)):
                missing.append(f"{rel_path}->{norm}")
    if missing:
        failures.append(f"FAIL[{TARGETS_CHECK}]: missing {', '.join(missing)}")

    for check_id, (slug, start, end, groups) in TRIGGER_CHECKS.items():
        text = corpus[skill_md(slug)]
        span = slice_between(text, start, end)
        body = text[span[0] + len(start) : span[1]] if span else ""
        bullets = extract_bullets(body) if span else []
        unmet = [g for g in groups if not any(all(n in b for n in g) for b in bullets)]
        if unmet:
            failures.append(f"FAIL[{check_id}]: no single bullet between {start!r} and {end!r} carries {unmet[0]}")

    self_hits: list[str] = []
    for rel_path, text in sorted(corpus.items()):
        if "/references/" not in rel_path:
            continue
        un_fenced = strip_fenced_blocks(text)
        for line_no, line in enumerate(un_fenced.splitlines(), 1):
            resolved = {posixpath.normpath(posixpath.join(posixpath.dirname(rel_path), t)) for t in md_targets(line)}
            if rel_path in resolved or f"references/{posixpath.basename(rel_path)}" in md_targets(line):
                self_hits.append(f"{rel_path}:{line_no}")
        for m in _MD_REF_DEF.finditer(un_fenced):
            token = m.group(1).strip().split("#", 1)[0]
            if token.endswith(".md") and "://" not in token:
                norm = posixpath.normpath(posixpath.join(posixpath.dirname(rel_path), token))
                if norm == rel_path or token == f"references/{posixpath.basename(rel_path)}":
                    line_no = un_fenced[: m.start()].count("\n") + 1
                    self_hits.append(f"{rel_path}:{line_no}")
    if self_hits:
        failures.append(f"FAIL[{SELF_POINTER_CHECK}]: {', '.join(sorted(set(self_hits)))}")

    compile_err = check_compile_recipe(corpus[RECIPE_REL])
    if compile_err:
        failures.append(f"FAIL[{COMPILE_RECIPE_CHECK}]: {compile_err}")

    build_err = check_build_recipe(corpus[RECIPE_REL])
    if build_err:
        failures.append(f"FAIL[{BUILD_RECIPE_CHECK}]: {build_err}")

    return failures


def failing_ids(failures: list[str]) -> list[str]:
    return sorted(line[len("FAIL[") : line.index("]")] for line in failures)


def _scrub_needle_outside_paths(body: str, needle: str) -> str:
    protected: list[str] = []

    def _stash(m: re.Match[str]) -> str:
        protected.append(m.group(0))
        return f"\x00PATH{len(protected) - 1}\x00"

    masked = re.sub(r"references/[A-Za-z0-9_.-]+\.md", _stash, body)
    masked = masked.replace(needle, "")
    for idx, orig in enumerate(protected):
        masked = masked.replace(f"\x00PATH{idx}\x00", orig)
    return masked


def self_test(corpus: dict[str, str], external_exists: Callable[[str], bool]) -> list[str]:
    problems: list[str] = []
    mutants = 0

    def expect(label: str, mutated: dict[str, str], exists: Callable[[str], bool], owner: str) -> None:
        nonlocal mutants
        mutants += 1
        got = failing_ids(evaluate(mutated, exists))
        if got != [owner]:
            problems.append(f"mutant {label}: expected only {owner} to fail, got {got}")

    for check_id, (slug, start, end, groups) in TRIGGER_CHECKS.items():
        path = skill_md(slug)
        text = corpus[path]
        span = slice_between(text, start, end)
        if span is None:
            problems.append(f"{check_id}: slice markers not found, cannot build mutants")
            continue
        body_start = span[0] + len(start)
        body = text[body_start : span[1]]
        for needle in sorted({n for group in groups for n in group}):
            if needle.startswith("references/"):
                mutated_body = body.replace(needle, "references")
            else:
                mutated_body = _scrub_needle_outside_paths(body, needle)
            mutated = {**corpus, path: text[:body_start] + mutated_body + text[span[1] :]}
            expect(f"{check_id} without {needle!r}", mutated, external_exists, check_id)

    entry = skill_md(SKILLS[0])
    linked = sorted(
        posixpath.normpath(posixpath.join(posixpath.dirname(entry), t))
        for t in md_targets(corpus[entry])
        if t.startswith("references/")
    )
    if not linked:
        return [*problems, f"{entry}: links no in-package reference, cannot build reference mutants"]
    reference = linked[0]
    name = posixpath.basename(reference)
    for label, pointer in (
        ("backticked self pointer", f"\n- See `references/{name}`.\n"),
        ("bare self link", f"\n- See [this file]({name}#top).\n"),
        ("next-line self reference definition", f"\n```text\nignore\n```\n[self]:\n  {name}\n"),
    ):
        expect(label, {**corpus, reference: corpus[reference] + pointer}, external_exists, SELF_POINTER_CHECK)

    expect("missing in-package reference", {k: v for k, v in corpus.items() if k != reference}, external_exists, TARGETS_CHECK)
    dangling = "\n[gone]: references/no-such-file.md\n"
    expect("reference definition to a missing file", {**corpus, entry: corpus[entry] + dangling}, external_exists, TARGETS_CHECK)
    expect(
        "missing cross-skill target",
        {**corpus, entry: corpus[entry] + "\n- See [missing](../no-such-skill/SKILL.md).\n"},
        external_exists,
        TARGETS_CHECK,
    )

    recipe_doc = corpus[RECIPE_REL]
    expect(
        "compile.sh wildcard tar",
        {
            **corpus,
            RECIPE_REL: recipe_doc.replace(
                'COPYFILE_DISABLE=1 tar -czf .output.tar.gz.tmp -C output .',
                'cd output && shopt -s dotglob && tar cvzf ../.output.tar.gz.tmp * && cd ..',
            ),
        },
        external_exists,
        COMPILE_RECIPE_CHECK,
    )
    expect(
        "compile.sh accepts symlinked output",
        {**corpus, RECIPE_REL: recipe_doc.replace("if [ -L output ]; then", "if false; then")},
        external_exists,
        COMPILE_RECIPE_CHECK,
    )
    expect(
        "compile.sh cleanup follows a leftover output link",
        {
            **corpus,
            RECIPE_REL: recipe_doc.replace(
                "rm -rf output output.tar.gz .output.tar.gz.tmp",
                "rm -rf output/ output.tar.gz .output.tar.gz.tmp",
            ),
        },
        external_exists,
        COMPILE_RECIPE_CHECK,
    )
    expect(
        "compile.sh falls back to creating the workspace",
        {**corpus, RECIPE_REL: recipe_doc.replace('CDPATH= cd -- "$CP_WORKSPACE"    #', 'CDPATH= cd -- "$CP_WORKSPACE" 2>/dev/null || { mkdir -p -- "$CP_WORKSPACE" && CDPATH= cd -- "$CP_WORKSPACE"; }    #')},
        external_exists,
        COMPILE_RECIPE_CHECK,
    )
    expect(
        "compile.sh falls back to creating the workspace for .. paths",
        {**corpus, RECIPE_REL: recipe_doc.replace('CDPATH= cd -- "$CP_WORKSPACE"    #', 'case "$CP_WORKSPACE" in *..*) CDPATH= cd -- "$CP_WORKSPACE" 2>/dev/null || { mkdir -p -- "$CP_WORKSPACE"; CDPATH= cd -- "$CP_WORKSPACE"; } ;; esac; CDPATH= cd -- "$CP_WORKSPACE"    #')},
        external_exists,
        COMPILE_RECIPE_CHECK,
    )
    expect(
        "compile.sh keeps CDPATH",
        {**corpus, RECIPE_REL: recipe_doc.replace('CDPATH= cd -- "$CP_WORKSPACE"    #', 'cd -- "$CP_WORKSPACE"    #')},
        external_exists,
        COMPILE_RECIPE_CHECK,
    )
    expect(
        "build.sh echo password",
        {
            **corpus,
            RECIPE_REL: recipe_doc.replace(
                'printf \'%s\\n\' "$REGISTRY_PASSWORD"',
                'echo "$REGISTRY_PASSWORD"',
            ),
        },
        external_exists,
        BUILD_RECIPE_CHECK,
    )
    expect(
        "build.sh missing pipefail",
        {
            **corpus,
            RECIPE_REL: recipe_doc.replace(
                "Embedded build.sh:\n\n```sh\n#!/bin/bash\nset -euo pipefail",
                "Embedded build.sh:\n\n```sh\n#!/bin/bash\nset -eu",
            ),
        },
        external_exists,
        BUILD_RECIPE_CHECK,
    )

    if not problems:
        print(f"wp2b_firing_order_self_test_ok: {mutants}/{mutants} mutants failed only their owning check")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=".", help="repository root")
    parser.add_argument("--self-test", action="store_true", help="prove each check can fail before running them")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    try:
        corpus = load_corpus(repo)
    except OSError as exc:
        print(f"wp2b_firing_order_error: cannot read skill corpus: {exc}", file=sys.stderr)
        return 2

    def external_exists(norm: str) -> bool:
        return (repo / norm).is_file()

    failures = evaluate(corpus, external_exists)
    if args.self_test and not failures:
        failures = self_test(corpus, external_exists)
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print(f"wp2b_firing_order_ok: {CHECK_COUNT}/{CHECK_COUNT} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
