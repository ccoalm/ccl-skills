import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";

const script = resolve("../../scripts/install-dsh.sh");
const config = `- id: skill
  name: '@deepseek-ai/dsh-skill'
- id: skill-filesystem
  name: '@deepseek-ai/dsh-skill-filesystem'
`;

function fixture(t, custom = true) {
	const home = mkdtempSync(join(tmpdir(), "dsh-test-"));
	t.after(() => rmSync(home, { recursive: true, force: true }));
	const base = join(home, custom ? "my dsh" : ".dsh"), skills = join(base, "skills");
	const env = { HOME: home, PATH: home, CONFIG: config, LOG: join(home, "log"),
		CCL_SKILLS_SKIP_SELF_UPDATE: "1", ...(custom ? { DSH_HOME: base } : {}) };
	writeFileSync(join(home, "dsh"), `#!/bin/sh
echo "$*" >> "$LOG"
[ "$*" = "--profile \${CCL_SKILLS_DSH_PROFILE:-headless} --dump-config" ] || exit 2
printf '%s' "$CONFIG"
`, { mode: 0o755 });
	function cli(command, flags = [], select = true) {
		const result = spawnSync(process.execPath, [resolve("dist/cli.js"), command, ...(select ? ["--host", "dsh"] : []), ...flags, "--json"], { cwd: home, env, encoding: "utf8" });
		assert.ok(result.stdout, result.stderr);
		const parsed = JSON.parse(result.stdout);
		assert.equal(result.status, parsed.code);
		return parsed;
	}
	function git(...args) {
		return spawnSync("bash", [script, ...args], { cwd: home, encoding: "utf8",
			env: { ...env, PATH: [home, dirname(process.execPath), "/usr/bin", "/bin"].join(":") } });
	}
	return { home, base, skills, entry: join(skills, "grill-me/SKILL.md"), env, cli, git };
}

test("dsh install requires opt-in, then npm update discovers the managed default home", t => {
	const f = fixture(t, false);
	assert.equal(f.cli("install", [], false).status, "host-missing");
	assert.equal(existsSync(f.env.LOG), false);
	const installed = f.cli("install");
	assert.equal(installed.status, "installed", installed.message);
	assert.deepEqual(readdirSync(f.base).sort(), ["ccl-skills-npm", "skills"]);
	assert.deepEqual(readFileSync(f.entry), readFileSync("dist/assets/marketplace/plugins/ccl-skills/skills/grill-me/SKILL.md"));
	const inode = statSync(f.entry).ino;
	assert.equal(f.cli("doctor").status, "healthy");
	assert.equal(f.cli("update", ["--yes"], false).code, 0);
	assert.equal(statSync(f.entry).ino, inode);
	assert.equal(f.cli("uninstall").status, "dry-run");
	assert.ok(existsSync(f.entry));
	assert.equal(f.cli("uninstall", ["--yes"]).status, "uninstalled");
	assert.equal(existsSync(f.entry), false);
});

test("dsh refuses a profile without default skill discovery", t => {
	const f = fixture(t);
	f.env.CONFIG += "  config:\n    includeDefaultRoots: false\n";
	const result = f.cli("install");
	assert.equal(result.code, 3);
	assert.match(result.message, /profile/);
	assert.equal(existsSync(f.skills), false);
});

for (const path of ["skills/grill-me", "skills/grill-me.md", "skills/alias.md", "../.agents/skills/grill-me"]) {
	test(`dsh leaves conflicts untouched before any skill is written (${path})`, t => {
		const f = fixture(t);
		const existing = join(f.base, path, path.endsWith(".md") ? "" : "SKILL.md");
		mkdirSync(dirname(existing), { recursive: true });
		const text = "---\nname: grill-me\ndescription: Mine\n---\nuser-owned\n";
		writeFileSync(existing, text);
		const result = f.cli("install");
		assert.equal(result.code, 3);
		if (path.startsWith("../.agents")) assert.match(result.message, /agents.*skills.*OpenCode/);
		assert.equal(readFileSync(existing, "utf8"), text);
		assert.equal(existsSync(join(f.skills, "code-review")), false);
	});
}

test("dsh refuses symlinked skills roots", t => {
	const f = fixture(t);
	mkdirSync(f.base);
	symlinkSync(f.home, f.skills);
	assert.equal(f.cli("install").code, 3);
	assert.equal(existsSync(join(f.home, "grill-me")), false);
});

test("a lock or interrupted transaction prevents a new install", t => {
	const f = fixture(t);
	mkdirSync(f.base);
	const lock = join(f.base, "ccl-skills.lock");
	writeFileSync(lock, "busy");
	assert.equal(f.cli("install").code, 3);
	assert.equal(readFileSync(lock, "utf8"), "busy");
	rmSync(lock);
	const pending = join(f.base, "ccl-skills-npm/pending");
	mkdirSync(pending, { recursive: true });
	assert.equal(f.cli("install").status, "recovery-pending");
	assert.ok(existsSync(pending));
	assert.equal(existsSync(f.skills), false);
});

