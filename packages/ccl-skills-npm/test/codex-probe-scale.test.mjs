import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { checkHost, parsePluginList, publicState } from "../dist/codex-host.js";

const gitRow = "ccl-skills@ccl-skills  installed, enabled  local    https://github.com/ccoalm/ccl-skills.git";
const gitList = `Marketplace \`ccl-skills\`\n/tmp/legacy/.agents/plugins/marketplace.json\n\nPLUGIN                 STATUS              VERSION  SOURCE\n${gitRow}\n`;
const remote = `Marketplace \`openai-curated-remote\`\nRemote catalog\n\nPLUGIN  STATUS  VERSION  SOURCE\nfoo@openai-curated-remote  not installed  1.0.0  plugin_asdk_app_123\n`;

// A fake codex whose unfiltered `plugin list` exceeds Node's 1 MiB default
// buffer, as a machine with remote marketplaces does. Filtered lists are small.
function fakeCodex() {
	const root = mkdtempSync(join(tmpdir(), "codex-scale-"));
	const bin = join(root, "bin"), home = join(root, "home"), log = join(root, "calls");
	mkdirSync(bin); mkdirSync(home);
	writeFileSync(join(bin, "codex"), `#!/bin/sh
echo "$*" >> "${log}"
if [ "$1 $2 $3" = "plugin marketplace list" ]; then echo "No plugin marketplaces in scope."; exit 0; fi
if [ "$1 $2 $3" = "plugin list -m" ]; then
  case "$4" in
    ccl-skills) cat "${join(root, "legacy.txt")}";;
    *) echo "No plugins found in marketplace \\\`$4\\\`.";;
  esac
  exit 0
fi
if [ "$1 $2" = "plugin list" ]; then
  i=0; while [ $i -lt 40000 ]; do echo "padding-line-$i-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"; i=$((i+1)); done
  exit 0
fi
exit 2
`, { mode: 0o755 });
	writeFileSync(join(root, "legacy.txt"), gitList);
	return { root, bin, home, log };
}

function withPath(bin, fn) {
	const old = process.env.PATH;
	process.env.PATH = `${bin}:${old}`;
	try { return fn(); } finally { process.env.PATH = old; }
}

test("publicState filters by marketplace and detects a Git-installed legacy plugin despite huge unfiltered output", (t) => {
	const f = fakeCodex();
	t.after(() => rmSync(f.root, { recursive: true, force: true }));
	const state = withPath(f.bin, () => publicState(f.home));
	assert.equal(state.status, "known");
	assert.equal(state.legacy, true);
	assert.equal(state.plugin, false);
	const calls = readFileSync(f.log, "utf8").trim().split("\n");
	assert.ok(calls.every((c) => c !== "plugin list"), `unfiltered list called: ${calls}`);
	assert.ok(calls.includes("plugin list -m ccl-skills-npm"));
	assert.ok(calls.includes("plugin list -m ccl-skills"));
});

test("checkHost admits Codex without reading the unfiltered plugin list", (t) => {
	const f = fakeCodex();
	t.after(() => rmSync(f.root, { recursive: true, force: true }));
	assert.deepEqual(withPath(f.bin, () => checkHost(f.home)), { ok: true });
});

test("parser accepts the per-marketplace empty message", () => {
	assert.deepEqual(parsePluginList("No plugins found in marketplace `ccl-skills-npm`.\n", null), { ok: true, plugin: false, legacy: false });
});

test("parser accepts a URL SOURCE for the legacy Git plugin", () => {
	assert.deepEqual(parsePluginList(gitList, null), { ok: true, plugin: false, legacy: true });
});

test("parser keeps the npm plugin row strict: a URL SOURCE is not a local snapshot", () => {
	const src = "/tmp/ccl-market";
	const bad = `Marketplace \`ccl-skills-npm\`\n${src}/.agents/plugins/marketplace.json\n\nPLUGIN  STATUS  VERSION  SOURCE\nccl-skills@ccl-skills-npm  installed, enabled  local  https://example.com/x.git\n`;
	assert.equal(parsePluginList(bad, src).ok, false);
});

test("parser tolerates a remote-catalog marketplace section but not for the npm marketplace", () => {
	assert.deepEqual(parsePluginList(`${remote}\n${gitList}`, null), { ok: true, plugin: false, legacy: true });
	const src = "/tmp/ccl-market";
	assert.equal(parsePluginList(remote.replace("openai-curated-remote`", "ccl-skills-npm`").replace("foo@openai-curated-remote", "foo@x"), src).ok, false);
});
