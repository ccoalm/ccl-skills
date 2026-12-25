import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, statSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import test from "node:test";
import { pathToFileURL } from "node:url";

const repo = resolve("../..");
const manifest = JSON.parse(readFileSync(join(repo, "orca-plugin.json")));
const temp = t => {
  const path = mkdtempSync(join(tmpdir(), "orca-plugin-"));
  t.after(() => rmSync(path, { recursive: true, force: true }));
  return path;
};
const event = over => ({ agent: "claude", workspaceKind: "worktree", env: {}, command: "claude", ...over });

// Runs the real worker from a folder whose name needs shell quoting.
async function launcher(t) {
  const home = temp(t), folder = join(home, "it's a plugin");
  // Orca runs the file that the manifest names. The folder it finds must be the plugin.
  const file = join(folder, manifest.main);
  mkdirSync(join(file, ".."), { recursive: true });
  writeFileSync(file, readFileSync(join(repo, manifest.main)));
  const { default: activate } = await import(pathToFileURL(file));
  const config = join(home, "config");
  const work = realpathSync(home);
  mkdirSync(join(work, "app/sub"), { recursive: true });
  // Orca 1.4.322 lists a worktree under another ID than the one a launch names.
  const here = { id: "wt2:local:6f", projectId: "p", hostId: "local", path: join(work, "app") };
  const workspaceId = "p::" + here.path;
  const log = [];
  let workspaces = [here], truncated = false, handler;
  activate({
    log: line => log.push(line),
    hooks: { on: (name, run) => { assert.equal(name, "agent.launch.before"); handler = run; } },
    host: { call: async method => {
      assert.equal(method, "workspace.list");
      if (workspaces instanceof Error) throw workspaces;
      return { workspaces, truncated };
    } },
  });
  return {
    folder, log, here, work, workspaceId,
    fire: over => handler(event({ workspaceId, env: { CLAUDE_CONFIG_DIR: config }, ...over }), changed => changed),
    host: (value, cut = false) => { workspaces = value; truncated = cut; },
    record: text => {
      mkdirSync(join(config, "plugins"), { recursive: true });
      writeFileSync(join(config, "plugins/installed_plugins.json"), text);
    },
  };
}
const record = plugins => JSON.stringify({ version: 2, plugins });

test("a local Claude session gets the plugin folder and keeps its own arguments", async t => {
  const { folder, fire, log, workspaceId } = await launcher(t);
  for (const [rest, args] of [
    ["", []],
    [" '--dangerously-skip-permissions' '--' 'fix $& it'", ["--dangerously-skip-permissions", "--", "fix $& it"]],
    [" --model opus", ["--model", "opus"]],
    [" 'fix the login'", ["fix the login"]],
  ]) {
    const before = event({ workspaceId, command: "claude" + rest });
    const after = await fire({ command: before.command });
    // A real shell shows the arguments Claude Code would receive.
    const seen = execFileSync("sh", ["-c", `claude() { printf '%s\\n' "$@"; }\n${after.command}`], { encoding: "utf8" });
    assert.deepEqual(seen.trimEnd().split("\n"), ["--plugin-dir=" + folder, ...args]);
    assert.deepEqual({ ...after, command: 0, env: 0 }, { ...before, command: 0, env: 0 });
  }
  assert.deepEqual(log, []);
});

test("other launches stay unchanged", async t => {
  const { fire, host, log, here } = await launcher(t);
  for (const over of [
    { agent: "codex", command: "codex" },
    { command: "claude mcp list" },
    { command: "claude-dev" },
    { command: "/opt/bin/claude" },
    { command: "env A=1 claude" },
    { workspaceId: null },
  ]) assert.equal(await fire(over), undefined, JSON.stringify(over));
  for (const hostId of ["ssh:box", "runtime:mac", "", undefined]) {
    host([{ ...here, hostId }]);
    assert.equal(await fire(), undefined, String(hostId));
  }
  host([here, { ...here, id: "wt2:ssh:7a", hostId: "ssh:box" }]);
  assert.equal(await fire(), undefined, "the same project and path on two machines");
  host([{ ...here, hostId: null }]);
  assert.match((await fire()).command, /--plugin-dir/);
  host([{ ...here, id: "folder:f", projectId: null }]);
  assert.match((await fire({ workspaceId: "folder:f" })).command, /--plugin-dir/, "a folder keeps its ID");
  assert.deepEqual(log, [], "none of these is an error");
});

test("Windows launches stay unchanged", async t => {
  const { fire } = await launcher(t);
  const real = Object.getOwnPropertyDescriptor(process, "platform");
  Object.defineProperty(process, "platform", { value: "win32" });
  t.after(() => Object.defineProperty(process, "platform", real));
  assert.equal(await fire(), undefined);
});

test("an existing CCL Skills install in Claude Code wins", async t => {
  const { fire, host, log, record: save, here, work } = await launcher(t);
  const adds = async over => Boolean(await fire(over));
  assert.equal(await adds(), true, "no record");
  save(record({ "other@market": [{ scope: "user" }], "ccl-skills@old": [] }));
  assert.equal(await adds(), true, "not installed");
  for (const market of ["ccl-skills", "ccl-skills-npm"]) {
    save(record({ ["ccl-skills@" + market]: [{ scope: "user" }] }));
    assert.equal(await adds(), false, market);
  }
  for (const [projectPath, expected] of [["app", false], ["", false], ["ap", true], ["app/sub", true]]) {
    save(record({ "ccl-skills@ccl-skills": [{ scope: "project", projectPath: join(work, projectPath) }] }));
    assert.equal(await adds(), expected, projectPath);
  }
  save(record({ "ccl-skills@ccl-skills": [{ scope: "project", projectPath: here.path }] }));
  symlinkSync(here.path, join(work, "link"));
  host([{ ...here, path: join(work, "link") }]);
  assert.equal(await adds({ workspaceId: "p::" + join(work, "link") }), false, "a symlink to the project");
  assert.deepEqual(log, [], "each launch found its workspace");
});

test("an error is logged and leaves the launch unchanged", async t => {
  const { fire, host, log, here, record: save } = await launcher(t);
  save("{");
  assert.equal(await fire(), undefined);
  save(record({}));
  host(Error("workspace.list refused"));
  assert.equal(await fire(), undefined);
  host([here], true);
  assert.equal(await fire(), undefined);
  host([]);
  assert.equal(await fire(), undefined);
  assert.equal(log.length, 4);
  assert.match(log[1], /not added.*workspace\.list refused/);
  assert.match(log[2], /list is incomplete/);
  assert.match(log[3], /does not list this workspace/);
});

test("this checkout is a complete plugin", () => {
  assert.equal(manifest.publisher, undefined, "Orca sets the publisher");
  assert.ok(statSync(join(repo, ".claude-plugin/plugin.json")).isFile());
  // Claude Code runs these commands directly, so they need the execute bit.
  const hooks = readFileSync(join(repo, "hooks/hooks.json"), "utf8");
  const commands = [...hooks.matchAll(/\$\{CLAUDE_PLUGIN_ROOT\}\/([\w./-]+)/g)].map(match => match[1]);
  assert.ok(commands.length > 10);
  const listed = execFileSync("git", ["ls-files", "--stage", "--", ...commands], { cwd: repo, encoding: "utf8" });
  const modes = new Map(listed.trim().split("\n").map(line => [line.split("\t")[1], line.slice(0, 6)]));
  for (const path of commands) assert.equal(modes.get(path), "100755", path);
});
