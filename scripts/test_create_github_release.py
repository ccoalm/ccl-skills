#!/usr/bin/env python3
"""Regression tests for scripts/create-github-release.sh and its workflow wiring.

The npm publish workflow once ended at `npm publish`: the GitHub Release was a
manual step and a release shipped without one. These tests pin the script that
now creates the release (notes lookup, tag/commit binding, idempotent skip, the
exact `gh` calls) and the job that runs it (scoped write permission, ordering
after the npm publish, the notes preflight before it).

`gh` is replaced by a fake on PATH that records its argv; nothing reaches GitHub.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "create-github-release.sh"
WORKFLOW = ROOT / ".github" / "workflows" / "npm-publish.yml"
TAG = "v1.2.3"
NOTES = "docs/release-notes/1.2.3.md"

# Routes: `api .../commits/refs/tags/<tag>` prints the tag's commit (HEAD
# unless FAKE_TAG_SHA is set); `api .../releases/tags/<tag>` succeeds when the
# release exists (FAKE_LOOKUP_RC=0, the default) or fails with
# FAKE_LOOKUP_STDERR; `api --paginate .../releases?per_page=100 --jq <expr>`
# applies the real expression with jq to each JSON page file in
# FAKE_RELEASE_PAGES (none by default); `api .../releases/latest` prints
# FAKE_LATEST or fails with HTTP 404 when it is unset; `release create` copies
# its --notes-file to FAKE_NOTES_COPY and exits FAKE_CREATE_RC. After a create
# call, the *_AFTER_CREATE variables, when set, replace the lookup code and the
# tag commit.
FAKE_GH = textwrap.dedent(
    """\
    #!/usr/bin/env bash
    printf '%s\\0' "$@" >> "$FAKE_GH_LOG"
    printf '\\n' >> "$FAKE_GH_LOG"
    if [[ -e $FAKE_GH_LOG.created ]]; then
      FAKE_LOOKUP_RC=${FAKE_LOOKUP_RC_AFTER_CREATE:-${FAKE_LOOKUP_RC:-0}}
      FAKE_TAG_SHA=${FAKE_TAG_SHA_AFTER_CREATE:-${FAKE_TAG_SHA:-}}
    fi
    if [[ $1 == api && $2 == */commits/refs/tags/* ]]; then
      [[ ${FAKE_COMMIT_RC:-0} == 0 ]] || { echo "gh: No commit found (HTTP 422)" >&2; exit 1; }
      printf '%s\\n' "${FAKE_TAG_SHA:-$(git rev-parse HEAD)}"
      exit 0
    fi
    if [[ $1 == api && $2 == --paginate && $3 == */releases\\?per_page=100 && $4 == --jq ]]; then
      for page in ${FAKE_RELEASE_PAGES:-}/*.json; do
        [[ -e $page ]] && jq -r "$5" "$page"
      done
      exit 0
    fi
    if [[ $1 == api && $2 == */releases/latest ]]; then
      [[ -n ${FAKE_LATEST:-} ]] || { echo "gh: Not Found (HTTP 404)" >&2; exit 1; }
      echo "$FAKE_LATEST"
      exit 0
    fi
    if [[ $1 == api && $2 == */releases/tags/* ]]; then
      if [[ ${FAKE_LOOKUP_RC:-0} == 0 ]]; then echo 12345; exit 0; fi
      echo '{"message":"Not Found"}'
      printf '%s\\n' "${FAKE_LOOKUP_STDERR:-gh: Not Found (HTTP 404)}" >&2
      exit "$FAKE_LOOKUP_RC"
    fi
    if [[ $1 == release && $2 == create ]]; then
      : > "$FAKE_GH_LOG.created"
      while (( $# )); do
        [[ $1 == --notes-file ]] && cp -- "$2" "$FAKE_NOTES_COPY"
        shift
      done
      exit "${FAKE_CREATE_RC:-0}"
    fi
    echo "fake gh: unexpected call: $*" >&2
    exit 99
    """
)

ABSENT = {"FAKE_LOOKUP_RC": "1"}


class ScriptCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="ghrel-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        bindir = self.tmp / "bin"
        bindir.mkdir()
        gh = bindir / "gh"
        gh.write_text(FAKE_GH, encoding="utf-8")
        gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
        self.log = self.tmp / "gh.log"
        self.env = {
            "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(self.tmp),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@example.invalid",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@example.invalid",
            "FAKE_GH_LOG": str(self.log),
            "FAKE_NOTES_COPY": str(self.tmp / "notes-copy.md"),
            "GH_REPO": "owner/repo",
        }
        self.git("init", "-q")
        (self.repo / "README").write_text("fixture\n", encoding="utf-8")
        self.commit()

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=self.repo, env=self.env,
            check=True, capture_output=True, text=True,
        ).stdout.strip()

    def commit(self) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "fixture")

    def notes(self, rel: str, body: str = "## notes\n", *, commit: bool = True) -> str:
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        if commit:
            self.commit()
        return rel

    def run_script(self, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(SCRIPT), *args],
            cwd=self.repo,
            env={**self.env, **env},
            capture_output=True,
            text=True,
            errors="surrogateescape",
            timeout=30,
        )

    def gh_calls(self) -> list[list[str]]:
        if not self.log.exists():
            return []
        return [
            line.rstrip("\0").split("\0")
            for line in self.log.read_text(encoding="utf-8").split("\n")
            if line
        ]

    def copied_notes(self) -> str:
        return (self.tmp / "notes-copy.md").read_text(encoding="utf-8")

    def call_kinds(self) -> list[str]:
        kinds = []
        for call in self.gh_calls():
            if call[0] == "api":
                path = call[2] if call[1] == "--paginate" else call[1]
                if "/commits/" in path:
                    kinds.append("commit")
                elif path.endswith("/releases/latest"):
                    kinds.append("latest")
                elif path.endswith("/releases?per_page=100"):
                    kinds.append("drafts")
                else:
                    kinds.append("lookup")
            else:
                kinds.append(" ".join(call[:2]))
        return kinds

    def assert_fails_before_gh(self, result: subprocess.CompletedProcess[str], needle: str) -> None:
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(needle, result.stderr)
        self.assertEqual(self.gh_calls(), [])

    # T1
    def test_absent_release_is_created_with_exact_arguments(self) -> None:
        self.notes(NOTES, body="## 1.2.3\n\n- café\n")
        self.notes("docs/release-notes/1.2.2.md")
        result = self.run_script("publish", TAG, **ABSENT)
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.gh_calls()
        commit_lookup = ["api", f"repos/owner/repo/commits/refs/tags/{TAG}", "--jq", ".sha"]
        self.assertEqual(
            calls[:2],
            [commit_lookup, ["api", f"repos/owner/repo/releases/tags/{TAG}", "--jq", ".id"]],
        )
        self.assertEqual(
            calls[2][0:3], ["api", "--paginate", "repos/owner/repo/releases?per_page=100"]
        )
        self.assertIn(f'.tag_name == "{TAG}"', calls[2][4])
        self.assertEqual(calls[3], ["api", "repos/owner/repo/releases/latest", "--jq", ".tag_name"])
        create = calls[4]
        self.assertEqual(
            create[:7],
            ["release", "create", TAG, "--verify-tag", "--latest",
             "--title", "@ccoalm/ccl-skills 1.2.3"],
        )
        self.assertEqual(create[7], "--notes-file")
        self.assertEqual(len(create), 9)
        self.assertEqual(self.copied_notes(), "## 1.2.3\n\n- café\n")
        # The tag is checked again after the create.
        self.assertEqual(calls[5:], [commit_lookup])

    # T2
    def test_existing_release_is_skipped_without_create(self) -> None:
        self.notes(NOTES)
        result = self.run_script("publish", TAG)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("already exists", result.stdout)
        self.assertEqual(self.call_kinds(), ["commit", "lookup"])

    # T3
    def test_missing_notes_fail_before_any_gh_call(self) -> None:
        self.assert_fails_before_gh(self.run_script("publish", TAG, **ABSENT), NOTES)

    # T5
    def test_failed_lookup_fails_without_create(self) -> None:
        self.notes(NOTES)
        result = self.run_script(
            "publish", TAG, FAKE_LOOKUP_RC="1",
            FAKE_LOOKUP_STDERR="gh: Bad credentials (HTTP 401)",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("HTTP 401", result.stderr)
        self.assertEqual(self.call_kinds(), ["commit", "lookup"])

    # T6
    def test_create_failure_propagates(self) -> None:
        self.notes(NOTES)
        result = self.run_script("publish", TAG, FAKE_CREATE_RC="1", **ABSENT)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("gh release create failed", result.stderr)
        self.assertEqual(self.call_kinds(), ["commit", "lookup", "drafts", "latest", "release create", "lookup"])

    # T17
    def test_release_created_concurrently_is_success(self) -> None:
        self.notes(NOTES)
        result = self.run_script(
            "publish", TAG, FAKE_CREATE_RC="1", FAKE_LOOKUP_RC_AFTER_CREATE="0", **ABSENT
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("created concurrently", result.stdout)
        self.assertEqual(
            self.call_kinds(),
            ["commit", "lookup", "drafts", "latest", "release create", "lookup", "commit"],
        )

    # T18
    def test_tag_moved_during_create_fails(self) -> None:
        self.notes(NOTES)
        result = self.run_script("publish", TAG, FAKE_TAG_SHA_AFTER_CREATE="0" * 40, **ABSENT)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must be checked by hand", result.stderr)
        self.assertEqual(
            self.call_kinds(), ["commit", "lookup", "drafts", "latest", "release create", "commit"]
        )

    def release_pages(self, *pages: list[dict[str, object]]) -> str:
        folder = self.tmp / "pages"
        folder.mkdir(exist_ok=True)
        for index, page in enumerate(pages):
            (folder / f"{index:02d}.json").write_text(json.dumps(page), encoding="utf-8")
        return str(folder)

    # T20: a draft on a later page, behind unrelated releases, still stops the job.
    def test_existing_draft_fails_without_create(self) -> None:
        self.notes(NOTES)
        pages = self.release_pages(
            [{"id": 1, "draft": False, "tag_name": TAG},
             {"id": 2, "draft": True, "tag_name": "v1.2.4"}],
            [{"id": 3, "draft": True, "tag_name": TAG}],
        )
        result = self.run_script("publish", TAG, FAKE_RELEASE_PAGES=pages, **ABSENT)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("draft release exists", result.stderr)
        self.assertEqual(self.call_kinds(), ["commit", "lookup", "drafts"])

    def test_only_a_draft_of_this_tag_stops_the_job(self) -> None:
        self.notes(NOTES)
        pages = self.release_pages(
            [{"id": 2, "draft": True, "tag_name": "v1.2.4"}],
            # A published release of the same tag is not a draft (the list can
            # lag the by-tag lookup).
            [{"id": 4, "draft": False, "tag_name": TAG}],
        )
        result = self.run_script("publish", TAG, FAKE_RELEASE_PAGES=pages, **ABSENT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("release create", self.call_kinds())

    # T21
    def test_latest_is_kept_by_a_newer_release(self) -> None:
        self.notes(NOTES)
        for latest, flag in (
            ("v1.10.0", "--latest=false"),
            ("ccl-skills-v1.10.0", "--latest=false"),
            ("v1.2.10", "--latest=false"),
            ("v1.2.2", "--latest"),
            ("ccl-skills-v0.99.99", "--latest"),
            ("something-else", "--latest"),
        ):
            with self.subTest(latest=latest):
                self.log.unlink(missing_ok=True)
                Path(f"{self.log}.created").unlink(missing_ok=True)
                result = self.run_script("publish", TAG, FAKE_LATEST=latest, **ABSENT)
                self.assertEqual(result.returncode, 0, result.stderr)
                create = [c for c in self.gh_calls() if c[:2] == ["release", "create"]]
                self.assertEqual(create[0][4], flag)

    def test_historical_backfill_attaches_assets_without_taking_latest(self) -> None:
        self.notes(NOTES)
        result = self.run_script("publish", TAG, RELEASE_HISTORICAL="1", RELEASE_ASSETS="1", **ABSENT)
        self.assertEqual(result.returncode, 0, result.stderr)
        create = self.gh_calls()[4]
        self.assertIn("--latest=false", create)
        self.assertEqual([Path(a).name for a in create[-4:]], [
            "antigravity.zip", "opencode.zip", "marketplace.json", "distribution.json",
        ])

    # T7
    def test_invalid_invocations_fail_before_any_gh_call(self) -> None:
        self.notes(NOTES)
        self.notes("docs/release-notes/1.2.3-rc.1.md")
        for args in (
            ("publish", "ccl-skills-v1.2.3"),
            ("publish", "v1.2"),
            ("publish", "v1.2.3-rc.1"),
            ("publish", "v01.2.3"),
            ("publish", TAG + "\n"),
            ("deploy", TAG),
            ("publish",),
            ("publish", TAG, "extra"),
        ):
            with self.subTest(args=args):
                self.assertNotEqual(self.run_script(*args, **ABSENT).returncode, 0)
        self.assertEqual(self.gh_calls(), [])

    # T8
    def test_notes_mode_prints_path_without_gh(self) -> None:
        self.notes(NOTES)
        result = self.run_script("notes", TAG, GH_REPO="")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, NOTES + "\n")
        self.assertEqual(self.gh_calls(), [])

    # T9
    def test_notes_of_other_versions_do_not_match(self) -> None:
        self.notes("docs/release-notes/1.2.30.md")
        self.notes("docs/release-notes/11.2.3.md")
        self.notes("docs/release-notes/1.2.3.md.bak")
        self.notes("docs/release-notes/nested/1.2.3.md")
        # The folder that held the notes until 0.28.0.
        self.notes("specs/round-e/release-notes-1.2.3.md")
        self.assert_fails_before_gh(self.run_script("notes", TAG), "no release notes")

    # T10
    def test_empty_notes_fail(self) -> None:
        self.notes(NOTES, body="")
        self.assert_fails_before_gh(self.run_script("notes", TAG), "is empty")

    # T11: GitHub counts characters, not bytes.
    def test_oversized_notes_fail(self) -> None:
        self.notes(NOTES, body="é" * 125_001)
        self.assert_fails_before_gh(self.run_script("notes", TAG), "at most 125000")

    def test_notes_at_the_character_limit_pass(self) -> None:
        self.notes(NOTES, body="€" * 125_000)
        self.assertEqual(self.run_script("notes", TAG).returncode, 0)

    # T12
    def test_committed_symlink_notes_fail(self) -> None:
        outside = self.tmp / "outside.md"
        outside.write_text("## not from the commit\n", encoding="utf-8")
        link = self.repo / NOTES
        link.parent.mkdir(parents=True)
        link.symlink_to(outside)
        self.commit()
        self.assert_fails_before_gh(self.run_script("notes", TAG), "not a regular file")

    # T13
    def test_uncommitted_notes_are_not_found(self) -> None:
        self.notes(NOTES, commit=False)
        self.assert_fails_before_gh(self.run_script("notes", TAG), "no release notes")

    # T14: the body is the committed bytes, whatever the working tree holds.
    def test_working_tree_edit_does_not_change_the_body(self) -> None:
        self.notes(NOTES, body="## committed\n")
        (self.repo / NOTES).write_text("## edited after the commit\n", encoding="utf-8")
        self.git("update-index", "--assume-unchanged", NOTES)
        result = self.run_script("publish", TAG, **ABSENT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.copied_notes(), "## committed\n")

    def test_notes_missing_from_a_sparse_checkout_are_still_found(self) -> None:
        self.notes(NOTES)
        (self.repo / NOTES).unlink()
        result = self.run_script("notes", TAG)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, NOTES + "\n")

    # T23
    def test_replacement_refs_do_not_change_the_notes(self) -> None:
        self.notes(NOTES, body="## committed\n")
        blob = self.git("rev-parse", f"HEAD:{NOTES}")
        other = self.repo / "other.txt"
        other.write_text("## replaced\n", encoding="utf-8")
        fake = self.git("hash-object", "-w", str(other))
        other.unlink()
        self.git("replace", blob, fake)
        result = self.run_script("publish", TAG, **ABSENT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.copied_notes(), "## committed\n")

    # T19
    def test_notes_that_are_not_utf8_fail(self) -> None:
        path = self.repo / NOTES
        path.parent.mkdir(parents=True)
        path.write_bytes("## caf\u00e9\n".encode("cp1252"))
        self.commit()
        self.assert_fails_before_gh(self.run_script("notes", TAG), "not valid UTF-8")

    # T15
    def test_tag_on_another_commit_fails_before_lookup(self) -> None:
        self.notes(NOTES)
        result = self.run_script("publish", TAG, FAKE_TAG_SHA="0" * 40, **ABSENT)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not the checked-out commit", result.stderr)
        self.assertEqual(self.call_kinds(), ["commit"])

    def test_unresolvable_tag_fails_before_lookup(self) -> None:
        self.notes(NOTES)
        result = self.run_script("publish", TAG, FAKE_COMMIT_RC="1", **ABSENT)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not resolve tag", result.stderr)
        self.assertEqual(self.call_kinds(), ["commit"])

    # T16
    def test_publish_requires_gh_repo(self) -> None:
        self.notes(NOTES)
        self.assert_fails_before_gh(self.run_script("publish", TAG, GH_REPO="", **ABSENT), "GH_REPO")


class WorkflowShape(unittest.TestCase):
    """W1: the release job runs after npm publish and holds only contents: write."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        cls.jobs = cls.doc["jobs"]

    def test_only_the_new_tag_name_starts_a_release(self) -> None:
        # A release is pushed with both names. YAML reads the key "on" as True.
        self.assertEqual(self.doc[True], {"push": {"tags": ["v*"]}})

    def test_tag_and_every_version_agree_before_anything_else_runs(self) -> None:
        step, = [s for s in self.jobs["publish"]["steps"] if s.get("name") == "Verify tag matches package version"]
        script = step["run"].splitlines()[0]
        with tempfile.TemporaryDirectory() as root:
            package = Path(root) / "packages/ccl-skills-npm"
            package.mkdir(parents=True)
            for tag, npm, orca, ok in (
                ("v1.2.3", "1.2.3", "1.2.3", True),
                ("ccl-skills-v1.2.3", "1.2.3", "1.2.3", False),
                ("v1.2.4", "1.2.3", "1.2.3", False),
                ("v1.2.3", "1.2.3", "1.2.2", False),
                ("v1.2.3-rc.1", "1.2.3-rc.1", "1.2.3-rc.1", False),
            ):
                with self.subTest(tag=tag, npm=npm, orca=orca):
                    (package / "package.json").write_text(json.dumps({"version": npm}))
                    (Path(root) / "orca-plugin.json").write_text(json.dumps({"version": orca}))
                    result = subprocess.run(["bash", "-c", script], cwd=package, capture_output=True, text=True,
                                            env={**os.environ, "RELEASE_TAG": tag})
                    self.assertEqual(result.returncode == 0, ok, result.stderr)

    def test_release_job_runs_only_after_a_successful_publish(self) -> None:
        job = self.jobs["github-release"]
        needs = job["needs"]
        self.assertEqual([needs] if isinstance(needs, str) else needs, ["publish"])
        # Without `if`, a job runs only when everything it needs succeeded.
        self.assertNotIn("if", job)
        self.assertNotIn("continue-on-error", job)

    def test_release_jobs_of_different_tags_do_not_overlap(self) -> None:
        concurrency = self.doc["concurrency"]
        for job in self.jobs.values():
            self.assertNotIn("concurrency", job)
        self.assertEqual(
            concurrency,
            {"group": "npm-publish", "cancel-in-progress": False, "queue": "max"},
        )

    def test_catalogue_travels_with_the_verified_archives(self) -> None:
        upload, = [s for s in self.jobs["publish"]["steps"] if s.get("id") == "assets"]
        self.assertIn("packages/ccl-skills-npm/artifacts/plugins/marketplace.json",
                      upload["with"]["path"].splitlines())

    def test_release_job_holds_only_contents_write(self) -> None:
        job = self.jobs["github-release"]
        self.assertEqual(job["permissions"], {"contents": "write"})
        self.assertNotIn("environment", job)

    def test_publish_job_permissions_are_unchanged(self) -> None:
        self.assertEqual(self.doc["permissions"], {"contents": "read", "id-token": "write"})
        self.assertNotIn("permissions", self.jobs["publish"])

    def test_release_checkout_does_not_persist_the_write_token(self) -> None:
        checkouts = [
            s for s in self.jobs["github-release"]["steps"]
            if str(s.get("uses", "")).startswith("actions/checkout@")
        ]
        self.assertEqual(len(checkouts), 1)
        self.assertIs(checkouts[0]["with"]["persist-credentials"], False)
        self.assertNotIn("ref", checkouts[0]["with"])

    def test_release_step_binds_token_repo_and_tag_through_env(self) -> None:
        runs = [s for s in self.jobs["github-release"]["steps"] if "run" in s]
        self.assertEqual(len(runs), 1)
        step = runs[0]
        self.assertEqual(step["run"].strip(), 'node scripts/finish-release.mjs')
        self.assertNotIn("if", step)
        self.assertNotIn("continue-on-error", step)
        self.assertNotIn("${{", step["run"])
        self.assertEqual(
            step["env"],
            {
                "GH_TOKEN": "${{ github.token }}",
                "GH_REPO": "${{ github.repository }}",
                "RELEASE_TAG": "${{ github.ref_name }}",
                "EXPECTED_MANIFEST": "${{ needs.publish.outputs.manifest }}",
            },
        )

    def test_notes_preflight_runs_from_the_root_before_npm_publish(self) -> None:
        steps = self.jobs["publish"]["steps"]
        runs = [str(s.get("run", "")) for s in steps]
        preflight = [i for i, r in enumerate(runs) if "create-github-release.sh notes" in r]
        publish = [i for i, r in enumerate(runs) if "publish-artifact.mjs" in r]
        self.assertEqual(len(preflight), 1)
        self.assertEqual(len(publish), 1)
        self.assertLess(preflight[0], publish[0])
        step = steps[preflight[0]]
        self.assertEqual(step["run"].strip(), 'bash scripts/create-github-release.sh notes "$RELEASE_TAG"')
        self.assertEqual(step.get("working-directory"), ".")
        self.assertNotIn("if", step)
        self.assertNotIn("continue-on-error", step)
        self.assertNotIn("continue-on-error", self.jobs["publish"])
        for later in steps[preflight[0]:]:
            self.assertNotIn("continue-on-error", later)
            self.assertNotIn("if", later)
        self.assertNotIn("${{", step["run"])
        self.assertEqual(step["env"]["RELEASE_TAG"], "${{ github.ref_name }}")


if __name__ == "__main__":
    unittest.main()
