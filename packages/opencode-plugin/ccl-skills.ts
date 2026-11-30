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
import { dirname, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { execFileSync, spawnSync } from "node:child_process"
import { createHash } from "node:crypto"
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
  "guard-broad-local-test.sh": "tool.execute.before:bash",
  "remind-unverified-cli-flag.sh": "tool.execute.before:bash",
  "remind-untracked-background.sh": "tool.execute.before:bash",
  "remind-review-covers-head.sh": "tool.execute.before:bash",
  "guard-delegation-owner.sh": "tool.execute.before:task/agent",
  "remind-post-merge-cleanup.sh": "tool.execute.after:bash",
  "merge-authorization-prompt.sh": "chat.message",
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

function runHook(
  root: string | null,
  script: keyof typeof OPENCODE_HOOK_BINDINGS,
  payload: object,
  cwd: string,
  timeout: number,
  extraArgs?: string[],
): HookRun {
  if (!root) return { status: "missing", message: "OpenCode hook runtime is not installed" }
  const path = join(root, "hooks", script)
  try {
    if (!existsSync(path) || !lstatSync(path).isFile() || lstatSync(path).isSymbolicLink()) {
      return { status: "missing", message: `${script} is missing from the OpenCode hook runtime` }
    }
    // A Claude Code entrypoint inherited from a parent process does not describe this OpenCode
    // session, so no hook here may act on it.
    const {
      CLAUDE_CODE_ENTRYPOINT: _inheritedEntrypoint,
      CCL_DEFER_HAZARD_COMMIT: _inheritedDefer,
      CCL_HAZARD_CLAIM_MODE: _inheritedClaimMode,
      ...inherited
    } = process.env
    const result = spawnSync("bash", [path, ...(extraArgs ?? [])], {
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

function extractHazardBlocks(text: string) {
  if (!text) return [] as Array<{ tag: string; card: string }>
  const out: Array<{ tag: string; card: string }> = []
  for (const raw of text.split("\n\n")) {
    const block = raw.trim()
    const match = block.match(/^\[ccl-hazard-card:([a-z0-9_]+)\]/)
    if (match) out.push({ tag: match[1], card: block })
  }
  return out
}

function extractHazardCards(text: string) {
  return extractHazardBlocks(text).map((item) => item.card).join("\n\n")
}

const BATCH_SNIPPET_KEYS = [
  "patchText",
  "patch",
  "diff",
  "content",
  "newString",
  "new_string",
  "oldString",
  "old_string",
  "edit_snippet",
] as const

function truncateUtf8Bytes(text: string, maxBytes: number) {
  if (maxBytes <= 0 || !text) return ""
  const sample = text.slice(0, maxBytes)
  const buf = Buffer.from(sample, "utf8")
  if (buf.length <= maxBytes) return sample
  let end = maxBytes
  while (end > 0 && (buf[end] & 0xc0) === 0x80) end--
  return buf.subarray(0, end).toString("utf8")
}

function boundedBatchEditInput(args: Record<string, unknown>, firstTarget: string) {
  const out: Record<string, unknown> = { file_path: firstTarget }
  let budget = 32 * 1024
  for (const key of BATCH_SNIPPET_KEYS) {
    if (budget <= 0) break
    const val = args[key]
    if (typeof val !== "string" || !val) continue
    const slice = truncateUtf8Bytes(val, budget)
    if (!slice) continue
    out[key] = slice
    budget = Math.max(0, budget - Buffer.byteLength(slice, "utf8"))
  }
  return out
}

function hazardHelperEnv(root: string | null) {
  if (!root) return null
  const disabled = (process.env.CCL_DISABLE_HAZARD_CARDS ?? "").trim().toLowerCase()
  if (disabled === "1" || disabled === "true" || disabled === "yes" || disabled === "on") return null
  const helper = join(root, "hooks", "skill-loading.py")
  const cardsHelper = join(root, "hooks", "hazard_cards.py")
  try {
    if (
      !existsSync(helper) || !lstatSync(helper).isFile() || lstatSync(helper).isSymbolicLink() ||
      !existsSync(cardsHelper) || !lstatSync(cardsHelper).isFile() || lstatSync(cardsHelper).isSymbolicLink()
    ) return null
  } catch {
    return null
  }
  const {
    CLAUDE_CODE_ENTRYPOINT: _inheritedEntrypoint,
    CLAUDECODE: _inheritedClaudeCode,
    CCL_DEFER_HAZARD_COMMIT: _inheritedDefer,
    CCL_HAZARD_CLAIM_MODE: _inheritedClaimMode,
    ...inherited
  } = process.env
  return { helper, env: { ...inherited, CLAUDE_PLUGIN_ROOT: root } }
}

type WireHazardEpoch = [string | null, string, string]

function isWireHazardEpoch(value: unknown): value is WireHazardEpoch {
  return (
    Array.isArray(value) &&
    value.length === 3 &&
    (value[0] === null || typeof value[0] === "string") &&
    typeof value[1] === "string" &&
    /^-?\d{1,40}$/.test(value[1]) &&
    typeof value[2] === "string" &&
    /^-?\d{1,40}$/.test(value[2])
  )
}

type BatchHazardScan = {
  basePayload: object
  epoch: WireHazardEpoch
  epochKey: string
  items: Array<{ tag: string; card: string }>
}

function scanMultiTargetHazardCards(
  root: string | null,
  basePayload: object,
  targets: string[],
  cwd: string,
): BatchHazardScan | undefined {
  if (!targets.length) return undefined
  const runtime = hazardHelperEnv(root)
  if (!runtime) return undefined
  try {
    const result = spawnSync("python3", [runtime.helper, "--scan-hazards-batch"], {
      cwd,
      encoding: "utf8",
      env: runtime.env,
      input: JSON.stringify({ base: basePayload, targets, scan_budget_sec: 2.5 }),
      maxBuffer: 256 * 1024,
      timeout: 5_000,
    })
    if (result.error || result.status !== 0) return undefined
    const stdout = result.stdout.trim()
    if (!stdout) return undefined
    const parsed = JSON.parse(stdout) as {
      epoch?: unknown
      items?: unknown
    }
    if (!isWireHazardEpoch(parsed?.epoch) || !Array.isArray(parsed?.items)) {
      return undefined
    }
    const items: Array<{ tag: string; card: string }> = []
    const seen = new Set<string>()
    for (const rawItem of parsed.items) {
      if (!rawItem || typeof rawItem !== "object") continue
      const rec = rawItem as { tag?: unknown; card?: unknown }
      if (typeof rec.tag !== "string" || !rec.tag || seen.has(rec.tag) || typeof rec.card !== "string") continue
      const cleanCard = extractHazardCards(rec.card)
      if (!cleanCard) continue
      seen.add(rec.tag)
      items.push({ tag: rec.tag, card: cleanCard })
    }
    if (!items.length) return undefined
    return {
      basePayload,
      epoch: parsed.epoch,
      epochKey: JSON.stringify(parsed.epoch),
      items,
    }
  } catch {
    return undefined
  }
}

function claimMultiTargetHazardCards(
  root: string | null,
  basePayload: object,
  tags: string[],
  epoch: WireHazardEpoch,
  cwd: string,
) {
  if (!tags.length || !isWireHazardEpoch(epoch)) return
  const runtime = hazardHelperEnv(root)
  if (!runtime) return
  try {
    spawnSync("python3", [runtime.helper, "--claim-hazards-tags"], {
      cwd,
      encoding: "utf8",
      env: runtime.env,
      input: JSON.stringify({ base: basePayload, tags, epoch }),
      maxBuffer: 256 * 1024,
      timeout: 5_000,
    })
  } catch {
    // Host output already accepted the card; host-side deduplication still guards this epoch.
  }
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

function patchPaths(patchText: unknown, directory: string) {
  if (typeof patchText !== "string") return []
  const paths: string[] = []
  for (const line of patchText.split("\n")) {
    const match = line.match(/^\*\*\* (?:Add|Update|Delete) File: (.+)$/) ?? line.match(/^\*\*\* Move to: (.+)$/)
    if (!match) continue
    paths.push(resolve(directory, match[1]))
  }
  return [...new Set(paths)]
}

function editPaths(tool: string, args: Record<string, unknown>, directory: string) {
  if (tool === "apply_patch") return patchPaths(args.patchText, directory)
  if (tool !== "edit" && tool !== "write") return []
  const value = args.filePath ?? args.file_path ?? args.path
  return typeof value === "string" && value ? [resolve(directory, value)] : []
}

function promptText(parts: unknown) {
  if (!Array.isArray(parts)) return ""
  return parts
    .filter((part): part is { type: string; text: string } => Boolean(part) && typeof part === "object" && (part as { type?: unknown }).type === "text" && typeof (part as { text?: unknown }).text === "string")
    .map((part) => part.text)
    .join("\n")
}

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

export const CclSkills = async (context: {
  directory?: string
  worktree?: string
  client?: {
    session?: {
      prompt?: (input: unknown) => Promise<unknown>
      promptAsync?: (input: unknown) => Promise<unknown>
    }
  }
} = {}) => {
  const directory = resolve(context.directory ?? context.worktree ?? process.cwd())
  const hooksRoot = runtimeRoot()
  const MAX_PENDING_CALLS = 64
  const MAX_PENDING_SESSIONS = 256
  let syntheticCallSeq = 0
  const parentSessions = new Map<string, string>()
  const idleInFlight = new Set<string>()
  type PendingEditEntry = {
    batchScan: BatchHazardScan
  }
  type SessionPending = {
    skills: Map<string, string>
    editNotes: Map<string, PendingEditEntry>
    syntheticQueues: Map<string, Array<{ callID: string; skillName?: string }>>
  }
  type SessionDeliveredHazards = {
    byEpoch: Map<string, Set<string>>
  }
  const MAX_TRACKED_EPOCHS = 16
  const pendingBySession = new Map<string, SessionPending>()
  const deliveredHazardsBySession = new Map<string, SessionDeliveredHazards>()
  let stateRoot: string | null = null

  function getOrCreateDeliveredHazards(sessionID: string): SessionDeliveredHazards {
    const existing = deliveredHazardsBySession.get(sessionID)
    if (existing) {
      deliveredHazardsBySession.delete(sessionID)
      deliveredHazardsBySession.set(sessionID, existing)
      return existing
    }
    while (deliveredHazardsBySession.size >= MAX_PENDING_SESSIONS) {
      const oldest = deliveredHazardsBySession.keys().next().value
      if (oldest === undefined) break
      deliveredHazardsBySession.delete(oldest)
    }
    const created: SessionDeliveredHazards = { byEpoch: new Map() }
    deliveredHazardsBySession.set(sessionID, created)
    return created
  }

  function getOrCreateEpochSet(delivered: SessionDeliveredHazards, epochKey: string): Set<string> {
    const existing = delivered.byEpoch.get(epochKey)
    if (existing) {
      delivered.byEpoch.delete(epochKey)
      delivered.byEpoch.set(epochKey, existing)
      return existing
    }
    while (delivered.byEpoch.size >= MAX_TRACKED_EPOCHS) {
      const oldest = delivered.byEpoch.keys().next().value
      if (oldest === undefined) break
      delivered.byEpoch.delete(oldest)
    }
    const created = new Set<string>()
    delivered.byEpoch.set(epochKey, created)
    return created
  }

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
    const created: SessionPending = { skills: new Map(), editNotes: new Map(), syntheticQueues: new Map() }
    pendingBySession.set(sessionID, created)
    return created
  }

  function pruneSessionPending(sessionID: string, state: SessionPending) {
    if (state.skills.size === 0 && state.editNotes.size === 0 && state.syntheticQueues.size === 0) {
      pendingBySession.delete(sessionID)
    }
  }

  function setBoundedPendingSkill(sessionID: string, callID: string, name: string) {
    const state = getOrCreateSessionPending(sessionID)
    if (state.skills.has(callID)) state.skills.delete(callID)
    while (state.skills.size >= MAX_PENDING_CALLS) {
      const oldest = state.skills.keys().next().value
      if (oldest === undefined) break
      state.skills.delete(oldest)
    }
    state.skills.set(callID, name)
  }

  function deletePendingSkill(sessionID: string, callID: string) {
    const state = pendingBySession.get(sessionID)
    if (!state) return
    state.skills.delete(callID)
    state.editNotes.delete(callID)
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

  function setBoundedPendingEditNote(sessionID: string, callID: string, entry: PendingEditEntry) {
    if (!entry.batchScan) return
    const state = getOrCreateSessionPending(sessionID)
    if (state.editNotes.has(callID)) state.editNotes.delete(callID)
    while (state.editNotes.size >= MAX_PENDING_CALLS) {
      const oldest = state.editNotes.keys().next().value
      if (oldest === undefined) break
      state.editNotes.delete(oldest)
    }
    state.editNotes.set(callID, entry)
  }

  function takePendingEditNote(sessionID: string, callID: string): PendingEditEntry | null {
    const state = pendingBySession.get(sessionID)
    if (!state) return null
    const entry = state.editNotes.get(callID) ?? null
    state.editNotes.delete(callID)
    pruneSessionPending(sessionID, state)
    return entry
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
        state.editNotes.delete(evicted.callID)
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
    state.editNotes.delete(callID)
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

  function payload(sessionID: string, extra: Record<string, unknown> = {}) {
    const currentTranscript = transcriptPath(sessionID)
    const parent = parentSessions.get(sessionID)
    return {
      session_id: sessionID,
      cwd: directory,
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

  function potentialLandingCommand(command: unknown) {
    return typeof command === "string" && /\b(?:git\s+(?:push|merge)|gh\b[^\n;&|]*\bpr\s+merge|glab\b[^\n;&|]*\bmr\s+(?:merge|accept)|curl|wget)\b/i.test(command)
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
        parts: [{ type: "text", text: `[ccl-skills stop backstop]\n${reasons.join("\n\n")}` }],
      },
    }
    const session = context.client?.session
    if (session?.promptAsync) await session.promptAsync(request)
    else if (session?.prompt) await session.prompt(request)
  }

  return {
    "experimental.chat.system.transform": async (input: { sessionID?: string }, output: { system: string[] }) => {
      const hasBootstrap = output.system.some((entry) => entry.includes(BOOTSTRAP_DEDUPE_MARKER))
      if (!hasBootstrap) {
        const sessionID = input.sessionID ?? `pid-${process.ppid}`
        const result = runHook(hooksRoot, "session-start.sh", payload(sessionID, { source: "startup" }), directory, 5_000)
        const hookContext = additionalContext(result)
        const bootstrap = hookContext || readBootstrap()
        if (bootstrap) output.system.push(`\n# CCL Skills Bootstrap\n\n${bootstrap}`)
      }

      // A source-configured bootstrap must not suppress task-entry delivery.
      // The renderer is stateless and never receives user prompt contents.
      if (!output.system.some((entry) => entry.includes(TASK_ENTRY_MARKER))) {
        const entry = additionalContext(runHook(hooksRoot, "task-entry.sh", {}, directory, 5_000))
        if (entry) output.system.push(entry)
      }

      try {
        const reminder = updateReminder()
        if (reminder && !output.system.some((entry) => entry.includes(UPDATE_REMINDER_MARKER))) output.system.push(reminder)
      } catch {
        // Reminder failures must never break OpenCode startup.
      }
    },

    "chat.message": async (input: { sessionID: string }, output: { message?: { role?: string }; parts?: unknown[] }) => {
      const text = promptText(output.parts)
      // The runtime only needs structural tool/skill evidence. Do not persist a
      // second copy of user prompt contents in the temporary bridge transcript.
      appendTranscript(input.sessionID, { type: "user", message: { content: [{ type: "text", text: "" }] } })
      runHook(hooksRoot, "merge-authorization-prompt.sh", payload(input.sessionID, { prompt: text }), directory, 5_000)
    },

    "tool.execute.before": async (
      input: { tool: string; sessionID?: string; callID?: string },
      output: { args?: Record<string, unknown> },
    ) => {
      const tool = input.tool.toLowerCase()
      const sessionID = input.sessionID ?? `pid-${process.ppid}`
      const explicitCallID = normalizeCallID(input.callID)
      const callID = explicitCallID ?? `call-seq-${++syntheticCallSeq}`
      const args = output.args ?? {}
      output.args = args
      const targets = editPaths(tool, args, directory)
      const toolName = claudeToolName(tool)
      const validSkillName = tool === "skill" ? normalizeSkillName(args.name) : undefined
      if (!explicitCallID) enqueueSyntheticCall(sessionID, tool, callID, validSkillName)
      if (validSkillName) setBoundedPendingSkill(sessionID, callID, validSkillName)

      try {
        for (const filePath of targets) {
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
          const hookPayload = payload(sessionID, { hook_event_name: "PreToolUse", tool_name: "Edit", tool_input: { ...args, file_path: filePath } })
          enforce(runHook(hooksRoot, "guard-edit-isolation.sh", hookPayload, directory, 10_000), "ccl-skills edit-isolation guard")
          const dispatchRun = runHook(
            hooksRoot,
            "owner-dispatch-guard.sh",
            hookPayload,
            directory,
            10_000,
            targets.length ? ["--defer-allow-hazards"] : undefined,
          )
          enforce(dispatchRun, "ccl-skills owner-dispatch guard")
        }
        let batchScan: BatchHazardScan | undefined
        if (targets.length) {
          const basePayload = payload(sessionID, {
            hook_event_name: "PreToolUse",
            tool_name: "Edit",
            tool_input: boundedBatchEditInput(args, targets[0]),
          })
          batchScan = scanMultiTargetHazardCards(hooksRoot, basePayload, targets, directory)
        }
        if (batchScan) {
          setBoundedPendingEditNote(sessionID, callID, { batchScan })
        }

        if (tool === "bash") {
          const hookPayload = payload(sessionID, { hook_event_name: "PreToolUse", tool_name: "Bash", tool_input: args })
          enforce(runHook(hooksRoot, "owner-dispatch-guard.sh", hookPayload, directory, 10_000), "ccl-skills owner-dispatch guard")
          const merge = runHook(hooksRoot, "guard-merge-authorization.sh", hookPayload, directory, 10_000)
          if (merge.status !== "ok" && potentialLandingCommand(args.command)) {
            throw new Error(`ccl-skills merge authorization blocked this operation.\n${merge.message ?? "OpenCode hook runtime unavailable."}`)
          }
          enforce(merge, "ccl-skills merge authorization")
          // Fails open like the script itself: a guard that cannot run must not block Bash.
          // Mirrors hooks/guard-broad-local-test.sh under Claude Code, where a failed hook allows.
          const scope = runHook(hooksRoot, "guard-broad-local-test.sh", hookPayload, directory, 10_000)
          if (scope.status === "ok") enforce(scope, "ccl-skills broad local test guard")
          // Advisory only: it never blocks, so its context is appended rather than
          // enforced. Mirrors hooks/remind-unverified-cli-flag.sh under Claude Code.
          const flagNote = additionalContext(runHook(hooksRoot, "remind-unverified-cli-flag.sh", hookPayload, directory, 10_000))
          if (flagNote) prependTaskContext(args, [flagNote])
          // Advisory only, like the flag note. Mirrors hooks/remind-untracked-background.sh.
          const detachNote = additionalContext(runHook(hooksRoot, "remind-untracked-background.sh", hookPayload, directory, 10_000))
          if (detachNote) prependTaskContext(args, [detachNote])
          // Advisory only. Mirrors hooks/remind-review-covers-head.sh.
          const coverNote = additionalContext(runHook(hooksRoot, "remind-review-covers-head.sh", hookPayload, directory, 10_000))
          if (coverNote) prependTaskContext(args, [coverNote])
        }

        if (tool === "task" || tool === "agent") {
          const hookPayload = payload(sessionID, { hook_event_name: "PreToolUse", tool_name: toolName, tool_input: args })
          const delegation = runHook(hooksRoot, "guard-delegation-owner.sh", hookPayload, directory, 10_000)
          const delegationReason = permission(delegation).reason ?? ""
          enforce(delegation, "ccl-skills delegation-owner guard")
          const subagent = runHook(hooksRoot, "subagent-start.sh", hookPayload, directory, 5_000)
          enforce(subagent, "ccl-skills subagent-context hook")
          prependTaskContext(args, [delegationReason, additionalContext(subagent)])
        }
      } catch (error) {
        if (!explicitCallID) rollbackSyntheticCall(sessionID, tool, callID)
        else deletePendingSkill(sessionID, callID)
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
      input: { tool: string; sessionID?: string; callID?: string; args?: Record<string, unknown> },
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
      const editEntry = takePendingEditNote(sessionID, callID)
      if (editEntry) {
        const delivered = getOrCreateDeliveredHazards(sessionID)
        const epochSet = getOrCreateEpochSet(delivered, editEntry.batchScan.epochKey)
        const candidateItems: Array<{ tag: string; card: string }> = []
        for (const item of editEntry.batchScan.items) {
          if (epochSet.has(item.tag)) continue
          if (!candidateItems.some((x) => x.tag === item.tag)) candidateItems.push(item)
        }
        if (candidateItems.length) {
          let retainedOutput = ""
          try {
            const mergedOutput = [
              typeof output.output === "string" ? output.output : "",
              ...candidateItems.map((x) => x.card),
            ]
              .filter(Boolean)
              .join("\n\n")
            output.output = mergedOutput
            const readback = output.output
            if (typeof readback === "string") retainedOutput = readback
          } catch {
            retainedOutput = ""
          }
          if (retainedOutput) {
            const survivedTags = candidateItems
              .filter((item) => retainedOutput.includes(item.card))
              .map((item) => item.tag)
            if (survivedTags.length) {
              for (const tag of survivedTags) epochSet.add(tag)
              claimMultiTargetHazardCards(
                hooksRoot,
                editEntry.batchScan.basePayload,
                survivedTags,
                editEntry.batchScan.epoch,
                directory,
              )
            }
          }
        }
      }
      if (tool !== "bash") return
      const run = runHook(hooksRoot, "remind-post-merge-cleanup.sh", payload(sessionID, {
        tool_name: "Bash",
        tool_input: input.args ?? {},
        tool_response: { output: output.output ?? "", metadata: output.metadata ?? {} },
      }), directory, 10_000)
      const reminder = additionalContext(run)
      if (reminder) output.output = [output.output ?? "", reminder].filter(Boolean).join("\n\n")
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
      if (event.type === "session.compacted" && (typeof properties.sessionID !== "string" || !properties.sessionID)) return
      if (event.type === "session.deleted" || event.type === "session.compacted" || event.type === "session.idle" || (properties.status as { type?: string } | undefined)?.type === "idle") {
        clearSessionPending(sessionID)
      }
      if (event.type === "session.compacted") {
        deliveredHazardsBySession.delete(sessionID)
        // OpenCode emits this only after successful compaction, with sessionID.
        // Preserve actor identity: the shared hook selects agent_transcript_path
        // for children, so a child's reset cannot invalidate its parent's reads.
        // PreCompact here snapshots the bridge's completed-event boundary; it is
        // not a claim that OpenCode emitted a native pre-compaction callback.
        runHook(hooksRoot, "skill-context-compact.sh", payload(sessionID, { hook_event_name: "PreCompact" }), directory, 5_000)
        appendTranscript(sessionID, { type: "system", subtype: "compact_boundary" })
        runHook(hooksRoot, "skill-context-compact.sh", payload(sessionID, { hook_event_name: "PostCompact" }), directory, 5_000)
        return
      }
      if (event.type === "session.deleted") {
        deliveredHazardsBySession.delete(sessionID)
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
        // Idle events do not carry an authoritative final assistant message.
        // Formatting backstops stay unverifiable rather than reading stale text
        // from the intentionally metadata-only adapter transcript.
        const stopPayload = payload(sessionID, { hook_event_name: "Stop", stop_hook_active: false, last_assistant_message: null })
        const results = [
          runHook(hooksRoot, "owner-dispatch-stop.sh", stopPayload, directory, 10_000),
          runHook(hooksRoot, "skill-extraction-gate-stop.sh", stopPayload, directory, 15_000),
          runHook(hooksRoot, "proposed-next-stop.sh", stopPayload, directory, 5_000),
          runHook(hooksRoot, "headless-background-stop.sh", stopPayload, directory, 5_000),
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
      deliveredHazardsBySession.clear()
      if (stateRoot) rmSync(stateRoot, { recursive: true, force: true })
      stateRoot = null
    },
  }
}
