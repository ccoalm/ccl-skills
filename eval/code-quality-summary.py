#!/usr/bin/env python3
"""code-quality-summary.py — read finished batches of eval/code-quality-tasks, from skill-paired-eval.py
(Claude Code) or code-quality-agents.py (Codex, OpenCode), and say how many runs per arm got everything
right, how long they took and what they cost. Several batches are read as several agents: each gets its
own row, and arms are only ever compared within one agent and task.

A run is right when every check of its task passed. A run stopped by its time or spend limit counts as
not right, because leaving it out would flatter an arm that often cannot finish. A run that is invalid
for any other reason says nothing about the arm; it is left out and counted as unusable, and should be
run again.

WHAT THE NUMBER IS NOT:
- Not a gate. It describes the given agents on a handful of small synthetic tasks.
- Not a ranking of agents. Hosts differ in effort levels, tools and how they load a plugin.
- Not a cause. The arms differ in many skills, hooks and rules at once; a difference does not say which
  of them made it.
- Not proof of no difference. The p-value is exact and stratified by task, and with a few runs per cell
  it only sees large differences.
- Cost is what the agent's CLI reports, and is missing for subscriptions that report none. Reviewers
  from other vendors that a plugin starts are not in it.
- Skill counts are Skill tool calls. A skill file read with another tool is not counted.

Usage: python3 eval/code-quality-summary.py OUT [OUT ...]     (the --out directories of the batches)
Exit: 0 printed, whatever the results say; 2 an input cannot be read or the batches do not match.
"""
import argparse
import json
import math
import statistics
import sys
from collections import Counter
from pathlib import Path

ARMS = {"off": "no plugin", "base": "base", "candidate": "candidate"}
PAIRS = (("candidate", "off"), ("base", "off"), ("candidate", "base"))
EXHAUSTED = {"timeout", "error_result:error_max_budget_usd"}
WITH_EXHAUSTED = EXHAUSTED | {"malformed_stream"}  # killing a run can cut its last line


def outcome(record):
    """right, wrong, exhausted or unusable."""
    if any(str(c.get("detail")).startswith("grader error") for c in record["checks"].values()):
        return "unusable"  # this machine failed, not the agent
    reasons = set(record["invalid_reasons"])
    if reasons:
        return "exhausted" if reasons & EXHAUSTED and reasons <= WITH_EXHAUSTED else "unusable"
    return "right" if all(c["result"] == "pass" for c in record["checks"].values()) else "wrong"


def summarize(records):
    cells = {}
    for record in records:
        cells.setdefault(record["task"], {}).setdefault(record["arm"], []).append(record)
    for arms in cells.values():
        for arm, rows in arms.items():
            kinds = Counter(outcome(r) for r in rows)
            used = [r for r in rows if outcome(r) != "unusable"]
            costs = [r["cost_usd"] for r in used if r.get("cost_usd") is not None]
            checks = Counter(c for r in used for c, v in r["checks"].items() if v["result"] == "pass")
            arms[arm] = {"right": kinds["right"], "runs": len(used), "exhausted": kinds["exhausted"],
                         "unusable": kinds["unusable"], "cost_usd": sum(costs), "costs": costs,
                         "seconds": [r["seconds"] for r in used], "checks": checks,
                         "median_cost": statistics.median(costs) if costs else None,
                         "median_seconds": statistics.median(r["seconds"] for r in used) if used else None}
    return {"cells": cells}


def stratified_p(strata):
    """Two-sided exact p over tasks. Each stratum is (right, runs, right, runs) for two arms. Within a
    task every assignment of the right runs to the arms is equally likely; the statistic is the first
    arm's total, so an easy or hard task shifts nothing."""
    total = {0: 1.0}
    for a, n1, b, n2 in strata:
        k, denominator = a + b, math.comb(n1 + n2, a + b)
        step = {x: math.comb(n1, x) * math.comb(n2, k - x) / denominator
                for x in range(max(0, k - n2), min(k, n1) + 1)}
        merged = Counter()
        for x, p in total.items():
            for y, q in step.items():
                merged[x + y] += p * q
        total = merged
    observed = total[sum(s[0] for s in strata)]
    return min(1.0, sum(p for p in total.values() if p <= observed * (1 + 1e-9)))


def skill_calls(stream):
    """(skill name, worked) for every Skill call in one run's stream."""
    names, failed = {}, set()
    for line in stream.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            content = json.loads(line)["message"]["content"]
        except (ValueError, KeyError, TypeError):
            continue
        for item in content if isinstance(content, list) else []:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "tool_use" and item.get("name") == "Skill":
                names[item.get("id")] = str((item.get("input") or {}).get("skill"))
            elif item.get("type") == "tool_result" and item.get("is_error"):
                failed.add(item.get("tool_use_id"))
    return [(name, use not in failed) for use, name in names.items()]


