import {
  appendFileSync,
  chmodSync,
  existsSync,
  lstatSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  readdirSync,
  realpathSync,
  rmSync,
  statSync,
  writeFileSync,
} from "node:fs"
import { dirname, isAbsolute, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { execFileSync, spawnSync } from "node:child_process"
import { createHash, randomUUID } from "node:crypto"
import { tmpdir } from "node:os"

const PLUGIN_DIR = dirname(fileURLToPath(import.meta.url))
const LOCAL_REPO_ROOT = resolve(PLUGIN_DIR, "..")
const SOURCE_REPO_ROOT = resolve(PLUGIN_DIR, "../..")
const HOST_HOME = process.env.HOME ?? ""
const BOOTSTRAP_PATHS = [
  join(LOCAL_REPO_ROOT, "bootstrap.md"),
  join(LOCAL_REPO_ROOT, "ccl-skills", "bootstrap.md"),
  join(HOST_HOME, ".config", "opencode", "ccl-skills", "bootstrap.md"),
  join(SOURCE_REPO_ROOT, "agent-context", "session-start.md"),
]
const MANIFEST_PATHS = [
  join(HOST_HOME, ".config", "opencode", "ccl-skills-npm", "install-manifest.json"),
  join(LOCAL_REPO_ROOT, ".opencode", "ccl-skills", "install-manifest.json"),
  join(LOCAL_REPO_ROOT, "ccl-skills", "install-manifest.json"),
  join(HOST_HOME, ".config", "opencode", "ccl-skills", "install-manifest.json"),
]
const RUNTIME_ROOTS = [
  join(LOCAL_REPO_ROOT, "ccl-skills", "runtime"),
  join(HOST_HOME, ".config", "opencode", "ccl-skills", "runtime"),
  SOURCE_REPO_ROOT,
]
const WORKTREE_MARKER = ".worktree-only"
const UPDATE_REMINDER_DAYS = Number(process.env.CCL_SKILLS_UPDATE_REMINDER_DAYS ?? "7")
const MAX_TRANSCRIPT_BYTES = 4 * 1024 * 1024
// Distinctive substring of bootstrap.md; when the system prompt already carries
// it (e.g. the source repo's opencode.json instructions), skip the second copy.
const BOOTSTRAP_DEDUPE_MARKER = "ccl-skills-routing"
const TASK_ENTRY_MARKER = "<ccl-task-entry>"
const UPDATE_REMINDER_MARKER = "CCL Skills Update Reminder"

// Keep this inventory in one-to-one correspondence with hooks/hooks.json.
// The npm test compares the two so a newly shipped command hook cannot remain
// silently inactive in OpenCode.
const OPENCODE_HOOK_BINDINGS = Object.freeze({
  "session-start.sh": "experimental.chat.system.transform",
  "task-entry.sh": "experimental.chat.system.transform",
  "skill-context-compact.sh": "event:session.compacted:PreCompact/PostCompact bridge",
  "guard-edit-isolation.sh": "tool.execute.before:edit/write/apply_patch",
  "owner-dispatch-guard.sh": "tool.execute.before:edit/write/apply_patch/bash",
  "guard-merge-authorization.sh": "tool.execute.before:bash",
  "guard-broad-local-test.sh": "tool.execute.before:bash and tool.execute.after:bash",
  "remind-unverified-cli-flag.sh": "tool.execute.before:bash",
  "remind-untracked-background.sh": "tool.execute.before:bash",
  "remind-test-pipeline.sh": "tool.execute.before:bash",
  "remind-review-covers-head.sh": "tool.execute.before:bash",
  "guard-delegation-owner.sh": "tool.execute.before:task/agent",
  "guard-question-context.sh": "tool.execute.before:question",
  "remind-post-merge-cleanup.sh": "tool.execute.after:bash",
  "merge-authorization-prompt.sh": "chat.message and tool.execute.after:question",
  "subagent-start.sh": "tool.execute.before:task/agent",
  "owner-dispatch-stop.sh": "event:session.idle/session.status",
  "skill-extraction-gate-stop.sh": "event:session.idle/session.status",
  "proposed-next-stop.sh": "event:session.idle/session.status",
  // Inert here: it acts only for a Claude Code sdk entrypoint, which runHook never passes on.
  "headless-background-stop.sh": "event:session.idle/session.status",
})

type HookJson = {
  hookSpecificOutput?: {
    permissionDecision?: "allow" | "ask" | "deny"
    permissionDecisionReason?: string
    additionalContext?: string
  }
  decision?: "block" | string
  reason?: string
  systemMessage?: string
}

type HookRun = {
  status: "ok" | "missing" | "error"
  output?: HookJson
  message?: string
}

function runtimeRoot() {
  for (const root of RUNTIME_ROOTS) {
    try {
      if (existsSync(join(root, "hooks", "hooks.json"))) return root
    } catch {
      // Try the next package/source layout.
    }
  }
  return null
}

function runHook(root: string | null, script: keyof typeof OPENCODE_HOOK_BINDINGS, payload: object, cwd: string, timeout: number): HookRun {
  if (!root) return { status: "missing", message: "OpenCode hook runtime is not installed" }
  const path = join(root, "hooks", script)
  try {
    if (!existsSync(path) || !lstatSync(path).isFile() || lstatSync(path).isSymbolicLink()) {
      return { status: "missing", message: `${script} is missing from the OpenCode hook runtime` }
    }
    // A Claude Code entrypoint inherited from a parent process does not describe this OpenCode
    // session, so no hook here may act on it.
    const { CLAUDE_CODE_ENTRYPOINT: _inheritedEntrypoint, ...inherited } = process.env
    const result = spawnSync("bash", [path], {
      cwd,
      encoding: "utf8",
      env: { ...inherited, CLAUDE_PLUGIN_ROOT: root },
      input: JSON.stringify(payload),
      maxBuffer: 256 * 1024,
      timeout,
    })
    if (result.error || result.status !== 0) {
      return { status: "error", message: result.error?.message ?? `${script} exited ${result.status}` }
    }
    const stdout = result.stdout.trim()
    if (!stdout) return { status: "ok", output: {} }
    const output = JSON.parse(stdout)
    if (!output || typeof output !== "object" || Array.isArray(output)) throw new Error("hook output is not an object")
    return { status: "ok", output: output as HookJson }
  } catch (error) {
    return { status: "error", message: error instanceof Error ? error.message : String(error) }
  }
}

function permission(run: HookRun) {
  const decision = run.output?.hookSpecificOutput?.permissionDecision
  const reason = run.output?.hookSpecificOutput?.permissionDecisionReason
  return { decision, reason }
}

function enforce(run: HookRun, label: string) {
  if (run.status !== "ok") {
    throw new Error(`${label} could not run.\n${run.message ?? "The CCL hook runtime is unavailable."}`)
  }
  const result = permission(run)
  if (result.decision !== "ask" && result.decision !== "deny") return
  throw new Error(`${label} blocked this operation.\n${result.reason ?? "The CCL hook denied the operation."}`)
}

function additionalContext(run: HookRun) {
  const value = run.output?.hookSpecificOutput?.additionalContext
  return typeof value === "string" ? value.trim() : ""
}

// Mirrors hooks/hazard_cards.py: the five card classes and the 1,200-byte card budget.
const HAZARD_CARD_LINE = /^\[ccl-hazard-card:(?:concurrency|tx_money_auth|retry_idempotency|contract_schema|failure_timeout)\] /
const MAX_HAZARD_CARD_BYTES = 1200
// Mirrors STAGE_NOTE in hooks/skill-loading.py. One fixed line, outside the card budget.
const STAGE_NOTE_LINE = /^ccl-skills:product-rd-workflow is loaded in this context: /
// Mirrors the opening of BRIEF_CHECK in hooks/skill-loading.py, under the same rules.
const BRIEF_CHECK_LINE = /^If this work starts from a brief, task file or earlier plan, /

function hazardCardBlocks(text: string) {
  const disabled = (process.env.CCL_DISABLE_HAZARD_CARDS ?? "").trim().toLowerCase()
  if (["1", "true", "yes", "on"].includes(disabled)) return []
  const ownerHint = /^Candidate stack owner\(s\): ccl-skills:[a-z-]+(?:, ccl-skills:[a-z-]+)*\.$/
  return text.split("\n").filter((line) => HAZARD_CARD_LINE.test(line) || ownerHint.test(line)
    || STAGE_NOTE_LINE.test(line) || BRIEF_CHECK_LINE.test(line))
}

function boundedHazardCards(lines: string[]) {
  const kept: string[] = []
  let used = 0
  for (const line of new Set(lines)) {
    if (STAGE_NOTE_LINE.test(line) || BRIEF_CHECK_LINE.test(line)) {
      kept.push(line)
      continue
    }
    const bytes = Buffer.byteLength(line, "utf8") + (used ? 1 : 0)
    if (used + bytes > MAX_HAZARD_CARD_BYTES) continue
    kept.push(line)
    used += bytes
  }
  return kept.join("\n")
}

function claudeToolName(tool: string) {
  const names: Record<string, string> = {
    edit: "Edit",
    write: "Write",
    apply_patch: "Edit",
    bash: "Bash",
    task: "Task",
    agent: "Agent",
    skill: "Skill",
  }
  return names[tool] ?? tool
}

// OpenCode 2 file tools read `~` and `~/...` as the home directory; 1.x tools
// take them literally, relative to the project (`home` selects which).
function resolveTarget(directory: string, path: string, home: boolean) {
  if (home && path === "~") return resolve(HOST_HOME)
  // join, as OpenCode does, keeps `~//x` under the home directory.
  if (home && path.startsWith("~/")) return resolve(join(HOST_HOME, path.slice(1)))
  return resolve(directory, path)
}

// The paths a patch names, as written.
function patchTargets(patchText: unknown) {
  if (typeof patchText !== "string") return []
  const targets: string[] = []
  // OpenCode's patch parser splits on \n only, drops a trailing \r, trims the
  // header and slices the path off it, so a path may hold any other
  // character. Match the same way; an extra match only adds a target.
  for (const raw of patchText.split("\n")) {
    const line = raw.replace(/\r$/, "").trim()
    const match = line.match(/^\*\*\* (?:Add|Update|Delete) File: ([\s\S]+)$/) ?? line.match(/^\*\*\* Move to: ([\s\S]+)$/)
    const target = match?.[1].trim()
    if (target) targets.push(target)
  }
  return targets
}

function patchPaths(patchText: unknown, directory: string, home: boolean) {
  return [...new Set(patchTargets(patchText).map((target) => resolveTarget(directory, target, home)))]
}

function editPaths(tool: string, args: Record<string, unknown>, directory: string, home: boolean) {
  if (tool === "apply_patch") return patchPaths(args.patchText, directory, home)
  if (tool !== "edit" && tool !== "write") return []
  const value = args.filePath ?? args.file_path ?? args.path
  return typeof value === "string" && value ? [resolveTarget(directory, value, home)] : []
}

// A Bash call runs in its `workdir` when it names one.
function commandDirectory(args: Record<string, unknown>, directory: string, home: boolean) {
  return typeof args.workdir === "string" && args.workdir ? resolveTarget(directory, args.workdir, home) : directory
}

// Hooks need an existing directory to start in; a guard still sees the
// requested one in its payload.
function existingDirectory(path: string, fallback: string) {
  if (existsSync(path)) return path
  return nearestExistingDir(join(path, "_")) ?? fallback
}

function promptText(parts: unknown) {
  if (!Array.isArray(parts)) return ""
  return parts
    .filter((part): part is { type: string; text: string } => Boolean(part) && typeof part === "object" && (part as { type?: unknown }).type === "text" && (part as { synthetic?: unknown }).synthetic !== true && typeof (part as { text?: unknown }).text === "string")
    .map((part) => part.text)
    .join("\n")
}

const STOP_BACKSTOP_MARKER = "[ccl-skills stop backstop]"

function readBootstrap() {
  for (const path of BOOTSTRAP_PATHS) {
    try {
      if (existsSync(path)) return readFileSync(path, "utf8")
    } catch {
      // Try the next bootstrap source.
    }
  }

  return ""
}

function readManifest() {
  for (const path of MANIFEST_PATHS) {
    try {
      if (!existsSync(path)) continue
      return JSON.parse(readFileSync(path, "utf8")) as {
        installedAt?: string
        sourceCommit?: string
        sourceKind?: string
        npmPackage?: string
        installed_at?: string
        source_commit?: string
        install_mode?: string
        installer?: string
      }
    } catch {
      // Ignore malformed or unreadable manifests; the plugin must not break startup.
    }
  }

  return null
}

function updateReminder() {
  if (!Number.isFinite(UPDATE_REMINDER_DAYS) || UPDATE_REMINDER_DAYS <= 0) return ""

  const manifest = readManifest()
  if (!manifest) return ""
  const installedAtValue = manifest.installedAt ?? manifest.installed_at
  if (typeof installedAtValue !== "string") return ""

  const installedAt = Date.parse(installedAtValue)
  if (!Number.isFinite(installedAt)) return ""

  const ageDays = Math.floor((Date.now() - installedAt) / 86_400_000)
  if (ageDays < UPDATE_REMINDER_DAYS) return ""

  const sourceCommit = manifest.sourceCommit ?? manifest.source_commit
  const commit = typeof sourceCommit === "string" ? ` commit ${sourceCommit.slice(0, 12)}` : ""
  const modeValue = manifest.sourceKind ?? manifest.install_mode
  const mode = typeof modeValue === "string" ? ` (${modeValue})` : ""
  const isNpmInstall = manifest.npmPackage === "@ccoalm/ccl-skills" || manifest.installer === "ccl-skills-opencode-cli"
  const updateInstruction = isNpmInstall
    ? "Installed via the npm package. Ask before changing global npm state: run `ccl-skills update` to preview; only after explicit confirmation run `ccl-skills update --yes`, then restart OpenCode."
    : "Installed from a source checkout. Run `/ccl-update-skills` (or fast-forward the ccl-skills checkout and run `bash scripts/install-opencode.sh`), then restart OpenCode."
  return [
    "\n# CCL Skills Update Reminder",
    `The installed ccl-skills OpenCode assets${mode}${commit} are ${ageDays} day(s) old.`,
    updateInstruction,
  ].join("\n")
}

function git(args: string[], cwd: string) {
  return execFileSync("git", args, {
    cwd,
    encoding: "utf8",
    stdio: ["ignore", "pipe", "ignore"],
  }).trim()
}

// A write may target a file in a directory that does not exist yet; running
// git from a missing cwd throws and would silently disable the guard for
// exactly that case, so walk up to the nearest existing ancestor.
function nearestExistingDir(filePath: string) {
  let dir = dirname(filePath)
  while (dir !== "/" && dir !== "." && !existsSync(dir)) dir = dirname(dir)
  return existsSync(dir) ? dir : null
}

function repoCheckoutPaths(cwd: string) {
  // Resolve toplevel, git-dir, and git-common-dir in one git process; fall back
  // to three individual calls only when a repo path itself contains a newline.
  const combined = execFileSync("git", ["rev-parse", "--show-toplevel", "--git-dir", "--git-common-dir"], {
    cwd,
    encoding: "utf8",
    stdio: ["ignore", "pipe", "ignore"],
  }).replace(/\r?\n$/, "")
  const parts = combined.split(/\r?\n/)
  if (parts.length === 3 && parts[0]) {
    return { repoRoot: parts[0], gitDir: parts[1], gitCommonDir: parts[2] }
  }
  const repoRoot = git(["rev-parse", "--show-toplevel"], cwd)
  if (!repoRoot) return null
  return {
    repoRoot,
    gitDir: git(["rev-parse", "--git-dir"], cwd),
    gitCommonDir: git(["rev-parse", "--git-common-dir"], cwd),
  }
}

function isPrimaryCheckout(repoRoot: string, gitDir: string, gitCommonDir: string) {
  // A linked worktree's git-dir lives under <common>/.git/worktrees/<id>;
  // in the primary checkout git-dir and git-common-dir are the same path.
  return resolve(repoRoot, gitDir) === resolve(repoRoot, gitCommonDir)
}

function liveWorktreeCount(cwd: string) {
  let count = 0
  let inEntry = false
  let prunable = false
  for (const line of git(["worktree", "list", "--porcelain"], cwd).split("\n")) {
    if (line.startsWith("worktree ")) {
      inEntry = true
      prunable = false
    } else if (line.startsWith("prunable")) {
      prunable = true
    } else if (line === "") {
      if (inEntry && !prunable) count++
      inEntry = false
    }
  }
  if (inEntry && !prunable) count++
  return count
}

// Mirrors hooks/guard-edit-isolation.sh (the Claude Code PreToolUse guard):
// allow edits from a linked worktree; deny PRIMARY-checkout edits when
//   (a) the repo declares itself shared via a committed `.worktree-only`
//       marker — regardless of branch; or
//   (b) another LIVE worktree exists (parallel work in progress).
// The remaining cases (any other primary checkout, a worktree on the default
// branch) are decided once, by that script, which runs right after this check.
function blockReason(filePath: string) {
  try {
    // Resolve a symlinked target (and symlinked ancestors, e.g. /tmp on
    // macOS) so a path pointing into a protected repo is judged by its real
    // location; otherwise repo paths from git (already resolved) and the
    // caller-supplied path silently disagree and the guard never fires.
    let target = resolve(filePath)
    try {
      if (lstatSync(target).isSymbolicLink()) target = realpathSync(target)
    } catch {
      // Target does not exist yet (new file) — judge by its directory below.
    }
    let cwd = nearestExistingDir(target)
    if (!cwd) return null
    cwd = realpathSync(cwd)
    // Repo membership comes from the file's own directory, so no separate
    // containment check is needed (mirrors the Claude hook).
    const paths = repoCheckoutPaths(cwd)
    if (!paths) return null
    const { repoRoot, gitDir, gitCommonDir } = paths
    if (!isPrimaryCheckout(repoRoot, gitDir, gitCommonDir)) return null

    if (existsSync(join(repoRoot, WORKTREE_MARKER))) {
      return `[${repoRoot}] is marked as a shared repository (.worktree-only): never edit the primary checkout directly, regardless of branch.`
    }
    const live = liveWorktreeCount(cwd)
    if (live > 1) {
      return `[${repoRoot}] has ${live} live worktrees (parallel work in progress): edit in the matching worktree instead of the primary checkout.`
    }
    return null
  } catch {
    return null
  }
}

function potentialLandingCommand(command: unknown) {
  return typeof command === "string" && /\b(?:git\s+(?:push|merge)|gh\b[^\n;&|]*\bpr\s+merge|glab\b[^\n;&|]*\bmr\s+(?:merge|accept)|curl|wget)\b/i.test(command)
}

const MAX_SCHEDULED_COMMAND = 16 * 1024

// Broader than potentialLandingCommand: a scheduled command never reaches the
// merge guard, so a git, gh, glab or hub call naming push, merge or accept
// within one command, and any curl or wget, is treated as landing.
function scheduledLandingCommand(command: unknown) {
  if (typeof command !== "string") return false
  if (/\b(?:curl|wget|ccl-merge-grant)\b/i.test(command)) return true
  return command.split(/[\n;&|]/).some((part) => /\b(?:git|gh|glab|hub)\b/i.test(part) && /\b(?:push|merge|accept)\b/i.test(part))
}

function refuseScheduledCommand(command: unknown) {
  if (typeof command === "string" && command.length > MAX_SCHEDULED_COMMAND) {
    throw new Error(`ccl-skills cannot check a scheduled command this long (over ${MAX_SCHEDULED_COMMAND} characters); it was not run.`)
  }
}

export const CclSkills = async (context: {
  directory?: string
  worktree?: string
  // OpenCode 2 tools read `~/` as the home directory.
  expandHomePaths?: boolean
  client?: {
    session?: {
      get?: (input: unknown) => Promise<unknown>
      prompt?: (input: unknown) => Promise<unknown>
      promptAsync?: (input: unknown) => Promise<unknown>
    }
  }
} = {}) => {
  const directory = resolve(context.directory ?? context.worktree ?? process.cwd())
  const homePaths = context.expandHomePaths === true
  const hooksRoot = runtimeRoot()
  const MAX_PENDING_CALLS = 64
  const MAX_PENDING_SESSIONS = 256
  let syntheticCallSeq = 0
  const parentSessions = new Map<string, string>()
  const idleInFlight = new Set<string>()
  type SessionPending = {
    skills: Map<string, string>
    hazardCards: Map<string, string>
    syntheticQueues: Map<string, Array<{ callID: string; skillName?: string }>>
  }
  const pendingBySession = new Map<string, SessionPending>()
  let stateRoot: string | null = null

  function normalizeCallID(raw?: string) {
    return typeof raw === "string" && raw.length > 0 ? raw : null
  }

  function normalizeSkillName(raw: unknown) {
    return typeof raw === "string" && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(raw) && raw.length <= 64
      ? raw
      : undefined
  }

  function getOrCreateSessionPending(sessionID: string) {
    const existing = pendingBySession.get(sessionID)
    if (existing) {
      pendingBySession.delete(sessionID)
      pendingBySession.set(sessionID, existing)
      return existing
    }
    while (pendingBySession.size >= MAX_PENDING_SESSIONS) {
      const oldestSession = pendingBySession.keys().next().value
      if (oldestSession === undefined) break
      pendingBySession.delete(oldestSession)
    }
    const created: SessionPending = { skills: new Map(), hazardCards: new Map(), syntheticQueues: new Map() }
    pendingBySession.set(sessionID, created)
    return created
  }

  function pruneSessionPending(sessionID: string, state: SessionPending) {
    if (state.skills.size === 0 && state.hazardCards.size === 0 && state.syntheticQueues.size === 0) {
      pendingBySession.delete(sessionID)
    }
  }

  function setBounded(map: Map<string, string>, callID: string, value: string) {
    if (map.has(callID)) map.delete(callID)
    while (map.size >= MAX_PENDING_CALLS) {
      const oldest = map.keys().next().value
      if (oldest === undefined) break
      map.delete(oldest)
    }
    map.set(callID, value)
  }

  function setBoundedPendingSkill(sessionID: string, callID: string, name: string) {
    setBounded(getOrCreateSessionPending(sessionID).skills, callID, name)
  }

  function setPendingHazardCards(sessionID: string, callID: string, cards: string) {
    setBounded(getOrCreateSessionPending(sessionID).hazardCards, callID, cards)
  }

  function takePendingHazardCards(sessionID: string, callID: string) {
    const state = pendingBySession.get(sessionID)
    if (!state) return ""
    const cards = state.hazardCards.get(callID) ?? ""
    state.hazardCards.delete(callID)
    pruneSessionPending(sessionID, state)
    return cards
  }

  function deletePendingSkill(sessionID: string, callID: string) {
    const state = pendingBySession.get(sessionID)
    if (!state) return
    state.skills.delete(callID)
    state.hazardCards.delete(callID)
    pruneSessionPending(sessionID, state)
  }

  function takePendingSkill(sessionID: string, callID: string) {
    const state = pendingBySession.get(sessionID)
    if (!state) return undefined
    const name = state.skills.get(callID)
    state.skills.delete(callID)
    pruneSessionPending(sessionID, state)
    return name
  }

  function enqueueSyntheticCall(sessionID: string, tool: string, callID: string, skillName?: string) {
    const state = getOrCreateSessionPending(sessionID)
    let queue = state.syntheticQueues.get(tool)
    if (!queue) {
      queue = []
      state.syntheticQueues.set(tool, queue)
    }
    while (queue.length >= MAX_PENDING_CALLS) {
      const evicted = queue.shift()
      if (evicted) {
        state.skills.delete(evicted.callID)
        state.hazardCards.delete(evicted.callID)
      }
    }
    queue.push({ callID, skillName })
  }

  function rollbackSyntheticCall(sessionID: string, tool: string, callID: string) {
    const state = pendingBySession.get(sessionID)
    if (!state) return
    const queue = state.syntheticQueues.get(tool)
    if (queue) {
      const idx = queue.findIndex((entry) => entry.callID === callID)
      if (idx !== -1) queue.splice(idx, 1)
      if (!queue.length) state.syntheticQueues.delete(tool)
    }
    state.skills.delete(callID)
    state.hazardCards.delete(callID)
    pruneSessionPending(sessionID, state)
  }

  function dequeueSyntheticCall(sessionID: string, tool: string, skillHint?: string) {
    const state = pendingBySession.get(sessionID)
    if (!state) return null
    const queue = state.syntheticQueues.get(tool)
    if (!queue || !queue.length) return null
    if (tool === "skill") {
      const idx = queue.findIndex((entry) => entry.skillName === skillHint)
      if (idx === -1) return null
      const [matched] = queue.splice(idx, 1)
      if (!queue.length) state.syntheticQueues.delete(tool)
      pruneSessionPending(sessionID, state)
      return matched.callID
    }
    const next = queue.shift()!
    if (!queue.length) state.syntheticQueues.delete(tool)
    pruneSessionPending(sessionID, state)
    return next.callID
  }

  function clearSessionPending(sessionID: string) {
    pendingBySession.delete(sessionID)
  }

  function ensureStateRoot() {
    if (stateRoot) return stateRoot
    stateRoot = mkdtempSync(join(tmpdir(), "ccl-skills-opencode-"))
    chmodSync(stateRoot, 0o700)
    return stateRoot
  }

  function transcriptPath(sessionID: string) {
    try {
      const key = createHash("sha256").update(sessionID).digest("hex")
      const path = join(ensureStateRoot(), `${key}.jsonl`)
      if (!existsSync(path)) writeFileSync(path, "", { mode: 0o600 })
      return path
    } catch {
      return ""
    }
  }

  function appendTranscript(sessionID: string, value: object) {
    try {
      const path = transcriptPath(sessionID)
      if (!path || statSync(path).size >= MAX_TRANSCRIPT_BYTES) return
      appendFileSync(path, `${JSON.stringify(value)}\n`, { encoding: "utf8" })
    } catch {
      // Transcript evidence improves advisory gates; it must not break the host.
    }
  }

  // OpenCode 2 passes each call's session directory; 1.x passes none.
  function callDirectory(value: unknown) {
    return typeof value === "string" && value ? resolve(value) : directory
  }

  function payload(sessionID: string, extra: Record<string, unknown> = {}, cwd = directory) {
    const currentTranscript = transcriptPath(sessionID)
    const parent = parentSessions.get(sessionID)
    return {
      session_id: sessionID,
      cwd,
      transcript_path: parent ? transcriptPath(parent) : currentTranscript,
      ...(parent ? { agent_id: sessionID, agent_transcript_path: currentTranscript } : {}),
      ...extra,
    }
  }

  function prependTaskContext(args: Record<string, unknown>, values: string[]) {
    const contextText = values.filter(Boolean).join("\n\n")
    if (!contextText) return
    const original = typeof args.prompt === "string" ? args.prompt : ""
    args.prompt = `${contextText}\n\n${original}`.trim()
  }

  function isRepoTestScriptName(name: string) {
    return name.startsWith("test_") || name.endsWith(".test.sh")
  }

  function isSingleLinkRegularRepoTest(dir: string, name: string) {
    if (!isRepoTestScriptName(name)) return false
    try {
      const st = lstatSync(join(dir, name))
      return st.isFile() && !st.isSymbolicLink() && st.nlink === 1
    } catch {
      return false
    }
  }

  function sameSkillDirectory(loaded: string, active: string) {
    if (loaded === realpathSync(active)) return true
    const pending: Array<[string, string, string]> = [[loaded, active, ""]]
    while (pending.length) {
      const [copy, owner, relDir] = pending.pop()!
      const copyStat = lstatSync(copy), ownerStat = lstatSync(owner)
      if (copyStat.isSymbolicLink() || ownerStat.isSymbolicLink()) return false
      if (copyStat.isDirectory() && ownerStat.isDirectory()) {
        const rawCopyNames = readdirSync(copy).sort(), rawOwnerNames = readdirSync(owner).sort()
        const copySet = new Set(rawCopyNames), ownerSet = new Set(rawOwnerNames)
        // Bundled npm skills omit repo-only skill test scripts (`scripts/test_*`,
        // `scripts/*.test.sh`), while a git source checkout retains them. Skip
        // single-link regular repo-test files ONLY when absent from the peer side;
        // when present on both sides, still compare stat and bytes so tampered
        // shared test scripts are rejected.
        const copyNames = relDir === "scripts"
          ? rawCopyNames.filter((name) => ownerSet.has(name) || !isSingleLinkRegularRepoTest(copy, name))
          : rawCopyNames
        const ownerNames = relDir === "scripts"
          ? rawOwnerNames.filter((name) => copySet.has(name) || !isSingleLinkRegularRepoTest(owner, name))
          : rawOwnerNames
        if (copyNames.length !== ownerNames.length || copyNames.some((name, index) => name !== ownerNames[index])) return false
        for (const name of ownerNames) pending.push([join(copy, name), join(owner, name), relDir ? `${relDir}/${name}` : name])
      } else if (!copyStat.isFile() || !ownerStat.isFile() || copyStat.size !== ownerStat.size || !readFileSync(copy).equals(readFileSync(owner))) return false
    }
    return true
  }

  function completedSkill(name: string | undefined, metadata: unknown) {
    if (!name || !hooksRoot || !metadata || typeof metadata !== "object") return null
    const result = metadata as { name?: unknown; dir?: unknown }
    if (result.name !== name || typeof result.dir !== "string") return null
    // The native tool reports the loaded source directory. A same-named skill
    // elsewhere must never be promoted to a CCL owner by its caller's argument.
    try {
      const loaded = realpathSync(result.dir)
      const entry = join(loaded, "SKILL.md")
      if (!lstatSync(entry).isFile() || lstatSync(entry).isSymbolicLink()) return null
      const content = readFileSync(entry, "utf8")
      if (!content.startsWith(`---\nname: ${name}\n`)) return null
      const activeRoot = existsSync(join(hooksRoot, "skills")) ? hooksRoot : resolve(hooksRoot, "../..")
      // Bind the full skill to the running runtime: progressive disclosure loads
      // references/scripts relative to this directory. Active source/project edits
      // remain valid; inactive copies must match current files, without a stale cache.
      const activeSkill = join(activeRoot, "skills", name)
      const activeEntry = join(activeSkill, "SKILL.md")
      if (!existsSync(activeEntry) || !lstatSync(activeEntry).isFile() || lstatSync(activeEntry).isSymbolicLink() || !sameSkillDirectory(loaded, activeSkill)) return null
      const nativeRoots = [activeRoot, join(HOST_HOME, ".config/opencode"), join(directory, ".opencode"), join(context.worktree ?? directory, ".opencode")]
      for (const root of nativeRoots) {
        const expected = join(root, "skills", name)
        if (existsSync(expected) && realpathSync(expected) === loaded && (root === activeRoot || existsSync(join(root, "ccl-skills/runtime/hooks/hooks.json")))) return `ccl-skills:${name}`
      }
      // Explicit skills.paths can select a CCL source checkout while a global
      // adapter supplies the runtime. Require both its layout and the active bytes.
      const sourceRoot = resolve(loaded, "../..")
      const manifestPath = join(sourceRoot, ".claude-plugin/plugin.json")
      if (loaded === join(sourceRoot, "skills", name) && existsSync(manifestPath)) {
        const manifest = JSON.parse(readFileSync(manifestPath, "utf8"))
        if (manifest?.name === "ccl-skills" && manifest?.skills === "./skills/") return `ccl-skills:${name}`
      }
      // The source installer also supports ~/.agents/skills. Require its existing
      // receipt and the current native skill's bytes, not just a same-named file.
      const compatibility = join(HOST_HOME, ".agents/skills", name)
      const native = join(HOST_HOME, ".config/opencode/skills", name, "SKILL.md")
      const receipt = join(HOST_HOME, ".config/opencode/ccl-skills/install-manifest.json")
      if (existsSync(compatibility) && realpathSync(compatibility) === loaded && existsSync(receipt) && existsSync(native)) {
        const manifest = JSON.parse(readFileSync(receipt, "utf8"))
        if (manifest?.installer === "scripts/install-opencode.sh" && manifest?.install_mode === "global" && readFileSync(native, "utf8") === content) return `ccl-skills:${name}`
      }
      return null
    } catch {
      return null
    }
  }

  async function resumeForStop(sessionID: string, reasons: string[]) {
    if (!reasons.length) return
    const request = {
      path: { id: sessionID },
      body: {
        parts: [{ type: "text", text: `${STOP_BACKSTOP_MARKER}\n${reasons.join("\n\n")}` }],
      },
    }
    const session = context.client?.session
    if (session?.promptAsync) await session.promptAsync(request)
    else if (session?.prompt) await session.prompt(request)
  }

  return {
    "experimental.chat.system.transform": async (input: { sessionID?: string; directory?: string }, output: { system: string[] }) => {
      const cwd = callDirectory(input.directory)
      const hasBootstrap = output.system.some((entry) => entry.includes(BOOTSTRAP_DEDUPE_MARKER))
      if (!hasBootstrap) {
        const sessionID = input.sessionID ?? `pid-${process.ppid}`
        const result = runHook(hooksRoot, "session-start.sh", payload(sessionID, { source: "startup" }, cwd), cwd, 5_000)
        const hookContext = additionalContext(result)
        const bootstrap = hookContext || readBootstrap()
        if (bootstrap) output.system.push(`\n# CCL Skills Bootstrap\n\n${bootstrap}`)
      }

      // A source-configured bootstrap must not suppress task-entry delivery.
      // The renderer is stateless and never receives user prompt contents.
      if (!output.system.some((entry) => entry.includes(TASK_ENTRY_MARKER))) {
        const entry = additionalContext(runHook(hooksRoot, "task-entry.sh", {}, cwd, 5_000))
        if (entry) output.system.push(entry)
      }

      try {
        const reminder = updateReminder()
        if (reminder && !output.system.some((entry) => entry.includes(UPDATE_REMINDER_MARKER))) output.system.push(reminder)
      } catch {
        // Reminder failures must never break OpenCode startup.
      }
    },

    "chat.message": async (input: { sessionID: string; directory?: string }, output: { message?: { role?: string }; parts?: unknown[] }) => {
      const cwd = callDirectory(input.directory)
      // The agent writes a subagent's prompt and this plugin writes Stop continuations:
      // nothing in them can be quoted as the user's words.
      const prompt = promptText(output.parts)
      const session = context.client?.session
      if (!parentSessions.has(input.sessionID) && session?.get) {
        // A session resumed after a restart was created before this plugin listened: ask once.
        const found = await session.get({ path: { id: input.sessionID } }).catch(() => undefined)
        const info = (found as { data?: { parentID?: unknown } } | undefined)?.data
        if (info) parentSessions.set(input.sessionID, typeof info.parentID === "string" ? info.parentID : "")
      }
      const topLevel = session?.get ? parentSessions.get(input.sessionID) === "" : !parentSessions.get(input.sessionID)
      const text = !topLevel || prompt.startsWith(STOP_BACKSTOP_MARKER) ? "" : prompt
      // The runtime only needs structural tool/skill evidence. Do not persist a
      // second copy of user prompt contents in the temporary bridge transcript.
      appendTranscript(input.sessionID, { type: "user", message: { content: [{ type: "text", text: "" }] } })
      runHook(hooksRoot, "merge-authorization-prompt.sh", payload(input.sessionID, { prompt: text }, cwd), cwd, 5_000)
    },

    "tool.execute.before": async (
      input: { tool: string; sessionID?: string; callID?: string; directory?: string },
      output: { args?: Record<string, unknown> },
    ) => {
      const tool = input.tool.toLowerCase()
      const sessionID = input.sessionID ?? `pid-${process.ppid}`
      const explicitCallID = normalizeCallID(input.callID)
      const callID = explicitCallID ?? `call-seq-${++syntheticCallSeq}`
      const args = output.args ?? {}
      output.args = args
      const cwd = callDirectory(input.directory)
      const targets = editPaths(tool, args, cwd, homePaths)
      const toolName = claudeToolName(tool)
      const validSkillName = tool === "skill" ? normalizeSkillName(args.name) : undefined
      if (!explicitCallID) enqueueSyntheticCall(sessionID, tool, callID, validSkillName)
      if (validSkillName) setBoundedPendingSkill(sessionID, callID, validSkillName)

      let afterNotes: string[] = []
      try {
        // Only hazard cards from an edit's owner-dispatch advisory reach the model; other edit
        // advisories stay unsurfaced as before. Cards are claimed when emitted (at most once).
        const hazardCards: string[] = []
        for (const filePath of targets) {
          const hookPayload = payload(sessionID, { hook_event_name: "PreToolUse", tool_name: "Edit", tool_input: { ...args, file_path: filePath } }, cwd)
          let dispatch: HookRun
          try {
            const reason = blockReason(filePath)
            if (reason) {
              throw new Error(
                [
                  "ccl-skills worktree guard blocked this edit.",
                  `Target file: ${filePath}`,
                  reason,
                  "Create a feature worktree first (git worktree add -b <branch> <path>), then retry the edit there.",
                ].join("\n"),
              )
            }
            enforce(runHook(hooksRoot, "guard-edit-isolation.sh", hookPayload, cwd, 10_000), "ccl-skills edit-isolation guard")
            dispatch = runHook(hooksRoot, "owner-dispatch-guard.sh", hookPayload, cwd, 10_000)
            enforce(dispatch, "ccl-skills owner-dispatch guard")
          } catch (error) {
            // An earlier file of this patch already claimed its cards; a retry cannot show them again.
            if (error instanceof Error && hazardCards.length) error.message += `\n\n${boundedHazardCards(hazardCards)}`
            throw error
          }
          hazardCards.push(...hazardCardBlocks(additionalContext(dispatch)))
        }
        if (hazardCards.length) setPendingHazardCards(sessionID, callID, boundedHazardCards(hazardCards))

        if (tool === "bash") {
          // Guards judge the directory the command runs in.
          const commandCwd = commandDirectory(args, cwd, homePaths)
          const hookCwd = existingDirectory(commandCwd, cwd)
          // cwd already holds the workdir; a hook must not apply it again or
          // read another directory from the arguments.
          const { workdir: _workdir, cwd: _cwd, Cwd: _Cwd, ...commandInput } = args
          const hookPayload = payload(sessionID, { hook_event_name: "PreToolUse", tool_name: "Bash", tool_input: commandInput }, commandCwd)
          const dispatch = runHook(hooksRoot, "owner-dispatch-guard.sh", hookPayload, hookCwd, 10_000)
          enforce(dispatch, "ccl-skills owner-dispatch guard")
          // The question about an untested step also comes with a source write from the shell.
          afterNotes = additionalContext(dispatch).split("\n").filter((line) => BRIEF_CHECK_LINE.test(line))
          const merge = runHook(hooksRoot, "guard-merge-authorization.sh", hookPayload, hookCwd, 10_000)
          if (merge.status !== "ok" && potentialLandingCommand(args.command)) {
            throw new Error(`ccl-skills merge authorization blocked this operation.\n${merge.message ?? "OpenCode hook runtime unavailable."}`)
          }
          enforce(merge, "ccl-skills merge authorization")
          // Fails open like the script itself: a guard that cannot run must not block Bash.
          // Mirrors hooks/guard-broad-local-test.sh under Claude Code, where a failed hook allows.
          const scope = runHook(hooksRoot, "guard-broad-local-test.sh", hookPayload, hookCwd, 10_000)
          if (scope.status === "ok") enforce(scope, "ccl-skills broad local test guard")
          // Advisory only: it never blocks, so its context is appended rather than
          // enforced. Mirrors hooks/remind-unverified-cli-flag.sh under Claude Code.
          const flagNote = additionalContext(runHook(hooksRoot, "remind-unverified-cli-flag.sh", hookPayload, hookCwd, 10_000))
          if (flagNote) prependTaskContext(args, [flagNote])
          // Advisory only, like the flag note. Mirrors hooks/remind-untracked-background.sh.
          const detachNote = additionalContext(runHook(hooksRoot, "remind-untracked-background.sh", hookPayload, hookCwd, 10_000))
          if (detachNote) prependTaskContext(args, [detachNote])
          // Advisory only. Mirrors hooks/remind-review-covers-head.sh.
          const coverNote = additionalContext(runHook(hooksRoot, "remind-review-covers-head.sh", hookPayload, hookCwd, 10_000))
          if (coverNote) prependTaskContext(args, [coverNote])
          if (typeof args.command === "string" && /[|;]/.test(args.command)) {
            const note = additionalContext(runHook(hooksRoot, "remind-test-pipeline.sh", hookPayload, hookCwd, 5_000))
            if (note) afterNotes.push(note)
          }
          if (afterNotes.length) setPendingHazardCards(sessionID, callID, afterNotes.join("\n\n"))
        }

        if (tool === "task" || tool === "agent") {
          const hookPayload = payload(sessionID, { hook_event_name: "PreToolUse", tool_name: toolName, tool_input: args }, cwd)
          const delegation = runHook(hooksRoot, "guard-delegation-owner.sh", hookPayload, cwd, 10_000)
          const delegationReason = permission(delegation).reason ?? ""
          enforce(delegation, "ccl-skills delegation-owner guard")
          const subagent = runHook(hooksRoot, "subagent-start.sh", hookPayload, cwd, 5_000)
          enforce(subagent, "ccl-skills subagent-context hook")
          prependTaskContext(args, [delegationReason, additionalContext(subagent)])
        }

        if (tool === "question") {
          // Mirrors hooks/guard-question-context.sh under Claude Code, where a failed hook allows.
          const hookPayload = payload(sessionID, { hook_event_name: "PreToolUse", tool_name: "question", tool_input: args }, cwd)
          const asked = runHook(hooksRoot, "guard-question-context.sh", hookPayload, cwd, 5_000)
          if (asked.status === "ok") enforce(asked, "ccl-skills popup question check")
        }
      } catch (error) {
        if (!explicitCallID) rollbackSyntheticCall(sessionID, tool, callID)
        else deletePendingSkill(sessionID, callID)
        // A later guard refused the command: the hook will not ask the question again.
        if (error instanceof Error && afterNotes.length) error.message += `\n\n${afterNotes.join("\n\n")}`
        throw error
      }

      if (targets.length) {
        targets.forEach((filePath, index) => appendTranscript(sessionID, {
          type: "assistant",
          message: { content: [{ type: "tool_use", id: targets.length === 1 ? callID : `${callID}-${index}`, name: "Edit", input: { file_path: filePath } }] },
        }))
      } else if (tool !== "skill") {
        // A pending native Skill is held in pendingSkills, not represented as a
        // malformed Claude Skill request. Emit its paired evidence only after
        // the native completion proves the loaded source belongs to CCL.
        appendTranscript(sessionID, {
          type: "assistant",
          message: { content: [{ type: "tool_use", id: callID, name: toolName, input: {} }] },
        })
      }
    },

    "tool.execute.after": async (
      // OpenCode 2 adds the session directory, the shell exit code, and
      // final: false while a shell command still runs in the background.
      input: { tool: string; sessionID?: string; callID?: string; args?: Record<string, unknown>; directory?: string; exitCode?: number; interrupted?: boolean; final?: boolean },
      output: { title?: string; output?: string; metadata?: unknown },
    ) => {
      const tool = input.tool.toLowerCase()
      const sessionID = input.sessionID ?? `pid-${process.ppid}`
      const rawSkillHint = tool === "skill"
        ? (input.args !== undefined && "name" in input.args
          ? input.args.name
          : (output.metadata as { name?: unknown } | undefined)?.name)
        : undefined
      const skillHint = tool === "skill" ? normalizeSkillName(rawSkillHint) : undefined
      const callID = normalizeCallID(input.callID) ?? dequeueSyntheticCall(sessionID, tool, skillHint) ?? "unknown-call"
      if (tool === "skill") {
        const owner = completedSkill(takePendingSkill(sessionID, callID), output.metadata)
        if (owner) appendTranscript(sessionID, {
          type: "assistant",
          message: { content: [{ type: "tool_use", id: callID, name: "Skill", input: { skill: owner } }] },
        })
      }
      appendTranscript(sessionID, {
        type: "user",
        message: { content: [{ type: "tool_result", tool_use_id: callID, content: "" }] },
      })
      const cards = takePendingHazardCards(sessionID, callID)
      if (cards) output.output = [typeof output.output === "string" ? output.output : "", cards].filter(Boolean).join("\n\n")
      if (tool === "question") {
        // The answers come as one list of labels per question, in question order.
        const questions = Array.isArray(input.args?.questions) ? input.args.questions : []
        const given = (output.metadata as { answers?: unknown } | null | undefined)?.answers
        const answers = Array.isArray(given) ? given : []
        const cwd = callDirectory(input.directory)
        runHook(hooksRoot, "merge-authorization-prompt.sh", payload(sessionID, {
          hook_event_name: "PostToolUse", tool_name: "question", tool_input: { questions }, tool_response: { answers },
        }, cwd), cwd, 5_000)
        return
      }
      if (tool !== "bash" || input.final === false) return
      const commandCwd = commandDirectory(input.args ?? {}, callDirectory(input.directory), homePaths)
      const { workdir: _workdir, cwd: _cwd, Cwd: _Cwd, ...commandInput } = input.args ?? {}
      const run = runHook(hooksRoot, "remind-post-merge-cleanup.sh", payload(sessionID, {
        tool_name: "Bash",
        tool_input: commandInput,
        tool_response: {
          output: output.output ?? "",
          metadata: output.metadata ?? {},
          ...(typeof input.exitCode === "number" ? { exitCode: input.exitCode } : {}),
          ...(input.interrupted ? { interrupted: true } : {}),
        },
      }, commandCwd), existingDirectory(commandCwd, callDirectory(input.directory)), 10_000)
      const reminder = additionalContext(run)
      // Mirrors the PostToolUse binding of hooks/guard-broad-local-test.sh: a note
      // after an unselected whole test lane on what to rerun next.
      const lane = runHook(hooksRoot, "guard-broad-local-test.sh", payload(sessionID, {
        hook_event_name: "PostToolUse", tool_name: "Bash", tool_input: commandInput,
        tool_response: { ...(input.interrupted ? { interrupted: true } : {}) },
      }, commandCwd), existingDirectory(commandCwd, callDirectory(input.directory)), 10_000)
      const laneNote = additionalContext(lane)
      const notes = [reminder, laneNote].filter(Boolean)
      if (notes.length) output.output = [output.output ?? "", ...notes].filter(Boolean).join("\n\n")
    },

    event: async (input: { event?: { type?: string; properties?: Record<string, unknown> } }) => {
      const event = input.event
      if (!event?.type) return
      const properties = event.properties ?? {}
      if (event.type === "session.created") {
        const info = properties.info as { id?: string; parentID?: string } | undefined
        if (info?.id && info.parentID) parentSessions.set(info.id, info.parentID)
        return
      }
      const sessionID = typeof properties.sessionID === "string"
        ? properties.sessionID
        : typeof (properties.info as { id?: unknown } | undefined)?.id === "string"
          ? (properties.info as { id: string }).id
          : ""
      if (!sessionID) return
      const cwd = callDirectory(properties.directory)
      if (event.type === "session.compacted" && (typeof properties.sessionID !== "string" || !properties.sessionID)) return
      if (event.type === "session.deleted" || event.type === "session.compacted" || event.type === "session.idle" || (properties.status as { type?: string } | undefined)?.type === "idle") {
        clearSessionPending(sessionID)
      }
      if (event.type === "session.compacted") {
        // OpenCode emits this only after successful compaction, with sessionID.
        // Preserve actor identity: the shared hook selects agent_transcript_path
        // for children, so a child's reset cannot invalidate its parent's reads.
        // PreCompact here snapshots the bridge's completed-event boundary; it is
        // not a claim that OpenCode emitted a native pre-compaction callback.
        runHook(hooksRoot, "skill-context-compact.sh", payload(sessionID, { hook_event_name: "PreCompact" }, cwd), cwd, 5_000)
        appendTranscript(sessionID, { type: "system", subtype: "compact_boundary" })
        runHook(hooksRoot, "skill-context-compact.sh", payload(sessionID, { hook_event_name: "PostCompact" }, cwd), cwd, 5_000)
        return
      }
      if (event.type === "session.deleted") {
        const path = transcriptPath(sessionID)
        if (path) rmSync(path, { force: true })
        parentSessions.delete(sessionID)
        return
      }
      const status = properties.status as { type?: string } | undefined
      const isIdle = event.type === "session.idle" || (event.type === "session.status" && status?.type === "idle")
      if (!isIdle || idleInFlight.has(sessionID)) return
      idleInFlight.add(sessionID)
      try {
        // Legacy events have no reply. Never infer one from the metadata transcript.
        const final = typeof properties.idleReply === "string" ? properties.idleReply : null
        const stopPayload = payload(sessionID, {
          hook_event_name: "Stop", stop_hook_active: false, last_assistant_message: final,
          // The next-step check asks at most once for each prompt, so it skips a stop without this ID.
          ...(typeof properties.turnID === "string" ? { turn_id: properties.turnID } : {}),
        }, cwd)
        if (!final && "idleReply" in properties) {
          appendTranscript(sessionID, { type: "handoff_unverified", reason: "final_reply_unavailable" })
          console.warn("ccl-skills: delivery handoff unverified (final reply unavailable)")
        }
        const results = [
          runHook(hooksRoot, "owner-dispatch-stop.sh", stopPayload, cwd, 10_000),
          runHook(hooksRoot, "skill-extraction-gate-stop.sh", stopPayload, cwd, 15_000),
          runHook(hooksRoot, "proposed-next-stop.sh", stopPayload, cwd, 5_000),
          runHook(hooksRoot, "headless-background-stop.sh", stopPayload, cwd, 5_000),
        ]
        const reasons = results
          .filter((result) => result.output?.decision === "block" && typeof result.output.reason === "string")
          .map((result) => result.output?.reason as string)
        await resumeForStop(sessionID, reasons)
      } finally {
        idleInFlight.delete(sessionID)
      }
    },

    dispose: async () => {
      pendingBySession.clear()
      if (stateRoot) rmSync(stateRoot, { recursive: true, force: true })
      stateRoot = null
    },
  }
}

// OpenCode 2 entry point. OpenCode 2.4 loads `default` (`id` plus `setup`);
// OpenCode 1.4+ loads `default.server`. `setup` translates each OpenCode 2
// callback into the 1.x hook object above, so both hosts run one set of
// guards. Observed 2.4 shapes: specs/opencode-2-plugin/plan.md.

type V2TextPart = { type?: string; text?: string }
type V2Session = { location?: { directory?: unknown }; subpath?: unknown; parentID?: unknown }
type V2ToolCall = {
  tool: string
  info?: unknown
  messageID?: string
  sessionID: string
  id?: string
  input?: unknown
  status?: string
  result?: { output?: unknown; content?: unknown; metadata?: unknown }
}
type V2Registration = { dispose?: () => Promise<void> | void }
type V2Context = {
  location?: { directory?: string }
  session: {
    hook: (name: string, callback: (input: never) => Promise<void> | void) => Promise<V2Registration>
    get: (input: { sessionID: string }) => Promise<V2Session>
    context?: (input: { sessionID: string }) => Promise<unknown>
    synthetic: (input: { sessionID: string; text: string }) => Promise<unknown>
  }
  tool: { hook: (name: string, callback: (input: never) => Promise<void> | void) => Promise<V2Registration> }
  event: { subscribe: (input?: { types?: string[] }) => AsyncIterable<{ type?: string; data?: Record<string, unknown> }> }
}

// OpenCode 2 tool names, as the 1.x hook object knows them.
const V1_TOOL_NAMES: Record<string, string> = { shell: "bash", patch: "apply_patch", subagent: "task" }
const MAX_TRACKED_SESSIONS = 1024
const MAX_PENDING_NOTES = 64
// For each prompt, so that the stop checks can never keep a session going.
const MAX_STOP_REMINDERS = 4

function plainObject(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : {}
}

// OpenCode resolves an aliased tool name to the native tool before this hook
// runs and passes it as `info`; judge the call by that tool.
function v2ToolName(call: V2ToolCall) {
  const id = plainObject(call.info).id
  return (typeof id === "string" && id ? id : call.tool).toLowerCase()
}

function setBoundedEntry<T>(map: Map<string, T>, key: string, value: T, limit: number) {
  map.delete(key)
  while (map.size >= limit) {
    const oldest = map.keys().next().value
    if (oldest === undefined) break
    map.delete(oldest)
  }
  map.set(key, value)
}

function partsText(content: unknown) {
  if (!Array.isArray(content)) return ""
  return content
    .filter((part): part is { text: string } => typeof (part as V2TextPart | null)?.text === "string")
    .map((part) => part.text)
    .join("\n")
}

// Never search backwards past an idle, tool or new user message for an older answer.
async function idleReply(session: V2Context["session"], sessionID: string) {
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    const messages = await Promise.race([
      session.context?.({ sessionID }),
      new Promise<null>(resolve => { timer = setTimeout(() => resolve(null), 1500) }),
    ])
    if (!Array.isArray(messages)) return null
    const last = plainObject(messages[messages.length - 1])
    if (last.type !== "assistant" || last.finish !== "stop" || !Array.isArray(last.content)) return null
    const text = partsText(last.content.filter(part => plainObject(part).type === "text"))
    const tail = text.slice(-65536).replace(/^[\uDC00-\uDFFF]/, "")
    return tail.trim() ? tail : null
  } catch {
    return null
  } finally {
    clearTimeout(timer)
  }
}

