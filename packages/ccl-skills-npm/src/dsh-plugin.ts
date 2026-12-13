import { realpathSync } from "node:fs"
import { readFile, readdir, realpath } from "node:fs/promises"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

export const name = "ccl-skills"
export const inject = ["skills"]
const dist = dirname(realpathSync(fileURLToPath(import.meta.url)))
const root = join(dist, "assets/marketplace/plugins/ccl-skills/skills")

async function readSkill(directory: string, signal?: AbortSignal) {
  const path = join(directory, "SKILL.md")
  if (await realpath(path) !== path) throw Error("Unexpected dsh skill link")
  const text = await readFile(path, {encoding: "utf8", signal})
  const header = /^---\n([\s\S]*?)\n---\n/.exec(text)
  const description = header?.[1].match(/^description: (.+)$/m)?.[1].trim()
  if (!header || !description) throw Error("Invalid bundled dsh skill metadata")
  return {description: description.replace(/^(["'])(.*)\1$/, "$2"), content: text.slice(header[0].length).trim()}
}

type Options = {signal?: AbortSignal}
function summary(skill: string, description: string) {
  return {
    name: skill, description, provider: name, source: "bundled",
    invocation: {modelInvocable: true, userInvocable: true},
    resourceBase: {kind: "directory" as const, path: join(root, skill)},
  }
}

async function discover(signal?: AbortSignal) {
  const skills = new Map<string, string>()
  for (const entry of await readdir(root, {withFileTypes: true})) {
    if (!entry.isDirectory()) throw Error("Unexpected entry in dsh skills")
    const path = join(root, entry.name)
    const {description} = await readSkill(path, signal)
    skills.set(entry.name, description)
  }
  return skills
}

function createProvider() {
  let catalog: Map<string, string> | undefined
  return {
    name,
    async list({signal}: Options) {
      signal?.throwIfAborted()
      catalog ??= await discover(signal)
      // dsh assigns rank 600 to bundled skills, below user and project skills.
      return [...catalog].map(([skill, description]) => ({
        ...summary(skill, description), rank: 600, locator: join(root, skill, "SKILL.md"),
      }))
    },
    async get(candidate: {name: string}, {signal}: Options) {
      // dsh requests only candidates returned by this provider's list().
      const skill = candidate.name
      if (!catalog?.has(skill)) return undefined
      const {description, content} = await readSkill(join(root, skill), signal)
      return {...summary(skill, description), content}
    },
  }
}

export function apply(ctx: {skills: {registerProvider(create: typeof createProvider): void}}) {
  ctx.skills.registerProvider(createProvider)
}
