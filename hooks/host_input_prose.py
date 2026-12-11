"""Recognize continuation and permission language in assistant prose."""
import re


def prose_lines(text):
    """Yield assistant prose lines, skipping fenced, quoted and indented text."""
    if not isinstance(text, str):
        return
    fence = None
    for line in text.splitlines():
        stripped = line.strip()
        match = re.match(r'^(`{3,}|~{3,})', stripped)
        if match:
            token = match[1]
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and stripped == token:
                fence = None
            continue
        if fence is not None or stripped.startswith('>') or line.startswith(('    ', '\t')):
            continue
        yield stripped


HANDOFF = re.compile(r'(?:[-*] )?(?:\*\*)?proposed-next:(?:\*\*)?\s*(.+)')
# One inline-code pair around the whole label, list marker and bold outside it.
CODE_WRAPPED = re.compile(r'((?:[-*] )?(?:\*\*)?)`(proposed-next:[^`]*)`((?:\*\*)?)')


def handoff_line(line):
    """Match a whole prose line as a handoff label, unwrapping inline code."""
    wrapped = CODE_WRAPPED.fullmatch(line)
    return HANDOFF.fullmatch(''.join(wrapped.groups()) if wrapped else line)


def handoff_values(text):
    """Return assistant handoff values, never quoted examples or fenced output."""
    values = []
    for stripped in prose_lines(text):
        match = handoff_line(stripped)
        if match and match[1].strip() and not match[1].strip().startswith('<'):
            values.append(match[1].strip())
    return values


def declares_action(value):
    """A handoff value that declares an action, not a status or a blocker."""
    return not re.fullmatch(r'(?:(?:none|done)(?:\s*[—–-]\s*.+)?|blocked:\s*.+)', value, re.IGNORECASE)


# `done — <evidence>` reports the work finished; it is also the session close, so the
# close checks hold it to that claim.
CLOSE = re.compile(r'done\s*[—–-]\s*\S', re.IGNORECASE)


def declares_close(value):
    """A handoff value declaring the work finished: `done — <evidence>`."""
    return bool(CLOSE.match(value.strip()))


def handoff(text, actionable_only=False):
    """Recognize an assistant handoff, never quoted examples or fenced output."""
    return any(not actionable_only or declares_action(value) for value in handoff_values(text))


# A stop that waits on the user: a blocked handoff, a non-status "none" naming
# a wait for the user, or a last prose line asking permission. Matching is
# phrase-based so finished states ("PR approved", "tests confirm") stay quiet.
USER_WAIT = re.compile(
    r'^blocked:'
    r'|\b(?:await(?:s|ing)?|waiting (?:for|on)|pending)\s+(?:your|the user|user|the owner|owner|approval'
    r'|confirmation|a decision|decision|sign[- ]?off|input|reply|a resource|access|credentials)\b'
    r'|\b(?:approval|confirmation|decision|sign[- ]?off) (?:is )?(?:pending|needed|required)\b'
    r'|(?<!after )(?<!per )(?<!on )(?<!following )\byour (?:call|decision|approval|confirmation|go-ahead'
    r'|input|reply)\b|\b(?:up|over) to you\b'
    r'|\bneeds? (?:approval|confirmation|a decision|your|the owner|an owner|sign[- ]?off|access|credentials)\b'
    r'|待确认|待你(?:确认|决定|审批|批准|回复|选择)|等你|等待(?:你|用户|确认|审批|批准|授权|决定)|请你|请选择|需要你'
    r'|你来定|由你定|你定吧|由你决定|你决定|负责人未定|待审批|待批准|待授权', re.IGNORECASE)
PERMISSION_QUESTION = re.compile(
    r'(?:(?:^|[.;!:,—–-]\s*)(?:should|shall|may) I\b|\bcan I (?:proceed|continue|go ahead|start|merge|push)\b'
    r'|\b(?:do|would) you (?:want|like) me\b|\bwant me to\b'
    r'|\bok(?:ay)? to (?:merge|push|proceed|continue|go ahead|start|deploy)\b'
    r'|^(?:proceed|continue|go ahead)\b|\bgo ahead(?: and [^?？]{0,40})?(?=[?？])'
    r'|是否(?:继续|需要我|要我|合并|推送|提交|执行|开始)|需要我|请确认|你决定|您决定|由你决定|(?:^|我|[。，！；.!;,]\s*)继续'
    r'|继续吗|接着做|要不要我|要我(?:直接)?修复|可以吗|行吗'
    r'|(?<!已)(?<!已经)(?:推送|开\s*(?:MR|PR))[^。？?！!已]{0,40}吗)', re.IGNORECASE)