async function setup(context: V2Context) {
  // The reminders that each session got since its last prompt. One reminder must
  // not swallow another: most stop checks speak only once in a session.
  const resumed = new Map<string, string[]>()
  // The last prompt of each session, one object for each prompt. It gets an ID if
  // the user wrote it in a top-level session. The ID is random, so that a
  // restarted plugin does not repeat an ID the check has seen.
  const turns = new Map<string, { id?: string }>()
  const base = resolve(context.location?.directory ?? process.cwd())
  const hooks = await CclSkills({
    directory: base,
    worktree: base,
    expandHomePaths: true,
    client: {
      session: {
        // A stop-hook block reason continues the same execution, as Claude Code's Stop hook does.
        promptAsync: async (request: unknown) => {
          const { path, body } = request as { path?: { id?: string }; body?: { parts?: unknown } }
          const text = partsText(body?.parts)
          if (!path?.id || !text) return
          const sent = resumed.get(path.id) ?? []
          if (sent.includes(text) || sent.length >= MAX_STOP_REMINDERS) return
          setBoundedEntry(resumed, path.id, [...sent, text], MAX_TRACKED_SESSIONS)
          await context.session.synthetic({ sessionID: path.id, text })
        },
      },
    },
  })
  // Sessions this instance has served, with their directory and parent.
  const sessions = new Map<string, { directory: string; parentID?: string }>()
  const notes = new Map<string, string>()

  async function lookup(sessionID: string) {
    const info = await context.session.get({ sessionID })
    const root = info?.location?.directory
    if (typeof root !== "string" || !root) throw new Error(`ccl-skills could not read OpenCode session ${sessionID}.`)
    // `location.directory` is the session's directory; `subpath` is only that
    // directory relative to the project.
    const directory = resolve(root)
    const parentID = typeof info.parentID === "string" && info.parentID ? info.parentID : undefined
    if (!sessions.has(sessionID) && parentID) {
      await hooks.event({ event: { type: "session.created", properties: { info: { id: sessionID, parentID } } } })
    }
    const entry = { directory, parentID }
    setBoundedEntry(sessions, sessionID, entry, MAX_TRACKED_SESSIONS)
    return entry
  }

  function noteKey(call: V2ToolCall) {
    return `${call.sessionID}\u0000${call.id ?? ""}`
  }

  const registrations: V2Registration[] = []

  registrations.push(await context.session.hook("context", async (input: { sessionID: string; system?: unknown }) => {
    try {
      if (!Array.isArray(input.system)) return
      const { directory } = await lookup(input.sessionID)
      const texts = input.system.map((part) => typeof (part as V2TextPart | null)?.text === "string" ? (part as { text: string }).text : "")
      const output = { system: [...texts] }
      await hooks["experimental.chat.system.transform"]({ sessionID: input.sessionID, directory }, output)
      for (const text of output.system.slice(texts.length)) input.system.push({ type: "text", text })
    } catch {
      // The bootstrap is guidance; failing to add it must not stop the request.
    }
  }))

  async function promptHook(sessionID: string, directory: string, text: string) {
    try {
      await hooks["chat.message"]({ sessionID, directory }, { message: { role: "user" }, parts: [{ type: "text", text }] })
    } catch {
      // A prompt that was not recorded cannot be quoted, so a failure grants nothing.
    }
  }

  // Runs when a prompt is submitted, while OpenCode prepares it and before it
  // is admitted, so a sentence or a stop applies before the next tool call,
  // as Claude Code's UserPromptSubmit does. Only a top-level session's own
  // prompt is the user's words: children, automations and goals receive model-
  // or schedule-written text, which is withheld from the merge grant timeline.
  registrations.push(await context.session.hook("prompt", async (input: { sessionID: string; prompt?: { text?: unknown }; metadata?: unknown }) => {
    const turn: { id?: string } = {}
    resumed.delete(input.sessionID)
    setBoundedEntry(turns, input.sessionID, turn, MAX_TRACKED_SESSIONS)
    let directory = base, trusted = false
    try {
      const session = await lookup(input.sessionID)
      directory = session.directory
      trusted = !session.parentID && !Object.keys(plainObject(input.metadata)).length
      if (trusted) turn.id = randomUUID()
    } catch {
      // An unreadable session is untrusted.
    }
    const text = trusted && typeof input.prompt?.text === "string" ? input.prompt.text : ""
    await promptHook(input.sessionID, directory, text)
  }))

  registrations.push(await context.tool.hook("execute.before", async (call: V2ToolCall) => {
    // Fail closed: a call whose session or target cannot be read does not run.
    const { directory } = await lookup(call.sessionID)
    const name = v2ToolName(call)
    const tool = V1_TOOL_NAMES[name] ?? name
    const original = plainObject(call.input)
    const args: Record<string, unknown> = { ...original }
    if (name === "skill" && args.name === undefined) args.name = args.id
    if (tool === "edit" || tool === "write") {
      // OpenCode 2 writes to `path`; judge that field alone.
      delete args.filePath
      delete args.file_path
    }
    // A code automation's run carries messageID msg_aut_<id>_<run>. Nobody
    // prompted it, so it may not use the session's merge grant, and it runs in
    // the directory saved with the automation, which the plugin cannot see.
    if (typeof call.messageID === "string" && call.messageID.startsWith("msg_aut_")) {
      if (tool === "bash") refuseScheduledCommand(args.command)
      if (tool === "bash" && scheduledLandingCommand(args.command)) {
        throw new Error("ccl-skills does not let an automation push or merge: a scheduled run has no merge grant.")
      }
      const relative = (path: string) => !isAbsolute(path) && path !== "~" && !path.startsWith("~/")
      const targets = tool === "edit" || tool === "write"
        ? [args.path]
        : tool === "apply_patch" ? patchTargets(args.patchText) : []
      if (targets.some((path) => typeof path === "string" && relative(path))) {
        throw new Error(`ccl-skills needs an absolute path for a file change made by an automation; this ${call.tool} call was not run.`)
      }
    }
    if ((tool === "edit" || tool === "write" || tool === "apply_patch") && !editPaths(tool, args, directory, true).length) {
      throw new Error(`ccl-skills could not read the target of this ${call.tool} call, so it was not run.`)
    }
    if (name === "automation_create") {
      // A scheduled run skips the shell and subagent tools, so check it now.
      const action = plainObject(original.action)
      if (action.type === "shell") refuseScheduledCommand(action.command)
      if (action.type === "shell" && scheduledLandingCommand(action.command)) {
        throw new Error("ccl-skills does not let an automation push or merge: a scheduled command runs without a merge grant. Run it in the session after the user authorizes it.")
      }
      if (action.type === "prompt" && plainObject(action.to).subagent) {
        await hooks["tool.execute.before"](
          { tool: "task", sessionID: call.sessionID, callID: `${call.id ?? "automation"}:subagent`, directory },
          { args: { description: "scheduled subagent", prompt: typeof action.prompt === "string" ? action.prompt : "" } },
        )
      }
    }
    const output = { args }
    await hooks["tool.execute.before"]({ tool, sessionID: call.sessionID, callID: call.id, directory }, output)
    // Shell advisories land in a field the OpenCode 2 shell does not take;
    // deliver them with the call's result instead.
    if (tool === "bash" && !("prompt" in original) && typeof output.args.prompt === "string" && output.args.prompt) {
      setBoundedEntry(notes, noteKey(call), output.args.prompt, MAX_PENDING_NOTES)
    }
    // Write back only fields the tool already takes.
    const next = { ...original }
    let changed = false
    for (const key of Object.keys(original)) {
      if (output.args[key] !== original[key]) {
        next[key] = output.args[key]
        changed = true
      }
    }
    if (changed) call.input = next
  }))

  registrations.push(await context.tool.hook("execute.after", async (call: V2ToolCall) => {
    const note = notes.get(noteKey(call))
    notes.delete(noteKey(call))
    if (call.status !== "completed" || !call.result) return
    try {
      const result = call.result
      const name = v2ToolName(call)
      const tool = V1_TOOL_NAMES[name] ?? name
      const structured = plainObject(result.output)
      const text = typeof result.output === "string" ? result.output : partsText(result.content)
      const args: Record<string, unknown> = { ...plainObject(call.input) }
      if (name === "skill" && args.name === undefined) args.name = args.id
      const metadata = name === "skill" ? { name: args.name, dir: structured.directory }
        : name === "question" ? { answers: structured.answers } : result.metadata
      const directory = sessions.get(call.sessionID)?.directory ?? (await lookup(call.sessionID)).directory
      const output = { output: text, metadata }
      await hooks["tool.execute.after"]({
        tool,
        sessionID: call.sessionID,
        callID: call.id,
        args,
        directory,
        ...(tool === "bash" && typeof structured.exitCode === "number" ? { exitCode: structured.exitCode } : {}),
        // A shell result with a shellID is still running in the background;
        // a final one with no exit code was stopped by a signal.
        ...(tool === "bash" && typeof structured.shellID === "string" && structured.shellID
          ? { final: false }
          : tool === "bash" && structured.exitCode === null ? { interrupted: true } : {}),
      }, output)
      const added = [note ?? ""]
      if (typeof output.output === "string" && output.output !== text) {
        added.push(output.output.startsWith(text) ? output.output.slice(text.length).trim() : output.output)
      }
      const extra = added.filter(Boolean).join("\n\n")
      if (extra) call.result = { ...result, content: [...(Array.isArray(result.content) ? result.content : []), { type: "text", text: extra }] }
    } catch {
      // After-call evidence is advisory; a missing record only keeps later gates closed.
    }
  }))

  // Runs before the session goes idle, not after an interrupt, a failure or
  // control-only work, like Claude Code's Stop hook.
  registrations.push(await context.session.hook("experimental.idle", async (input: { sessionID: string }) => {
    const turn = turns.get(input.sessionID)
    try {
      const { directory } = await lookup(input.sessionID)
      const reply = await idleReply(context.session, input.sessionID)
      // Meanwhile a new prompt came in, whose own stop is checked, or the session is gone.
      if (turns.get(input.sessionID) !== turn) return
      // The hook looks for the user's quoted words in the prompts, and the plugin
      // does not keep those. Without an ID, the next-step check skips this stop.
      // The line starts with `proposed-next:` or the label that the user prefers.
      const reserved = /^ {0,3}(?:[-*] )?(?:\*\*)?`?[^\s:：`][^:：`\n]{0,23}[:：](?:\*\*)?\s*blocked:\s*reserved\b/im.test(reply ?? "")
      await hooks.event({ event: { type: "session.idle", properties: {
        sessionID: input.sessionID, directory, idleReply: reply, turnID: reserved ? undefined : turn?.id,
      } } })
    } catch {
      // A stop backstop that cannot run must not keep the session from going idle.
    }
  }))

  // The event stream carries every location's sessions: act only on ours.
  const stream = context.event.subscribe({
    types: ["session.compaction.ended", "session.deleted"],
  })
  const iterator = stream[Symbol.asyncIterator]()
  void (async () => {
    try {
      for (;;) {
        const next = await iterator.next()
        if (next.done) return
        const event = next.value
        const sessionID = typeof event?.data?.sessionID === "string" ? event.data.sessionID : ""
        if (!sessionID) continue
        if (event.type === "session.compaction.ended") {
          // Compaction runs hooks in the session's directory: only for ours.
          const known = sessions.get(sessionID)
          if (known) await hooks.event({ event: { type: "session.compacted", properties: { sessionID, directory: known.directory } } })
        } else if (event.type === "session.deleted") {
          // Cleanup of a session this instance never served changes nothing.
          await hooks.event({ event: { type: "session.deleted", properties: { sessionID } } })
          sessions.delete(sessionID)
          resumed.delete(sessionID)
          turns.delete(sessionID)
        }
      }
    } catch {
      // Losing the stream only skips compaction resets and transcript cleanup.
    }
  })()

  // Lets the host smoke prove setup finished, not just that the file was found.
  const marker = process.env.CCL_SKILLS_SETUP_MARKER
  if (marker) {
    try {
      writeFileSync(marker, "ccl-skills setup complete\n")
    } catch {
      // The marker is diagnostic only.
    }
  }

  return async () => {
    await iterator.return?.()
    for (const registration of registrations) await registration.dispose?.()
    await hooks.dispose()
  }
}

export default { id: "ccl-skills", server: CclSkills, setup }
