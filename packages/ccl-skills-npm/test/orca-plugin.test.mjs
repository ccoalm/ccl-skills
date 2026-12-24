import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, statSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import test from "node:test";
import { pathToFileURL } from "node:url";
import { buildCommit, publishTag } from "../scripts/orca-plugin.mjs";

const repo = resolve("../..");
const temp = t => {
  const path = mkdtempSync(join(tmpdir(), "orca-plugin-"));
  t.after(() => rmSync(path, { recursive: true, force: true }));
  return path;
};
const gitIn = (cwd, env = process.env) => (...args) =>
  execFileSync("git", args, { cwd, env, encoding: "utf8", stdio: "pipe" }).trim();

const event = over => ({ agent: "claude", workspaceKind: "worktree", env: {}, command: "claude", ...over });

// Runs the real worker from a folder whose name needs shell quoting.
async function launcher(t) {
  const home = temp(t), folder = join(home, "it's a plugin");
  mkdirSync(join(folder, "orca"), { recursive: true });
  const file = join(folder, "orca/worker.mjs");
  writeFileSync(file, readFileSync(join(repo, "packages/orca-plugin/worker.mjs")));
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

test("this checkout builds a complete plugin within Orca's limits", t => {
  // An index of its own includes uncommitted changes and leaves the checkout alone.
  const home = temp(t);
  const git = gitIn(repo, { ...process.env, GIT_INDEX_FILE: join(home, "index"),
    GIT_AUTHOR_NAME: "test", GIT_AUTHOR_EMAIL: "test@example.invalid",
    GIT_COMMITTER_NAME: "test", GIT_COMMITTER_EMAIL: "test@example.invalid" });
  git("read-tree", "HEAD");
  git("add", "-A");
  const source = git("commit-tree", git("write-tree"), "-m", "source");
  const commit = buildCommit(source, "1.2.3");
  assert.equal(buildCommit(source, "1.2.3"), commit, "a rerun builds the same commit");
  assert.equal(git("log", "-1", "--format=%P", commit), "", "no parent");
  assert.match(git("log", "-1", "--format=%B", commit), new RegExp(source));

  const out = join(home, "tree");
  mkdirSync(out);
  execFileSync("tar", ["-x", "-C", out], { input: execFileSync("git", ["archive", commit], { cwd: repo, maxBuffer: 64 << 20 }) });
  const files = git("ls-tree", "-r", "--name-only", commit).split("\n");
  assert.deepEqual([...new Set(files.map(path => path.split("/")[0]))].sort(),
    [".claude-plugin", "LICENSE", "README.md", "agent-context", "hooks", "orca", "orca-plugin.json", "scripts", "skills"]);
  assert.deepEqual(files.filter(path => /^hooks\/test_|^skills\/[^/]+\/scripts\/test_|[/.]test\.sh$/.test(path)), []);
  assert.deepEqual(files.filter(path => path.startsWith("scripts/") && !path.startsWith("scripts/owner-dispatch/")), []);
  const skills = names => names.filter(path => /^skills\/[^/]+\/SKILL\.md$/.test(path));
  assert.deepEqual(skills(files), skills(git("ls-files").split("\n")));

  const manifest = JSON.parse(readFileSync(join(out, "orca-plugin.json")));
  assert.equal(manifest.version, "1.2.3");
  const written = JSON.parse(readFileSync(join(repo, "packages/orca-plugin/orca-plugin.json")));
  assert.deepEqual([written.version, written.publisher], [undefined, undefined], "the release and Orca set these");
  assert.ok(existsSync(join(out, manifest.main)));
  // Claude Code runs these commands directly, so they need the execute bit.
  const hooks = JSON.stringify(JSON.parse(readFileSync(join(out, "hooks/hooks.json"))));
  const commands = [...hooks.matchAll(/\$\{CLAUDE_PLUGIN_ROOT\}\/([\w./-]+)/g)].map(match => match[1]);
  assert.ok(commands.length > 10);
  for (const path of commands) assert.ok(statSync(join(out, path)).mode & 0o100, path);
});

test("the build refuses what Orca would refuse", t => {
  const home = temp(t);
  const run = gitIn(home);
  const commit = change => {
    rmSync(join(home, "repo"), { recursive: true, force: true });
    const git = fixture(join(home, "repo"));
    change(join(home, "repo"));
    git("add", "-A");
    git("commit", "-qm", "changed");
    return () => buildCommit("HEAD", "1.2.3", join(home, "repo"));
  };
  assert.match(run("--version"), /git/);
  assert.doesNotThrow(commit(dir => writeFileSync(join(dir, "skills/a/more.md"), "more")));
  assert.throws(commit(dir => execFileSync("ln", ["-s", "SKILL.md", join(dir, "skills/a/link")])), /regular file.*skills\/a\/link/);
  assert.throws(commit(dir => rmSync(join(dir, "packages/orca-plugin/worker.mjs"))), /packages\/orca-plugin\/worker\.mjs/);
  assert.throws(commit(dir => {
    for (let i = 0; i < 2000; i++) writeFileSync(join(dir, "skills/a", i + ".md"), "");
  }), /at most 2000 files/);
  assert.throws(commit(dir => writeFileSync(join(dir, "skills/a/big"), Buffer.alloc(50 << 20))), /50 MiB/);
});

test("the tag is created once and never moved", t => {
  const home = temp(t), dir = join(home, "repo");
  const git = fixture(dir);
  git("init", "-q", "--bare", join(home, "origin"));
  git("remote", "add", "origin", join(home, "origin"));
  const remote = () => git("ls-remote", "origin", "refs/tags/v1.2.3").split("\t")[0];
  const commit = publishTag("HEAD", "1.2.3", dir);
  assert.equal(remote(), commit);
  assert.equal(publishTag("HEAD", "1.2.3", dir), commit);
  writeFileSync(join(dir, "skills/a/SKILL.md"), "changed");
  git("commit", "-qam", "changed");
  assert.throws(() => publishTag("HEAD", "1.2.3", dir), /v1\.2\.3 already points to/);
  assert.equal(remote(), commit);
});

// The smallest repository that has every part of the plugin.
function fixture(dir) {
  const git = gitIn(dir, { ...process.env, GIT_AUTHOR_NAME: "test", GIT_AUTHOR_EMAIL: "test@example.invalid",
    GIT_COMMITTER_NAME: "test", GIT_COMMITTER_EMAIL: "test@example.invalid" });
  for (const path of ["packages/orca-plugin/worker.mjs", "packages/orca-plugin/README.md", "LICENSE",
    ".claude-plugin/plugin.json", "skills/a/SKILL.md", "hooks/hooks.json", "agent-context/session-start.md",
    "scripts/owner-dispatch/owner-dispatch.sh", "specs/notes.md"]) {
    mkdirSync(join(dir, path, ".."), { recursive: true });
    writeFileSync(join(dir, path), path);
  }
  writeFileSync(join(dir, "packages/orca-plugin/orca-plugin.json"), "{}");
  git("init", "-q");
  git("add", "-A");
  git("commit", "-qm", "fixture");
  return git;
}