PERMISSION_REQUEST = re.compile(
    r'\blet me know if you(?:\'d| would)? (?:like|want) me to (?:continue|proceed|go ahead|push|merge)\b'
    r'|^要不要我[^。]*$', re.IGNORECASE)
# Requests that hand an input or a go-ahead back without a question mark:
# "please provide/specify X", "reply X and I will", "once you confirm, I'll".
HAND_BACK = re.compile(
    r'请(?:你|您)?(?:提供|给我|发我|告诉我|指定|明确|授权|注入|补充)'
    r'|(?:你|您)(?:回复|确认|同意|授权|批准|提供|指定)[^。！？!?]{0,40}(?:我就|我会|我再|我马上|即可|就能|就可以)'
    r'|(?:给我|发我)[^。！？!?]{0,60}(?:我就|就能|我马上|即可)|把[^。！？!?]{0,60}即可继续'
    r'|等(?:你|您)的?(?:确认|同意|授权|批准|回复|决定|指示)'
    r'|只需要?(?:你|您)?(?:确认|提供|指定|授权)'
    r'|\bplease (?:provide|send|share|specify|grant|authori[sz]e|confirm|approve)\b'
    r'|\b(?:once|after|when) you (?:confirm|approve|reply|send|provide|share|grant)\b[^.;!?]{0,80}'
    r'\bI(?:\'ll| will)\b'
    r'|^\W*(?:please )?(?:reply|respond|send me|give me|tell me)\b[^.;!?]{0,80}\band I(?:\'ll| will)\b',
    re.IGNORECASE)


# A final message that announces the agent's own next steps, recommends one, or
# parks one on a decision nobody was asked for, has not finished the work it names.
ANNOUNCED_STEP = re.compile(
    r'\b(?:next|now|then),? (?:I|we)(?:\'ll| will| am going to|\'m going to)\b'
    r'|\bI(?:\'ll| will) (?:now|next|then|start|begin|proceed|continue|move on)\b'
    r'|^(?:next|now),? let me\b|^let me now\b'
    r'|\b(?:still )?needs? to (?:settle|decide|agree on|confirm) (?:a |the )?(?:budget|cost|spend|quota|cap|limit)\b'
    r'|接下来(?:我|先)?(?:会|将|要|去|就|再|先)|下一步(?:我)?(?:会|将|要|去|就|先)|先推进'
    r'|我(?:会|将|马上|这就|随后|接着)(?:去|来|再|先)?(?:推进|做|处理|执行|修|改|补|跑|运行|实现|开始|继续|提交|推送|验证|测试|检查)'
    r'|^我来(?:做|处理|跟进|修|解决|跑|接手)'
    r'|还需要(?:先)?(?:确定|确认|决定|商定)|需要先(?:确定|确认|决定)'
    # A recommendation, or a step left open, for the work in progress names
    # work the answer did not do. Observed stops ended on "只建议补一次部署后冒烟",
    # "下一步该查…", "这一步还没做" or "只有要确认…才需要再跑一次" after
    # the user asked whether a step was needed or who would do it.
    r'|^(?:我|只|所以|因此)?建议(?:你)?(?:先|下一步|再|补|跑|重跑|复跑|用|在)'
    r'|下一步(?:该|应该?|是)|还(?:没|未)(?:做|跑|覆盖|验证|验收|复验|推送|提交)|才需要(?:再|补)?(?:跑|核对|验证|确认|检查|做)'
    # Work left unpushed or without its MR/PR is a step the agent can run; merging is not
    # listed, as merges stay the user's decision.
    r'|尚未(?:推送|提交|创建\s*(?:MR|PR))|\bnot (?:yet )?pushed\b|\bha(?:s|ve)(?:n\'t| not) been pushed\b'
    r'|如果[^。；]{0,40}(?:就|即)可以?收尾'
    r'|\bI (?:recommend|suggest)\b|\bthe next step (?:is|should be|would be)\b(?! (?:complete|done|finished)\b)'
    r'|^I(?:\'ll| will) (?:do|handle|take) (?:it|this|that)\b|\bonly needed if\b'
    r'|\b(?:is|are) (?:still |only )?recommended\b|\bif\b[^.;]{0,60}\b(?:we|you) can (?:close|wrap up)\b'
    r'|\b(?<!longer )(?<!not )(?:still )?needs? to be (?:run|rerun|verified|checked|tested|deployed)\b'
    r'|\bremains? to be (?:run|verified|checked|done)\b', re.IGNORECASE)