test("dsh update rolls back interruption, then replaces only owned skills", t => {
	const f = fixture(t);
	const unmanaged = join(f.skills, "personal.md");
	mkdirSync(f.skills, { recursive: true });
	writeFileSync(unmanaged, "private");
	function apply(command, version, names, interrupt = false) {
		const root = join(f.home, version);
		const files = names.map(name => {
			const path = name + "/SKILL.md", text = "---\nname: " + name + "\ndescription: test\n---\n" + version;
			mkdirSync(join(root, name), { recursive: true });
			writeFileSync(join(root, path), text);
			return { path, mode: 0o644, sha256: createHash("sha256").update(text).digest("hex") };
		});
		const bundle = { root, version, files, sourceCommit: "a".repeat(40) };
		const result = spawnSync(process.execPath, ["--input-type=module", "-e", `
			import { runDsh } from "./dist/dsh-skills.mjs";
			import { existsSync } from "node:fs";
			const interrupted = () => process.env.INTERRUPT === "1" && existsSync(process.env.DSH_HOME + "/skills/two");
			const value = runDsh(process.env.ACTION, { yes: true }, "npm", () => JSON.parse(process.env.BUNDLE), interrupted);
			console.log(JSON.stringify(value));`], { encoding: "utf8",
			env: { ...f.env, ACTION: command, INTERRUPT: interrupt ? "1" : "0", BUNDLE: JSON.stringify(bundle) } });
		assert.equal(result.status, 0, result.stderr);
		return JSON.parse(result.stdout);
	}
	assert.equal(apply("install", "1.0.0", ["one"]).status, "installed");
	const receipt = join(f.base, "ccl-skills-npm/install-receipt.json");
	const original = readFileSync(receipt);
	assert.equal(apply("update", "2.0.0", ["two"], true).code, 130);
	assert.deepEqual(readFileSync(receipt), original);
	assert.match(readFileSync(join(f.skills, "one/SKILL.md"), "utf8"), /1\.0\.0$/);
	assert.equal(existsSync(join(f.skills, "two")), false);
	assert.equal(apply("update", "2.0.0", ["two"]).status, "updated");
	assert.equal(existsSync(join(f.skills, "one")), false);
	assert.equal(apply("update", "1.0.0", ["one"]).code, 3);
	assert.match(readFileSync(join(f.skills, "two/SKILL.md"), "utf8"), /2\.0\.0$/);
	assert.equal(readFileSync(unmanaged, "utf8"), "private");
});

test("dsh refuses a receipt targeting a foreign folder", t => {
	const f = fixture(t);
	assert.equal(f.cli("install").code, 0);
	const receipt = join(f.base, "ccl-skills-npm/install-receipt.json");
	const value = JSON.parse(readFileSync(receipt, "utf8"));
	value.skills["../outside"] = value.skills["grill-me"];
	writeFileSync(receipt, JSON.stringify(value));
	assert.equal(f.cli("uninstall", ["--yes"]).code, 3);
	assert.ok(existsSync(f.entry));
});

test("npm update and removal retain edited dsh skills", t => {
	const f = fixture(t);
	assert.equal(f.cli("install").code, 0);
	writeFileSync(f.entry, "user edits");
	for (const command of ["doctor", "update", "uninstall"]) {
		assert.equal(f.cli(command, ["--yes"]).code, 3);
		assert.equal(readFileSync(f.entry, "utf8"), "user edits");
	}
});

test("git skips absent dsh, installs tracked skills once and rejects npm ownership", t => {
	const f = fixture(t);
	assert.equal(f.git("update").status, 0);
	assert.equal(existsSync(f.base), false);
	const installed = f.git("install");
	assert.equal(installed.status, 0, installed.stderr + installed.stdout);
	const inode = statSync(f.entry).ino;
	assert.equal(f.git("update").status, 0);
	assert.equal(statSync(f.entry).ino, inode);
	assert.equal(f.cli("install").code, 3);
	writeFileSync(f.entry, "user edits");
	assert.equal(f.git("update").status, 3);
	assert.equal(f.git("uninstall", "--yes").status, 3);
	assert.equal(readFileSync(f.entry, "utf8"), "user edits");
	const g = fixture(t);
	assert.equal(g.cli("install").code, 0);
	assert.equal(g.git("install").status, 3);
	assert.equal(g.git("uninstall", "--yes").status, 3);
	assert.equal(g.cli("doctor").status, "healthy");
});

test("git uninstall previews by default, removes only confirmed dsh skills and opts out of future updates", t => {
	const f = fixture(t);
	assert.equal(f.git("install").status, 0);
	const other = join(f.skills, "personal.md");
	writeFileSync(other, "personal");
	assert.match(f.git("uninstall").stdout, /dry-run/);
	assert.ok(existsSync(f.entry));
	assert.equal(f.git("uninstall", "--yes").status, 0);
	assert.equal(f.git("update").status, 0);
	assert.equal(existsSync(f.entry), false);
	assert.equal(readFileSync(other, "utf8"), "personal");
});
