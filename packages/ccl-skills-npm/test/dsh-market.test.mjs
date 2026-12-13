import assert from "node:assert/strict"
import { execFileSync } from "node:child_process"
import { mkdtempSync, readFileSync, readdirSync, rmSync, symlinkSync } from "node:fs"
import { tmpdir } from "node:os"
import { join, resolve } from "node:path"
import test from "node:test"

const pkg = JSON.parse(readFileSync("package.json", "utf8"))

test("dsh format 1 index selects the published package and its bundle", () => {
  const index = JSON.parse(readFileSync("dist/dsh-index.json", "utf8"))
  const release = JSON.parse(readFileSync("dist/assets/release.json", "utf8"))
  for (const file of ["dsh-index.json", "cordis.patch.yml"]) {
    assert.ok(release.runtime.some(row => row.path === file))
    assert.ok(!release.files.some(row => row.path === file))
  }
  assert.equal(index.format, 1)
  assert.equal(index.title, "CCL Skills")
  assert.deepEqual(index.plugins.map(p => p.name), [pkg.name])
  const versions = index.plugins[0].versions
  assert.equal(versions.length, 1)
  const [{version, source, publishTimestamp, engines}] = versions
  assert.equal(version, pkg.version)
  assert.deepEqual(source, {type: "npm"})
  assert.ok(Number.isInteger(publishTimestamp) && publishTimestamp > 0 && publishTimestamp < 1e11)
  assert.equal(engines.dsh, ">=0.2.2-rc.5")
  assert.equal(pkg.engines.dsh, engines.dsh)
  assert.deepEqual(JSON.parse(readFileSync(pkg.dsh.bundle.patch, "utf8")), [
    {insert: [{id: "ccl-skills", name: pkg.name + "/dsh"}]},
  ])
})

test("dsh provider exposes the packaged Skills and ignores foreign paths", async () => {
  const plugin = await import("@ccoalm/ccl-skills/dsh")
  assert.deepEqual(plugin.inject, ["skills"])
  let provider
  plugin.apply({skills: {registerProvider(create) { provider = create() }}})
  const root = resolve("dist/assets/marketplace/plugins/ccl-skills/skills")
  const skills = await provider.list({})
  assert.deepEqual(skills.map(s => s.name).sort(), readdirSync(root).sort())
  for (const skill of skills) {
    const path = resolve(root, skill.name)
    assert.deepEqual(skill.resourceBase, {kind: "directory", path})
    assert.equal(skill.source, "bundled")
    assert.equal(skill.rank, 600)
    const raw = readFileSync(resolve(path, "SKILL.md"), "utf8")
    const loaded = await provider.get({...skill, locator: "/foreign"}, {})
    assert.equal(loaded.content, raw.slice(raw.indexOf("\n---\n") + 5).trim())
    assert.ok(loaded.description && raw.includes(loaded.description))
  }
  assert.equal(await provider.get({...skills[0], name: "../hooks"}, {}), undefined)
  const signal = AbortSignal.abort()
  await assert.rejects(provider.get(skills[0], {signal}), {name: "AbortError"})
})

test("dsh can load a linked package when Node preserves symlinks", () => {
  const temp = mkdtempSync(join(tmpdir(), "dsh-linked-"))
  try {
    symlinkSync(resolve("."), join(temp, "package"), "dir")
    execFileSync(process.execPath, ["--preserve-symlinks", "--input-type=module", "-e", `
      import {apply} from "./package/dist/dsh-plugin.js"
      let provider
      apply({skills: {registerProvider(create) { provider = create() }}})
      if (!(await provider.list({})).length) throw Error("No Skills")
    `], {cwd: temp, stdio: "pipe"})
  } finally {
    rmSync(temp, {recursive: true, force: true})
  }
})