# Offers conditioned on the user are pleasantries or scope questions, not steps.
CONDITIONAL_OFFER = re.compile(r'\bif you\b|\blet me know\b|如果你|如需|如果需要|需要的话|要是你', re.IGNORECASE)


# A declared action that runs in its own session, worktree or agent. A modifier
# binds to the destination noun ("a new field in the session config" or "the
# new session's config" is not one), and "更新会话" or "另开一个文件" is not a new session.
SESSION_DISPATCH = re.compile(
    r'\b(?:new|fresh|separate|another|dedicated|its own|their own)\s+(?:[\w-]+\s+)?'
    r'(?:session|worktree|agent|chat|terminal)s?\b'
    r'(?!(?:\'s|’s)?\s+(?:config|configuration|table|token|cookie|id|state|timeout|store|cache|field|key|file'
    r'|variable|data|settings?|prompts?)\b)'
    r'|(?:(?<![更刷最重创])新的?|单独的?|独立的?|另一个|另外的?|另(?:开|起))[^。；！？，,]{0,8}?'
    r'(?:会话|worktree|工作树|终端|agent|智能体)'
    r'(?!(?:的)?(?:配置|超时|状态|表|记录|文件|变量|数据|设置|提示词|名称|文档))', re.IGNORECASE)
DISPATCH_STEP = (
    'The next step is meant to run in its own session, worktree or agent: when the current request and plan '
    'already authorize that step, launching that session is your action, not the user\'s; a preference for a '
    'fresh session changes where the step runs, not who starts it. An explicit stop, a planning-only or '
    'status-only request, or a later step the request never covered keeps the outcome this reminder already '
    'gives it (the stop, the status answer, or the next action named), not a launch. '
    'Load the dispatch owner first, then check every remaining step within that scope: one that already has a '
    'live agent or terminal working on it is left alone; one left part-way on a branch with no agent, or not '
    'started, gets a new session whose handoff points at the plan and its evidence; one already landed needs '
    'nothing. Launch only authorized steps whose preconditions are met and report an unmet one with its '
    'precondition. ')


# Quoted text is someone else's words; curly apostrophes read as straight ones.
# Bounded spans: an unclosed opener must not rescan the rest of the line.
QUOTED = re.compile(r'“[^”]{0,400}”|「[^」]{0,400}」|"[^"\n]{0,400}"|(?:^|(?<=[\s:：(（]))‘[^’]{0,400}’')


def _own_words(line):
    marker = LIST_ITEM.match(line)  # anchored: a search retries from every digit
    line = line[marker.end():] if marker else line
    # A removed quotation keeps a clause boundary, so a condition inside it
    # cannot veto the next sentence.
    return QUOTED.sub('。', INLINE_CODE.sub(' ', line)).replace('’', "'")


def announces_steps(text):
    lines = [line for line in prose_lines(text) if line and not handoff_line(line)]
    # Conditions qualify their own sentence/semicolon clause. A separate
    # optional offer must not hide an unconditional step elsewhere on the line.
    # List markers and inline code are not the agent's own words.
    clauses = (clause.strip('*_ ') for line in lines[-3:]
               for clause in re.split(r'[.;!?。；！？]', _own_words(line)))
    return any(ANNOUNCED_STEP.search(clause) and not CONDITIONAL_OFFER.search(clause)
               and not NO_WORK_LEFT.match(clause) for clause in clauses)


# "No further testing is recommended" rules work out rather than leaving it open.
NO_WORK_LEFT = re.compile(r'(?:no|nothing)\b', re.IGNORECASE)


def waits_on_user(values):
    return any(USER_WAIT.search(value) for value in values
               if not re.fullmatch(r'none\s*[—–-]\s*status only\.?', value, re.IGNORECASE))


INLINE_CODE = re.compile(r'`[^`]*`')
LIST_ITEM = re.compile(r'(?:[-*+]|\d+[.)])\s')
CJK = re.compile(r'[\u3000-\u303f\u3400-\u9fff\uff00-\uffef]')


