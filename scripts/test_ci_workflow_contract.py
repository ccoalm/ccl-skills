#!/usr/bin/env python3
"""The CI workflow must run the repository gates on every change.

Trigger filters, disabled steps, an unpinned ripgrep or a missing test
dependency would let CI pass without running a gate.
"""

from __future__ import annotations

import unittest
from pathlib import Path

import yaml

REPOSITORY = Path(__file__).resolve().parent.parent


def workflow_entry_violation(workflow: str) -> str | None:
    """Return why CI entry can skip the mandatory gate, if it can."""
    try:
        document = yaml.load(workflow, Loader=yaml.BaseLoader)
    except yaml.YAMLError as exc:
        return f"CI workflow YAML is invalid: {exc}"
    if not isinstance(document, dict) or "on" not in document:
        return "CI workflow has no top-level on trigger"
    triggers = document["on"]
    if isinstance(triggers, list):
        trigger_map = {str(event): {} for event in triggers}
    elif isinstance(triggers, dict):
        trigger_map = triggers
    else:
        return "CI workflow on trigger must be a list or mapping"

    def values(raw) -> set[str]:
        if isinstance(raw, list):
            return {str(item) for item in raw}
        return {str(raw)}

    for event in ("pull_request", "push"):
        if event not in trigger_map:
            return f"CI workflow is missing the {event} trigger"
        raw_config = trigger_map[event]
        if raw_config in (None, "", "null", "Null", "NULL", "~"):
            config = {}
        elif isinstance(raw_config, dict):
            config = raw_config
        else:
            return f"CI workflow {event} trigger has unsupported configuration"
        for path_key in ("paths", "paths-ignore"):
            if path_key in config:
                return f"CI workflow {event} trigger may not use {path_key}"
        if "branches" in config and "main" not in values(config["branches"]):
            return f"CI workflow {event} branches must include main"
        if "branches-ignore" in config and "main" in values(
            config["branches-ignore"]
        ):
            return f"CI workflow {event} branches-ignore may not exclude main"
        if event == "pull_request" and "types" in config:
            required_types = {"opened", "synchronize"}
            if not required_types.issubset(values(config["types"])):
                return "CI workflow pull_request types must include opened and synchronize"
    return None


def step_runs_exact_command(step: dict, command: str) -> bool:
    """True only when the whole run step is the required command."""
    run = step.get("run")
    return isinstance(run, str) and run.strip() == command


def composite_action_install_violation(
    action_yaml: str, action_ref: str, command: str
) -> tuple[int, str | None]:
    """Return (matching_install_count, violation_or_none) for a local composite action."""
    try:
        doc = yaml.load(action_yaml, Loader=yaml.BaseLoader)
    except yaml.YAMLError as exc:
        return 0, f"{action_ref} YAML is invalid: {exc}"
    if not isinstance(doc, dict):
        return 0, f"{action_ref} must be a mapping"
    runs = doc.get("runs")
    if not isinstance(runs, dict) or runs.get("using") != "composite":
        return 0, f"{action_ref} must declare runs.using: composite"
    steps = runs.get("steps")
    if not isinstance(steps, list):
        return 0, f"{action_ref} has no runs.steps list"
    matches = [
        step
        for step in steps
        if isinstance(step, dict) and step_runs_exact_command(step, command)
    ]
    for step in matches:
        for key in ("working-directory", "if", "continue-on-error"):
            if key in step:
                return len(matches), f"{action_ref} dependency install may not set {key}"
    return len(matches), None


