// OpenCode 2 Git packages are loaded outside the host's configuration tree.
// They must register their assets explicitly. Source and npm installs already
// populate the host's skills/ and commands/ directories and use ccl-skills.ts.
import { existsSync, readdirSync, readFileSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"
import hooks from "./ccl-skills.js"

type Registration = { dispose?: () => Promise<void> | void }
type Skill = { id: string; name: string; description: string; content: string; path: string }
type Invocation = { sessionID: string; prompt: { text?: string }; delivery: "steer" | "queue" }
type Command = { name: string; description: string; execute: (input: Invocation) => Promise<void> }
type Transform<T> = { transform: (callback: (editor: T) => void) => Promise<Registration> }
type Context = Parameters<typeof hooks.setup>[0] & {
  skill: Transform<{ get: (id: string) => unknown; add: (skill: Skill) => void }>
  command: Transform<{ add: (command: Command) => void }>
  session: { prompt: (input: Omit<Invocation, "prompt"> & { text: string }) => Promise<unknown> }
}

// Native Git installs keep the tracked repository layout. The ZIP has a
// compiled dist/ entry and carries only the runtime closure.
const here = dirname(fileURLToPath(import.meta.url))
const source = existsSync(join(here, "commands"))
const root = source ? join(here, "../..") : dirname(here)
const commandsDir = join(source ? here : root, "commands")
const runtime = source ? root : join(root, "ccl-skills/runtime")

// Only the canonical single-line metadata used in the shipped files is supported.
function markdown(path: string) {
  const text = readFileSync(path, "utf8")
  const header = /^---\n([\s\S]*?)\n---\n/.exec(text)
  const description = header?.[1].match(/^description: (.+)$/m)?.[1].trim()
  if (!header || !description) throw new Error("Invalid CCL metadata in " + path)
  return { description: description.replace(/^(["'])(.*)\1$/, "$2"), content: text.slice(header[0].length).trim() }
}

// Checkout and npm instructions would create another installation. Keep the
// same command names and descriptions but use this host's package manager.
const gitCommands: Record<string, string> = {
  "ccl-install-skills": "This Git plugin already supplies CCL skills. Verify the configured target with opencode plugin list. Avoid installing a second copy.",
  "ccl-update-skills": "Check opencode plugin list. Use opencode plugin update with the exact configured CCL Git target. Preserve pins and other plugins. Restart OpenCode and verify the version.",
  "ccl-verify-skills": "Check opencode plugin list, opencode api skill.list and opencode api command.list. Verify the CCL bootstrap in the current session.",
}

async function setup(ctx: Context) {
  const skills: Skill[] = []
  for (const name of readdirSync(join(root, "skills"))) {
    const path = join(root, "skills", name, "SKILL.md")
    if (existsSync(path)) skills.push({ id: name, name, path, ...markdown(path) })
  }
  const commands: Command[] = []
  for (const file of readdirSync(commandsDir)) {
    if (!/^ccl-[a-z-]+\.md$/.test(file)) continue
    const name = file.slice(0, -3)
    const { description, content } = markdown(join(commandsDir, file))
    commands.push({
      name, description,
      async execute({ sessionID, prompt, delivery }) {
        const text = (gitCommands[name] ?? content) + "\n\n" + (prompt.text ?? "")
        await ctx.session.prompt({ ...prompt, sessionID, delivery, text })
      },
    })
  }
  if (!skills.length || !commands.length || !existsSync(join(runtime, "hooks/hooks.json")))
    throw new Error("Incomplete CCL Git package")

  const registrations: Registration[] = []
  async function dispose() {
    for (const registration of registrations.reverse()) await registration?.dispose?.()
  }
  try {
    registrations.push(await ctx.skill.transform(editor => {
      for (const skill of skills) if (!editor.get(skill.id)) editor.add(skill)
    }))
    registrations.push(await ctx.command.transform(editor => {
      for (const command of commands) editor.add(command)
    }))
    registrations.push({ dispose: await hooks.setup(ctx) })
    return dispose
  } catch (error) {
    await dispose()
    throw error
  }
}

export default { id: hooks.id, setup }