def _prose_blocks(text):
    """(block, is_list_item) pairs: soft-wrapped lines join once per block; blank
    lines, handoff labels, headings and list markers start new blocks, and list
    markers are dropped ("1." must not end a clause, "1)" must not hide one)."""
    blocks, parts, item = [], [], False

    def flush():
        if parts:
            pieces = [parts[0]]
            for previous, line in zip(parts, parts[1:]):
                # A wrap between two CJK characters carries no space in the source.
                pieces += ['' if CJK.match(previous[-1:]) and CJK.match(line[:1]) else ' ', line]
            blocks.append((''.join(pieces), item))

    for line in prose_lines(text):
        starts = not line or handoff_line(line) or line.startswith('#') or LIST_ITEM.match(line)
        if not starts and parts:
            parts.append(line)
            continue
        flush()
        keep = bool(line) and not handoff_line(line)
        marker = LIST_ITEM.match(line) if keep else None
        parts, item = ([line[marker.end():] if marker else line] if keep else []), bool(marker)
    flush()
    return blocks


def hands_back(text):
    """True when the last three prose blocks hand an input or go-ahead back."""
    tagged, conditional = [], False
    for block, item in _prose_blocks(text):
        if item:
            # Items under a conditional introduction ending in a colon are optional.
            tagged.append((block, conditional))
            continue
        tagged.append((block, False))
        intro = block.rstrip('*_ ')
        # Only the clause that introduces the list decides whether its items are optional.
        conditional = bool(intro.endswith((':', '：'))
                           and CONDITIONAL_OFFER.search(re.split(r'[.;!?。；！？]', intro)[-1]))
    # Optional offers ("如需排查，请提供日志") qualify only their own clause, and
    # inline code is quoted text, not the agent's own request.
    return any(HAND_BACK.search(clause) and not CONDITIONAL_OFFER.search(clause)
               for block, optional in tagged[-3:] if not optional
               for clause in (part.strip() for part in re.split(r'[.;!?。；！？]', INLINE_CODE.sub(' ', block))))


# A choice handed back to the user without a label: "「A」和「B」由你选定", "Which name do
# you choose, A or B?", "the rollout order is your call". Observed after edits on Claude
# Code and Codex with no recheck, so the reply skipped the handoff style. Precision comes
# first: a recheck that fires on a status question costs a pass on every such answer.
DECISION_HAND_BACK = re.compile(
    r'由(?:你|您)(?:来)?(?:选|定|决定|拍板|确定|选择)'
    # A future condition ("需要你拍板时，我会…") describes a later step, not a choice due now.
    r'|(?:请|需要|等|待)(?:你|您)(?:来)?(?:选|定|决定|拍板|选择)(?![^，,。；！？]{0,20}(?:时|的时候|的话)[，,])'
    r'|你(?:想|要|倾向|希望)(?:选|用)?哪(?:个|种|一)'
    # "your call" as the predicate, not "reflect your decision to use X".
    # "your call" as the predicate ("is your call") or a heading ("Your decision:"), not as the
    # object of a finished act ("recorded your decision", "It was your call").
    r'|(?:\bis|[\'’]s) (?:your|the user\'s) (?:call|decision|choice)\s*$|\b(?:your|the user\'s) (?:call|decision|choice)\s*[:：]'
    r'|\bup to you\b|\byours to (?:decide|choose|pick)\b'
    r'|\b(?:decision|choice|call)\b[^.?!]{0,60}\b(?:is|stays|remains) (?:yours|with you)\b'
    r'|\bplease (?:pick|choose|decide|select)\b'
    r'|\b(?:do|would) you prefer\b'
    r'|\bwhich\b[^.?!:]{0,40}\b(?:do|would|will) you (?:choose|prefer|pick|like|want)\b', re.IGNORECASE)
# A question that offers alternatives ("Galaxy or Voyager?", 「「星河」还是「远航」？」,
# "Should it be called A or B?"). A question about a fact ("Did it show a warning or an
# error?", "Why does A or B fail?") or one closed by 吗/呢 asks what happened, and 还是 means
# "still" there; "do you want A or B" stays a choice.
CHOICE_MARK = re.compile(r'\s(?:or)\s|还是', re.IGNORECASE)
STATUS_QUESTION = re.compile(
    r'^(?:(?:did|does|do|is|are|was|were|has|have|had|can|could|will|may|might)\b'
    r'(?!\s+you\s+(?:want|prefer|like|choose|pick)\b)|what\b|why\b|how\b|where\b|when\b|who\b)'
    r'|[吗呢么][?？]$', re.IGNORECASE)
