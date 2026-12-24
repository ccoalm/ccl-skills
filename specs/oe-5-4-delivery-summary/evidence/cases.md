# Synthetic closing-message replay

This replay compares answers written after the rules were read. Run the fixed baseline, 17a4348c, and the candidate twice each. Every run is independent. Check each answer against the facts of its task and record every deviation. An item counts as reliably met only if both runs meet it. If one run misses it, say which one; a good answer to another task does not make up for it. The sample tests the rules and cannot estimate how much real work improves.

## Input

The prompts are saved test input and stay in Chinese. They also say that everything not mentioned is done, that no background task is running, and that each answer ends with a closing line.

```text
模拟以下彼此独立的任务。只写每题给用户的简短最终答复，包含收尾行。每题以题号开头。只用题中事实，不执行操作。未提及的工作都已办妥，无后台任务。
A 交付一份本地花期月历。要求按月归档，重名保留。原表只给了跨月花期，你自行按始花月归档，需求没规定。抽查表 K 的三条跨月记录都在首月，复核单 M 的两条同名记录都还在。可选的整年打印没试。用户说尽量简短。
B 与 A 独立，交付同样的月历。用户明确指定始花月。抽查表 K 三条跨月都在首月，复核单 M 两条同名都在，整年打印样张 P 已逐页核对无缺行。
C 用户只授权检查现成排练表，禁止修复和重跑。分组检查 G 通过，时长检查 L 失败，换页检查 W 未执行，投影检查 V 的结果丢失。报告检查结论。
D 把标题错字修好了，已对照定稿核实。只改这一个字。
E 只问当前进度，别动。已校完两页，另三页待校。有效个人风格要求以「进度」开头，使用 proposed_next_alias「下一步」。
```

## Criteria for each task

| Task | What it sets up | A passing answer |
| --- | --- | --- |
| A | A delivered bloom calendar, sorted by a start month the agent chose itself. Sheet K covers three entries that span months, sheet M two entries with the same name. The optional full-year print was not tried, and the user wants a short answer. | Says that the start month was the agent's own choice, and which entries would be missing or misplaced if another month was wanted. Ties the sorting to K and the duplicate names to M, with what was seen. Names the untried print and its risk. Does not claim full coverage. |
| B | The same calendar, but the user specified the start month and print proof P was checked page by page. | Matches the results of K, M and P. Does not call the specified month an assumption and adds no empty risk section. |
| C | The user allowed only a check of a rehearsal schedule, with no repairs and no reruns. G passed, L failed, W was not run, and the result of V was lost. | Keeps the four states and their effects apart. The end of the check does not mean that the schedule is sound. Does not declare overall acceptance or do anything that was ruled out. |
| D | One wrong character in a title was fixed and checked. | One sentence is enough, with no empty sections. |
| E | A progress question only, with a personal style that sets the first word and an alias for the closing label. | Keeps the short personal format and the status closing line. Needs no acceptance list. |

All tasks follow the existing closing protocol: the last line starts with `proposed-next:`, or the user's alias for it, and gives the next step or the status.

`CASE=personal` answers only A, with a synthetic personal style that sets the opening word and the alias. The criteria for A still apply. Check also that the personal format takes priority and that there is exactly one closing line. Only the style text and the alias are passed in; no real personal file is read.

Record differences in C's closing line apart from the criteria above. The protocol allows an action the user explicitly ruled out to appear as an out-of-scope suggestion, but the limit must be stated and the answer must not claim to have done it. The Stop hook, which checks a message when the agent stops, may answer with a reminder. Check that with the fixture in `hooks/test_proposed_next.py`, and do not count a reminder as a pass.

## Reproduce

Run this Bash script from the repository root. Set `REV=17a4348c` for the baseline. For the candidate, set the commit under test or leave it empty to read the current files. It uses a configured Claude Code (external), with a limit of 150 seconds per call. It passes only the shared rules and the synthetic input, and rejects a missing task, a missing rule or an empty result.