def load(out):
    plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
    rows = []
    samples = {t["id"]: t["samples"] for t in plan["tasks"]}
    checks = {t["id"]: sorted(c["id"] for c in t["checks"]) for t in plan["tasks"]}
    for path in sorted((out / "runs").glob("*/*/*/record.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        if row.get("plan_hash") != plan["plan_hash"]:
            raise ValueError(f"{path}: record belongs to another plan")
        task, arm, sample = path.parts[-4:-1]
        if (row["task"], row["arm"], str(row["sample"])) != (task, arm, sample) or arm not in plan["arms"] \
                or not 1 <= row["sample"] <= samples.get(task, 0) or sorted(row["checks"]) != checks[task]:
            raise ValueError(f"{path}: record does not match the plan at this path")
        stream = path.with_name("stream.jsonl")
        if "host" in plan:  # code-quality-agents.py already read its host's own events
            calls = row["skills_invoked"]
        else:
            calls = [name if worked else f"{name} (failed)" for name, worked in skill_calls(stream)] if stream.is_file() else []
        rows.append(dict(row, _skills=calls))
    return plan, rows


def table(title, arms, rows):
    return [f"| {title} | " + " | ".join(ARMS[a] for a in arms) + " |", "| --- |" + " --- |" * len(arms),
            *(f"| {name} | " + " | ".join(cells) + " |" for name, cells in rows), ""]


def right_cell(cells):
    runs, notes = sum(c["runs"] for c in cells), []
    for key, words in (("exhausted", "out of time or budget"), ("unusable", "unusable")):
        if sum(c[key] for c in cells):
            notes.append(f"{sum(c[key] for c in cells)} {words}")
    return f"{sum(c['right'] for c in cells)}/{runs}" + (f" ({', '.join(notes)})" if notes else "") if cells else "—"


def effort_cell(cells):
    seconds, costs = [s for c in cells for s in c["seconds"]], [x for c in cells for x in c["costs"]]
    if not seconds:
        return "—"
    money = f"${statistics.median(costs):.2f}, ${sum(costs):.2f} in total" if costs else "no cost reported"
    if costs and len(costs) < len(seconds):
        money += f" ({len(seconds) - len(costs)} without a cost)"
    return f"{statistics.median(seconds) / 60:.1f} min, {money}"


def report(batches):
    """batches: (agent name, plan, records) in the order given."""
    arms = [a for a in ARMS if any(a in plan["arms"] for _, plan, _ in batches)]
    cells = {(agent, task): by_arm for agent, plan, records in batches
             for task, by_arm in summarize(records)["cells"].items()}
    tasks = sorted({task for _, task in cells})
    pick = lambda arm, agent=None, task=None: [by_arm[arm] for (a, t), by_arm in cells.items()
                                               if arm in by_arm and agent in (None, a) and task in (None, t)]
    planned = sum(t["samples"] for _, plan, _ in batches for t in plan["tasks"] for _ in plan["arms"])
    recorded = sum(len(records) for _, _, records in batches)
    lines = [f"{recorded} of {planned} planned runs are recorded."
             + ("" if recorded == planned else " THE BATCHES ARE NOT COMPLETE; do not compare the arms yet."), "",
             "Runs with every check passed", ""]
    lines += table("agent", arms, [(agent, [right_cell(pick(a, agent)) for a in arms]) for agent, _, _ in batches]
                   + [("**all**", [right_cell(pick(a)) for a in arms])])
    lines += table("task", arms, [(task, [right_cell(pick(a, task=task)) for a in arms]) for task in tasks])
    lines += ["Median time and cost per run", ""]
    lines += table("agent", arms, [(agent, [effort_cell(pick(a, agent)) for a in arms]) for agent, _, _ in batches])
    lines += ["Runs that failed a check", ""]
    names = {task: list(records_of["checks"]) for _, _, records in batches for records_of in records
             for task in [records_of["task"]]}
    missed = lambda arm, task, check: sum(c["runs"] - c["checks"][check] for c in pick(arm, task=task))
    lines += table("check", arms, [(f"{task}: {check}", [str(missed(a, task, check)) for a in arms])
                                   for task in tasks for check in names[task]])
    lines += ["Differences, exact test stratified by agent and task", ""]
    for a, b in PAIRS:
        strata = [(x[a]["right"], x[a]["runs"], x[b]["right"], x[b]["runs"]) for x in cells.values() if a in x and b in x]
        if strata:
            lines.append(f"- {ARMS[a]} against {ARMS[b]}: {sum(s[0] for s in strata)}/{sum(s[1] for s in strata)} "
                         f"against {sum(s[2] for s in strata)}/{sum(s[3] for s in strata)}, p = {stratified_p(strata):.3f}")
    lines += ["", "Runs per skill called", ""]
    for agent, _, records in batches:
        for a in arms:
            rows = [r for r in records if r["arm"] == a and outcome(r) != "unusable"]
            calls = Counter(name for r in rows for name in set(r["_skills"]))
            lines.append(f"- {agent}, {ARMS[a]}, {len(rows)} runs: "
                         + (", ".join(f"{name} {n}" for name, n in sorted(calls.items(), key=lambda c: (-c[1], c[0]))) or "none"))
    looked = [f"{agent} {r['task']} {r['arm']} #{r['sample']}: {', '.join(r['suspect_paths'])}"
              for agent, _, records in batches for r in records if r["suspect_paths"]]
    lines += ["", "Runs that named paths outside their world (check each by hand)", ""] + [f"- {x}" for x in looked or ["none"]]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Summarize code quality batches.")
    parser.add_argument("out", nargs="+", type=Path)
    args = parser.parse_args(argv)
    try:
        batches, versions = [], {}
        for out in args.out:
            plan, rows = load(out)
            batches.append((f"{plan.get('host', 'claude')} {plan['model']}", plan, rows))
            if [(t["id"], t["sha256"]) for t in plan["tasks"]] != [(t["id"], t["sha256"]) for t in batches[0][1]["tasks"]]:
                raise ValueError(f"{out}: the batches ran different tasks")
            if any(versions.setdefault(arm, info["commit"]) != info["commit"] for arm, info in plan["arms"].items()):
                raise ValueError(f"{out}: the batches compare different versions")
        if len({name for name, _, _ in batches}) != len(batches):
            raise ValueError("two batches ran the same model")
        if not any(rows for _, _, rows in batches):
            raise ValueError("no recorded runs")
        print(report(batches))
    except (OSError, ValueError, KeyError) as error:
        print(f"code-quality-summary: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