def dependency_wiring_violation(
    workflow: str,
    command: str,
    job_names: tuple[str, ...] = ("repository-gates", "regression-heavy"),
    composite_actions: dict[str, str] | None = None,
) -> str | None:
    """Return why a required CI job may not execute the dependency command."""
    try:
        document = yaml.load(workflow, Loader=yaml.BaseLoader)
    except yaml.YAMLError as exc:
        return f"CI workflow YAML is invalid: {exc}"
    if not isinstance(document, dict):
        return "CI workflow must be a mapping"

    root_defaults = document.get("defaults") or {}
    if not isinstance(root_defaults, dict):
        return "CI workflow defaults must be a mapping"
    root_run_defaults = root_defaults.get("run") or {}
    if not isinstance(root_run_defaults, dict):
        return "CI workflow run defaults must be a mapping"
    if "working-directory" in root_run_defaults:
        return "CI workflow defaults may not set a run working-directory"

    jobs = document.get("jobs")
    if not isinstance(jobs, dict):
        return "CI workflow has no jobs mapping"
    actions_map = composite_actions or {}
    for job_name in job_names:
        job = jobs.get(job_name)
        if not isinstance(job, dict):
            return f"CI workflow has no {job_name} job"
        for key in ("if", "continue-on-error", "needs"):
            if key in job:
                return f"{job_name} may not set job-level {key}"
        job_defaults = job.get("defaults") or {}
        if not isinstance(job_defaults, dict):
            return f"{job_name} defaults must be a mapping"
        job_run_defaults = job_defaults.get("run") or {}
        if not isinstance(job_run_defaults, dict):
            return f"{job_name} run defaults must be a mapping"
        if "working-directory" in job_run_defaults:
            return f"{job_name} defaults may not set a run working-directory"

        steps = job.get("steps")
        if not isinstance(steps, list):
            return f"{job_name} has no steps list"
        checkout_matches = [
            (index, step)
            for index, step in enumerate(steps)
            if isinstance(step, dict)
            and str(step.get("uses", "")).startswith("actions/checkout@")
        ]
        if len(checkout_matches) != 1:
            return f"{job_name} must have exactly one actions/checkout step"
        checkout_index, checkout_step = checkout_matches[0]
        for key in ("if", "continue-on-error"):
            if key in checkout_step:
                return f"{job_name} checkout may not set {key}"
        checkout_options = checkout_step.get("with") or {}
        if not isinstance(checkout_options, dict):
            return f"{job_name} checkout options must be a mapping"
        for key in ("path", "sparse-checkout"):
            if key in checkout_options:
                return f"{job_name} checkout may not set {key}"

        install_entries: list[tuple[int, dict]] = []
        for index, step in enumerate(steps):
            if not isinstance(step, dict):
                continue
            if step_runs_exact_command(step, command):
                install_entries.append((index, step))
                continue
            action_path = str(step.get("uses", ""))
            if action_path.startswith("./"):
                if action_path not in actions_map:
                    return f"{job_name} uses unverified local action {action_path}"
                count, action_err = composite_action_install_violation(
                    actions_map[action_path], action_path, command
                )
                if action_err:
                    return f"{job_name}: {action_err}"
                for _ in range(count):
                    install_entries.append((index, step))

        if len(install_entries) != 1:
            return f"{job_name} must execute exactly one {command} step"
        install_index, install_step = install_entries[0]
        if checkout_index >= install_index:
            return f"{job_name} must checkout before installing test dependencies"
        for key in ("working-directory", "if", "continue-on-error"):
            if key in install_step:
                return f"{job_name} dependency install may not set {key}"
    return None