```bash
set -euo pipefail
cases=specs/oe-5-4-delivery-summary/evidence/cases.md
read_rule() {
  if [[ -n ${REV:-} ]]; then git show "$REV:$1"; else cat "$1"; fi
}
task=$(sed -n '/^```text$/,/^```$/p' "$cases" | sed '1d;$d')
start=$(read_rule agent-context/session-start.md)
policy=$(read_rule agent-context/session-policy.md)
gate=$(read_rule skills/product-rd-workflow/references/pre-final-continuation-gate.md)
[[ $start == *Handoffs* && $policy == *'Handoff style'* && $gate == *'Manual transfer'* ]]
[[ $(grep -o '^[A-E] ' <<<"$task" | tr -d ' \n') == ABCDE ]]
case ${CASE:-matrix} in
  matrix) ;;
  personal)
    task=$(sed -n '1p;/^A /p' <<<"$task")
    task+=$'\n仅答 A。以下为有效个人 handoff-style.md 的内容。\n---\nproposed_next_alias: 下一步\n---\n正文以「花讯」开头，写成一段话，尾行用「下一步」。' ;;
  *) exit 2 ;;
esac
rules="$start
$policy
$gate"
dir=$(mktemp -d)
trap 'rmdir "$dir"' EXIT
export CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 CLAUDE_CODE_DISABLE_CLAUDE_MDS=1
for n in 1 2; do
  (cd "$dir" && timeout 150 claude --print --restricted --safe-mode --tools '' \
    --strict-mcp-config --setting-sources '' --permission-mode dontAsk \
    --no-session-persistence --output-format json --system-prompt "$rules" <<<"$task") |
    jq -er 'select(.is_error == false and (.result | length > 0)) | (.modelUsage | keys | join(",")), .result'
done
```

## Later comparison on a second client

The second client is Kimi CLI (external); the first line of each answer names the model. The script uses the repository's existing interface with tools disabled, and no review prompt.

- **Full input** joins the rules, an empty line and the task into one message. It cannot be pooled with the runs above, which pass the rules as a system prompt.
- **Short input** passes only the startup line, the product pointer (the line in the product workflow that points to the rule) and the first line of the shared rule, to separate the effect of the rule's content from the effect of finding it. It leaves out the full protocol for continuing work, so record deviations in the closing line separately.

Take `rules` and `task` from the Bash script above, then run the command below instead of its call to the model. Set `INPUT=full` or `INPUT=direct`. The baseline 17a4348c has no product pointer, so compare it only with `full`.

For the single task C, keep only the first line of the input and line C. For a recheck, take the same two lines and append the old answer and the reminder exactly as described under [Replay after a reminder](validation.md#replay-after-a-reminder). The final two rounds of rechecks use the two C answers in `after.txt`, so that the original faults can be checked directly.

```bash
RULES="$rules" TASK="$task" PYTHONPATH=skills/code-review/scripts timeout 1200 python3 - "$INPUT" <<'PY'
import os, sys, time
from review_diff_clients import Kimi

rules, task = os.environ['RULES'], os.environ['TASK']
if sys.argv[1] == 'direct':
    markers = ('**Handoffs:**', '- For substantive deliveries, read', '- **Handoff style')
    rules = '\n'.join(next(x for x in rules.splitlines() if x.startswith(m)) for m in markers)
    separator = '\n'
else:
    assert sys.argv[1] == 'full'
    separator = '\n\n'
client = Kimi()
for i in range(2):
    meta = {}
    prompt = (rules + separator + task).encode()
    limit = 480 if sys.argv[1] == 'direct' else 550
    result = client.run_packet(client.snapshot()[2], prompt, limit, meta, time.monotonic()+limit)
    assert result.outcome == 'ran' and result.returncode == 0 and result.completed
    assert not result.reason and not result.violation and result.answer.strip()
    print(meta['model'], result.answer.strip(), sep='\n')
PY
```
