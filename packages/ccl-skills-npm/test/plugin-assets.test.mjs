import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { cpSync, existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { pathToFileURL } from "node:url";
import { buildPluginAssets } from "../scripts/build-plugin-assets.mjs";
import { releaseTag } from "../scripts/release-tags.mjs";

const read = path => readFileSync(path, "utf8");
const json = path => JSON.parse(read(path));
const release = json("dist/assets/release.json");
const prefix = "marketplace/plugins/ccl-skills/";
const source = join("dist/assets", prefix);

function workspace(t) {
	const dir = mkdtempSync(join(tmpdir(), "plugin-assets-"));
	t.after(() => rmSync(dir, { recursive: true, force: true }));
	return dir;
}

test("the Git root exposes a private OpenCode entry without a second release version", () => {
	const manifest = json("../../package.json");
	assert.equal(manifest.private, true);
	assert.equal("version" in manifest, false);
	assert.equal(manifest.scripts, undefined);
	assert.equal(manifest.exports["."], "./packages/opencode-plugin/git.ts");
	assert.ok(statSync(join("../..", manifest.exports["."])).isFile());
});

test("both ZIPs are reproducible and use the npm release version", async t => {
	const home = workspace(t);
	const previous = process.env;
	t.after(() => { process.env = previous; });
	process.env = {
		HOME: home, PATH: previous.PATH, CODEX_HOME: join(home, ".codex"),
		XDG_CONFIG_HOME: join(home, ".config"), XDG_CACHE_HOME: join(home, ".cache"),
		XDG_DATA_HOME: join(home, "data"), XDG_STATE_HOME: join(home, "state"),
	};
	const out = join(home, "first"), second = join(home, "second");
	buildPluginAssets("dist/assets", out);
	buildPluginAssets("dist/assets", second);
	for (const host of ["antigravity", "opencode"]) {
		const archive = join(out, host + ".zip");
		assert.ok(readFileSync(archive).equals(readFileSync(join(second, host + ".zip"))), host);
		execFileSync("unzip", ["-q", archive, "-d", join(home, host)]);
	}
	const catalog = read(join(out, "marketplace.json"));
	assert.equal(catalog, read(join(second, "marketplace.json")));
	const listing = JSON.parse(catalog);
	assert.equal(listing.name, "ccl-skills");
	assert.equal(listing.plugins.length, 1);
	const [listingEntry] = listing.plugins;
	assert.match(listingEntry.logo, /^https:\/\/raw\.githubusercontent\.com\/ccoalm\/ccl-skills\//);
	assert.ok(listingEntry.logo.includes(`/${releaseTag(release.version)}/`));
	assert.deepEqual(listingEntry.source, {
		type: "archive",
		url: `https://github.com/ccoalm/ccl-skills/releases/download/${releaseTag(release.version)}/antigravity.zip`,
		sha256: createHash("sha256").update(readFileSync(join(out, "antigravity.zip"))).digest("hex"),
	});
	const agy = join(home, "antigravity"), oc = join(home, "opencode");
	const manifest = ".antigravity-plugin/plugin.json";
	assert.equal("version" in json(join(source, manifest)), false);
	const native = json(join(agy, manifest));
	assert.equal(native.version, release.version);
	for (const key of ["name", "version", "displayName", "author", "license", "description", "suggestedPrompts"])
		assert.deepEqual(listingEntry[key], native[key], key);
	assert.ok(native.displayName && native.author && native.suggestedPrompts.length);
	assert.ok(statSync(join(agy, native.logo)).size);
	assert.ok(statSync(join(agy, "README.md")).size);
	assert.equal(read(join(agy, "hooks.json")), read(join(source, "hooks.json")));
	execFileSync("diff", ["-qr", join(agy, "skills"), join(source, "skills")]);
	const start = execFileSync("python3", ["-I", "./hooks/agy-bridge.py", "SessionStart"], {
		cwd: agy, env: { HOME: home, PATH: process.env.PATH },
		input: JSON.stringify({ conversationId: "bundle", cwd: home }), encoding: "utf8", timeout: 20_000,
	});
	assert.match(start, /ccl-skills-routing/);
	const pkg = json(join(oc, "package.json"));
	assert.equal(pkg.version, release.version);
	assert.equal(pkg.sourceCommit, release.sourceCommit);
	assert.equal(read(join(oc, "ccl-skills/session-policy.md")), read(join(source, "agent-context/session-policy.md")));
	execFileSync("diff", ["-qr", oc, join(out, "opencode")]);

	const { default: plugin } = await import(pathToFileURL(join(oc, pkg.exports["."])));
	const commands = new Map(), skills = new Map([["code-review", { path: "local-skill" }]]);
	const hooks = new Map(), prompts = [];
	const dispose = await plugin.setup({
		location: { directory: home },
		skill: { transform: apply => apply({ get: id => skills.get(id), add: entry => skills.set(entry.id, entry) }) },
		command: { transform: apply => apply({ add: entry => commands.set(entry.name, entry) }) },
		session: {
			get: async () => ({ location: { directory: home } }),
			hook: (name, handler) => { hooks.set(name, handler); return {}; },
			prompt: async input => prompts.push(input),
		},
		tool: { hook: () => ({}) },
		event: { subscribe: async function* () {} },
	});
	t.after(dispose);
	assert.equal(skills.get("code-review").path, "local-skill");
	const expected = readdirSync(join(source, "skills")).filter(name => existsSync(join(source, "skills", name, "SKILL.md")));
	assert.deepEqual([...skills.keys()].sort(), expected.sort());
	const entry = skills.get("testing-strategy");
	assert.equal(read(entry.path), read(join(source, "skills/testing-strategy/SKILL.md")));
	assert.match(entry.content, /# Testing Strategy/);
	const commandFiles = readdirSync(join(source, "packages/opencode-plugin/commands")).filter(name => name.endsWith(".md"));
	assert.deepEqual([...commands.keys()].sort(), commandFiles.map(name => name.slice(0, -3)).sort());
	await commands.get("ccl-update-skills").execute({ sessionID: "s", prompt: { text: "sample" }, delivery: "queue" });
	assert.match(prompts[0].text, /opencode plugin update/);
	assert.match(prompts[0].text, /sample/);
	assert.equal(prompts[0].sessionID, "s");
	assert.equal(prompts[0].delivery, "queue");
	const system = [];
	await hooks.get("context")({ sessionID: "s", system });
	assert.match(JSON.stringify(system), /ccl-skills-routing/);
	assert.match(JSON.stringify(system), /<ccl-task-entry>/);
});

test("a changed runtime blocks both distributions", t => {
	const home = workspace(t);
	const assets = join(home, "dist/assets"), output = join(home, "plugins");
	cpSync("dist", join(home, "dist"), { recursive: true });
	writeFileSync(join(assets, prefix, "hooks/task-entry.sh"), "changed");
	assert.throws(() => buildPluginAssets(assets, output), /mismatch/);
	assert.equal(existsSync(output), false);
});

test("a symlink in place of dist/assets cannot redirect the build", t => {
	const home = workspace(t), output = join(home, "plugins");
	const assets = join(home, "assets");
	symlinkSync(join(process.cwd(), "dist/assets"), assets);
	assert.throws(() => buildPluginAssets(assets, output), /unsafe plugin input/);
	assert.equal(existsSync(output), false);
});

test("a pack from another source commit cannot authorize the plugin build", t => {
	const output = join(workspace(t), "plugins");
	const packed = Buffer.from(read("dist/assets/release.json").replace(release.sourceCommit, "f".repeat(40)));
	assert.throws(() => buildPluginAssets("dist/assets", output, packed), /differ from the packed release/);
	assert.equal(existsSync(output), false);
});