class CiWorkflowContractTest(unittest.TestCase):
    def test_repository_gates_run_on_every_change(self) -> None:
        command = "python3 scripts/check-plugin-limits.py ."
        repository = REPOSITORY
        makefile = (repository / "Makefile").read_text()
        make_lines = makefile.splitlines()
        # `test:` may be a pure-prerequisite aggregate: the gate
        # invocation then lives in a prerequisite target's recipe. The invariant
        # is reachability from `make test`, so collect the recipe of `test`
        # plus the recipes of every prerequisite target it names.
        def make_recipe(target: str) -> list[str]:
            target_index = next(
                index
                for index, line in enumerate(make_lines)
                if line.startswith(target + ":")
            )
            recipe: list[str] = []
            for line in make_lines[target_index + 1 :]:
                if not line.startswith("\t"):
                    break
                recipe.append(line)
            return recipe

        test_line = next(
            line for line in make_lines if line.startswith("test:")
        )
        prerequisites = test_line.split(":", 1)[1].split("##", 1)[0].split()
        test_recipe = make_recipe("test")
        for prerequisite in prerequisites:
            test_recipe.extend(make_recipe(prerequisite))
        self.assertIn("\t" + command, make_recipe("test-repo-gates"))
        self.assertIn("\t" + command, test_recipe)
        workflow = (repository / ".github/workflows/ci.yml").read_text()
        workflow_lines = workflow.splitlines()
        trigger_violation = workflow_entry_violation(workflow)
        self.assertIsNone(trigger_violation, trigger_violation)
        parsed_workflow = yaml.load(workflow, Loader=yaml.BaseLoader)
        self.assertIsInstance(parsed_workflow, dict)
        repo_job = parsed_workflow["jobs"]["repository-gates"]
        for forbidden_job_key in ("needs", "if", "continue-on-error", "defaults"):
            self.assertNotIn(forbidden_job_key, repo_job)
        gate_suite_steps = [
            step
            for step in repo_job["steps"]
            if isinstance(step, dict) and step.get("name") == "Repository gate suite"
        ]
        self.assertEqual(len(gate_suite_steps), 1)
        gate_suite_step = gate_suite_steps[0]
        for forbidden_step_key in ("if", "continue-on-error", "working-directory"):
            self.assertNotIn(forbidden_step_key, gate_suite_step)
        self.assertIn(
            "make test-repo-gates",
            [line.strip() for line in str(gate_suite_step.get("run", "")).splitlines()],
        )
        for defaults_index, line in enumerate(workflow_lines):
            if not line.startswith("defaults:"):
                continue
            defaults_block = [line]
            for nested in workflow_lines[defaults_index + 1 :]:
                if nested and not nested.startswith(" "):
                    break
                defaults_block.append(nested)
            self.assertNotIn("working-directory:", "\n".join(defaults_block))
        for step in repo_job["steps"]:
            if isinstance(step, dict):
                self.assertNotIn("working-directory", step)

    def test_required_jobs_share_pinned_ripgrep_install(self) -> None:
        repository = REPOSITORY
        workflow = yaml.load(
            (repository / ".github/workflows/ci.yml").read_text(),
            Loader=yaml.BaseLoader,
        )
        self.assertIsInstance(workflow, dict)
        self.assertEqual(workflow["env"]["RIPGREP_VERSION"], "15.2.0")
        self.assertEqual(
            workflow["env"]["RIPGREP_SHA256"],
            "33e15bcf1624b25cdd2a55813a47a2f95dbe126268203e76aa6a585d1e7b149c",
        )

        action_ref = "./.github/actions/setup-validation-tools"
        gate_jobs = (
            "repository-gates",
            "code-review-regressions-1",
            "code-review-regressions-2",
            "regression-fast",
            "regression-heavy",
        )
        for job_name in gate_jobs:
            steps = workflow["jobs"][job_name]["steps"]
            matches = [
                step
                for step in steps
                if isinstance(step, dict) and step.get("uses") == action_ref
            ]
            self.assertEqual(len(matches), 1, job_name)
            setup_step = matches[0]
            for forbidden in ("if", "continue-on-error"):
                self.assertNotIn(forbidden, setup_step, job_name)
            with_cfg = setup_step.get("with") or {}
            self.assertEqual(
                with_cfg.get("ripgrep-version"),
                "${{ env.RIPGREP_VERSION }}",
                job_name,
            )
            self.assertEqual(
                with_cfg.get("ripgrep-sha256"),
                "${{ env.RIPGREP_SHA256 }}",
                job_name,
            )

        action_doc = yaml.load(
            (repository / ".github/actions/setup-validation-tools/action.yml").read_text(),
            Loader=yaml.BaseLoader,
        )
        self.assertIsInstance(action_doc, dict)
        action_steps = action_doc["runs"]["steps"]
        py_steps = [
            step
            for step in action_steps
            if isinstance(step, dict)
            and str(step.get("uses", "")).startswith("actions/setup-python@")
        ]
        self.assertEqual(len(py_steps), 0)
        cache_steps = [
            step
            for step in action_steps
            if isinstance(step, dict)
            and str(step.get("uses", "")).startswith("actions/cache@")
        ]
        self.assertEqual(len(cache_steps), 2)
        cache_paths = {
            (step.get("with") or {}).get("path"): (step.get("with") or {}).get("key", "")
            for step in cache_steps
        }
        self.assertIn("~/.cache/pip", cache_paths)
        self.assertIn("hashFiles('requirements-test.txt')", cache_paths["~/.cache/pip"])
        self.assertIn("~/.cache/ccl-ci-ripgrep", cache_paths)
        install_matches = [
            step.get("run")
            for step in action_steps
            if isinstance(step, dict)
            and step.get("name") == "Install validation tools"
        ]
        self.assertEqual(len(install_matches), 1)
        install_run = install_matches[0]
        self.assertIsInstance(install_run, str)
        for required in (
            "--retry-max-time 900",
            "--max-time 300",
            "sha256sum --check -",
            "sudo install --mode 0755",
            " /usr/local/bin/rg",
            'resolved_rg="$(command -v rg)"',
            'installed_version="$(rg --version | head -n 1)"',
            "failed to download pinned ripgrep",
            "S_IWGRP",
            "S_IWOTH",
        ):
            self.assertIn(required, install_run)
        self.assertNotIn("apt-get", install_run)

    def test_declared_test_dependencies_are_wired_after_checkout(self) -> None:
        repository = REPOSITORY
        requirements = {
            line.strip()
            for line in (repository / "requirements-test.txt").read_text().splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }
        self.assertEqual(requirements, {"pytest", "pyyaml", "openpyxl"})

        workflow = (repository / ".github/workflows/ci.yml").read_text()
        action_yaml = (
            repository / ".github/actions/setup-validation-tools/action.yml"
        ).read_text()
        dependency_command = "python3 -m pip install -r requirements-test.txt"
        wiring_violation = dependency_wiring_violation(
            workflow,
            dependency_command,
            job_names=(
                "repository-gates",
                "code-review-regressions-1",
                "code-review-regressions-2",
                "regression-fast",
                "regression-heavy",
            ),
            composite_actions={
                "./.github/actions/setup-validation-tools": action_yaml
            },
        )
        self.assertIsNone(wiring_violation, wiring_violation)

        contributing = (repository / "docs" / "CONTRIBUTING.md").read_text()
        self.assertIn(dependency_command, contributing)

    def test_dependency_command_recognizer_rejects_decoys(self) -> None:
        command = "python3 -m pip install -r requirements-test.txt"
        self.assertTrue(
            step_runs_exact_command({"run": "  " + command + "\n"}, command)
        )
        decoys = (
            {"run": "sudo apt-get update\n" + command},
            {"run": 'echo "' + command + '"'},
            {"run": "# " + command},
            {"run": None},
            {"run": [command]},
        )
        for step in decoys:
            with self.subTest(step=step):
                self.assertFalse(step_runs_exact_command(step, command))

    def test_dependency_wiring_rejects_disabled_or_relocated_execution(self) -> None:
        command = "python3 -m pip install -r requirements-test.txt"
        job_block = (
            "  repository-gates:\n"
            "    steps:\n"
            "      - uses: actions/checkout@v5\n"
            "      - name: Arbitrary label\n"
            "        run: " + command + "\n"
        )
        valid = "jobs:\n" + job_block
        self.assertIsNone(
            dependency_wiring_violation(valid, command, ("repository-gates",))
        )
        rejected = {
            "defaults:\n  run:\n    working-directory: subdir\n" + valid:
                "workflow defaults",
            valid.replace("    steps:\n", "    if: false\n    steps:\n"):
                "job-level if",
            valid.replace("    steps:\n", "    continue-on-error: true\n    steps:\n"):
                "job-level continue-on-error",
            valid.replace("    steps:\n", "    needs: never-runs\n    steps:\n"):
                "job-level needs",
            valid.replace(
                "    steps:\n",
                "    defaults:\n      run:\n        working-directory: subdir\n    steps:\n",
            ): "defaults may not set a run working-directory",
            valid.replace(
                "      - uses: actions/checkout@v5\n",
                "      - uses: actions/checkout@v5\n        if: false\n",
            ): "checkout may not set if",
            valid.replace(
                "      - uses: actions/checkout@v5\n",
                "      - uses: actions/checkout@v5\n        continue-on-error: true\n",
            ): "checkout may not set continue-on-error",
            valid.replace(
                "      - uses: actions/checkout@v5\n",
                "      - uses: actions/checkout@v5\n        with:\n          path: subdir\n",
            ): "checkout may not set path",
            valid.replace(
                "      - uses: actions/checkout@v5\n",
                "      - uses: actions/checkout@v5\n        with:\n          sparse-checkout: scripts\n",
            ): "checkout may not set sparse-checkout",
            valid.replace(
                "      - name: Arbitrary label\n",
                "      - name: Arbitrary label\n        if: false\n",
            ): "install may not set if",
            valid.replace(
                "      - name: Arbitrary label\n",
                "      - name: Arbitrary label\n        working-directory: subdir\n",
            ): "install may not set working-directory",
            valid.replace(
                "      - name: Arbitrary label\n",
                "      - name: Arbitrary label\n        continue-on-error: true\n",
            ): "install may not set continue-on-error",
            valid.replace(
                "      - uses: actions/checkout@v5\n"
                "      - name: Arbitrary label\n"
                "        run: " + command + "\n",
                "      - name: Arbitrary label\n"
                "        run: " + command + "\n"
                "      - uses: actions/checkout@v5\n",
            ): "must checkout before installing test dependencies",
            valid.replace("        run: " + command, "        run: echo " + command):
                "must execute exactly one",
        }
        for workflow, expected in rejected.items():
            with self.subTest(expected=expected):
                violation = dependency_wiring_violation(
                    workflow, command, ("repository-gates",)
                )
                self.assertIsNotNone(violation)
                self.assertIn(expected, violation or "")

        structural_rejected = {
            "jobs: [": "workflow YAML is invalid",
            "- jobs": "workflow must be a mapping",
            "defaults: [invalid]\n" + valid: "workflow defaults must be a mapping",
            "defaults:\n  run: [invalid]\n" + valid:
                "workflow run defaults must be a mapping",
            "jobs: []\n": "workflow has no jobs mapping",
            "jobs: {}\n": "workflow has no repository-gates job",
            "jobs:\n  repository-gates: []\n":
                "workflow has no repository-gates job",
            valid.replace("    steps:\n", "    defaults: [invalid]\n    steps:\n"):
                "defaults must be a mapping",
            valid.replace(
                "    steps:\n",
                "    defaults:\n      run: [invalid]\n    steps:\n",
            ): "run defaults must be a mapping",
            valid.replace("    steps:\n", "    steps: {}\n    ignored:\n"):
                "has no steps list",
            valid.replace("      - uses: actions/checkout@v5\n", ""):
                "exactly one actions/checkout step",
            valid.replace(
                "      - uses: actions/checkout@v5\n",
                "      - uses: actions/checkout@v5\n"
                "      - uses: actions/checkout@v6\n",
            ): "exactly one actions/checkout step",
            valid.replace(
                "      - uses: actions/checkout@v5\n",
                "      - uses: actions/checkout@v5\n        with: invalid\n",
            ): "checkout options must be a mapping",
            valid.replace(
                "      - name: Arbitrary label\n        run: " + command + "\n",
                "",
            ): "must execute exactly one",
            valid.replace(
                "      - name: Arbitrary label\n        run: " + command + "\n",
                "      - name: Arbitrary label\n        run: " + command + "\n"
                "      - name: Duplicate install\n        run: " + command + "\n",
            ): "must execute exactly one",
        }
        for workflow, expected in structural_rejected.items():
            with self.subTest(structural=expected):
                violation = dependency_wiring_violation(
                    workflow, command, ("repository-gates",)
                )
                self.assertIsNotNone(violation)
                self.assertIn(expected, violation or "")

        second_job_disabled = (
            "jobs:\n"
            + job_block
            + job_block.replace("repository-gates", "regression-heavy").replace(
                "    steps:\n", "    if: false\n    steps:\n"
            )
        )
        second_job_violation = dependency_wiring_violation(
            second_job_disabled, command
        )
        self.assertIsNotNone(second_job_violation)
        self.assertIn("regression-heavy may not set job-level if", second_job_violation or "")

        composite_valid = (
            "jobs:\n"
            "  repository-gates:\n"
            "    steps:\n"
            "      - uses: actions/checkout@v4\n"
            "      - uses: ./.github/actions/setup-validation-tools\n"
        )
        composite_action = (
            "runs:\n"
            "  using: composite\n"
            "  steps:\n"
            "    - shell: bash\n"
            "      run: " + command + "\n"
        )
        self.assertIsNone(
            dependency_wiring_violation(
                composite_valid,
                command,
                ("repository-gates",),
                {"./.github/actions/setup-validation-tools": composite_action},
            )
        )
        self.assertIn(
            "unverified local action",
            dependency_wiring_violation(
                composite_valid, command, ("repository-gates",), {}
            )
            or "",
        )
        self.assertIn(
            "dependency install may not set if",
            dependency_wiring_violation(
                composite_valid,
                command,
                ("repository-gates",),
                {
                    "./.github/actions/setup-validation-tools": composite_action.replace(
                        "    - shell: bash\n", "    - shell: bash\n      if: false\n"
                    )
                },
            )
            or "",
        )

    def test_workflow_entry_accepts_equivalent_nonweakening_yaml(self) -> None:
        accepted = (
            "on: [push, pull_request]\n",
            '"on": # workflow entry\n'
            "  pull_request:\n"
            "    branches: [main]\n"
            "    types: [opened, synchronize]\n"
            "  push:\n"
            "    branches:\n"
            "      - main\n",
            "'on':\n  pull_request: {}\n  push: {}\n",
            "on: {pull_request: null, push: null}\n",
        )
        for workflow in accepted:
            with self.subTest(workflow=workflow):
                self.assertIsNone(workflow_entry_violation(workflow))

    def test_workflow_entry_rejects_execution_narrowing(self) -> None:
        rejected = {
            "on:\n  pull_request:\n    paths: [docs/**]\n  push:\n": "paths",
            "on:\n  pull_request:\n  push:\n    paths-ignore: [scripts/**]\n": "paths-ignore",
            "on:\n  pull_request:\n    branches: [dev]\n  push:\n": "include main",
            "on:\n  pull_request:\n    branches-ignore: [main]\n  push:\n": "exclude main",
            "on:\n  pull_request:\n    types: [closed]\n  push:\n": "opened and synchronize",
            "on:\n  workflow_dispatch:\n": "missing the pull_request trigger",
        }
        for workflow, expected in rejected.items():
            with self.subTest(workflow=workflow):
                violation = workflow_entry_violation(workflow)
                self.assertIsNotNone(violation)
                self.assertIn(expected, violation or "")


if __name__ == "__main__":
    unittest.main()