CODE_SPAN = re.compile(r'``[^`\n]{0,400}``|`[^`\n]{0,400}`')
QUOTE_MARKS = re.compile(r'[“”「」『』"]')
# A quoted question ("The prompt still says “A or B? Pick one.”") is someone else's words.
QUOTED_QUESTION = re.compile(r'“[^”\n]{0,200}”|「[^」\n]{0,200}」|"[^"\n]{0,200}"')
# An optional extra ("If helpful, would you like A or B?") the existing offer guard misses.
OPTIONAL_EXTRA = re.compile(r'\bif (?:helpful|useful|needed|you(?:\'d| would)? like)\b|如果需要|需要的话', re.IGNORECASE)
# Only a block's tail can hand a choice back; a cap keeps pasted output from costing seconds.
BLOCK_TAIL = 2000
# A decision deferred to a later step ("再把结果给你，由你决定是否合并", "发布时再由你决定") is a
# plan, not a choice due now.
DEFERRED = re.compile(r'(?:再|之后|以后|然后|届时|回来后|完成后)[^。；！？]{0,30}(?:由|请|等|待)(?:你|您)')


def _decision_blocks(text):
    """The last three prose blocks, minus list items under a conditional introduction."""
    tagged, conditional = [], False
    for block, item in _prose_blocks(text):
        tagged.append((block, item and conditional))
        if not item:
            intro = block.rstrip('*_ ')
            conditional = bool(intro.endswith((':', '：'))
                               and CONDITIONAL_OFFER.search(re.split(r'[.;!?。；！？]', intro)[-1]))
    return [block[-BLOCK_TAIL:] for block, optional in tagged[-3:] if not optional]


def hands_decision(text):
    """True when the last three prose blocks leave a choice to the user, in words or as a question."""
    blocks = _decision_blocks(text)
    if not blocks:
        return False
    # Sentences, split after question marks too, so an offer in one sentence never vetoes another.
    sentences = [part.strip() for block in blocks
                 for part in re.split(r'(?<=[?？])|[;!。；！]|\.(?!\d)', _own_words(CODE_SPAN.sub(' ', block)))]
    if any(DECISION_HAND_BACK.search(sentence) and not CONDITIONAL_OFFER.search(sentence)
           and not DEFERRED.search(sentence) for sentence in sentences):
        return True
    # A question keeps its quoted option names; only the quote and emphasis marks go, and a
    # lead-in label ("Decision for you: should it be A or B?") is not the question's opener.
    for block in blocks:
        # Inline-code option names stay as a placeholder word: "`A` or `B`?" still offers two.
        plain = re.sub(r'[*_]{1,3}', '', QUOTE_MARKS.sub('', CODE_SPAN.sub(' x ', QUOTED_QUESTION.sub(
            lambda quote: ' ' if re.search(r'[?？]', quote.group()) else quote.group(), block))))
        for part in re.split(r'(?<=[?？])|[;!。；！]|\.(?!\d)', plain):
            question = re.split(r'[:：]\s*', part.strip())[-1].strip()
            if (question.endswith(('?', '？')) and len(question) <= 120 and CHOICE_MARK.search(question)
                    and not STATUS_QUESTION.search(question) and not STATUS_QUESTION.search(part.strip())
                    and not CONDITIONAL_OFFER.search(part) and not OPTIONAL_EXTRA.search(part)
                    and not DEFERRED.search(part)):
                return True
    return False


def asks_permission(text):
    lines = [line for line in prose_lines(text) if line and not handoff_line(line)]
    if not lines:
        return False
    line = lines[-1]
    # Remove one terminal emphasis pair, including a question after a prose
    # prefix. Fixed marker choices keep malformed Markdown scans linear.
    for marker in ('***', '___', '**', '__', '*', '_'):
        if not line.endswith(marker):
            continue
        opening = line.rfind(marker, 0, len(line) - len(marker))
        if (opening >= 0 and not line[opening + len(marker)].isspace()
                and (opening == 0 or not (line[opening - 1].isalnum()
                                         or line[opening - 1] in '\\*_'))):
            line = line[:opening] + line[opening + len(marker):-len(marker)]
            break
    # Test terminal punctuation once, rather than rescanning the remaining
    # suffix for every permission phrase in an unpunctuated long line.
    return bool((line.endswith(('?', '？')) and PERMISSION_QUESTION.search(line))
                or PERMISSION_REQUEST.search(line))
