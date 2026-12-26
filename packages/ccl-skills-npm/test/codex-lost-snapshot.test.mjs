import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { installed, manifest, publicSource, release, root } from "./fault-harness.mjs";
import { namesLostFolder } from "../dist/operations.js";
import { HEALTHY, assertHealthy, back, go, invoke } from "./way-back-harness.mjs";

const calls = (f) => readFileSync(f.log, "utf8");
const mutations = /marketplace (add|remove)|plugin (add|remove)/;
/** The state that 0.28.0 and 0.29.0 leave: the manifest and Codex name a folder that is gone. */
function broken(older = "1.0.0", newer = "2.0.0") {
	const f = installed(older);
	go(f, newer);
	const { active, previous } = manifest(f);
	const lost = join(root(f), previous.path);
	writeFileSync(join(root(f), "install-manifest.json"), JSON.stringify({ schema: 2, active: previous, previous: active }));
	writeFileSync(`${f.state}.market`, join(lost, "marketplace"));
	rmSync(lost, { recursive: true });
	mkdirSync(join(root(f), `.trash-prune-${previous.snapshotHash}`, "marketplace/plugins"), { recursive: true });
	f.env.PATH = `${join(f.root, "bin")}:/usr/bin:/bin`;
	return f;
}

test("doctor and the preview name the lost folder without changing anything", () => {
	const f = broken(), before = calls(f);
	const report = invoke(f, "doctor");
	assert.equal(report.code, 3);
	assert.equal(report.status, "active-snapshot-missing");
	assert.match(report.message, /install --host codex/);
	release(f, "3.0.0");
	const preview = invoke(f, "update");
	assert.equal(preview.status, "dry-run");
	assert.equal(preview.code, 0);
	assert.ok(preview.plan.some((step) => /1\.0\.0/.test(step)), JSON.stringify(preview.plan));
	assert.doesNotMatch(calls(f).slice(before.length), mutations);
	assert.equal(manifest(f).active.version, "1.0.0");
});

// 2.0.0 is the snapshot that the broken manifest still names as the previous one.
for (const [command, version] of [["update", "2.0.0"], ["update", "3.0.0"], ["install", "3.0.0"], ["update", "1.0.0"]])
	test(`${command} with ${version} repairs an install whose folder is lost`, () => {
		const f = broken();
		release(f, version);
		const result = invoke(f, command, command === "update" ? { yes: true } : {});
		assert.equal(result.status, HEALTHY, JSON.stringify(result));
		assertHealthy(f, version);
		assert.equal(readdirSync(join(root(f), "snapshots")).length, 1);
	});

test("repair does not install an older version without permission", () => {
	const f = broken();
	const before = calls(f);
	assert.equal(go(f, "0.9.0", { yes: true }).status, "downgrade-refused");
	assert.doesNotMatch(calls(f).slice(before.length), mutations);
	assert.equal(go(f, "0.9.0").status, HEALTHY);
	assertHealthy(f, "0.9.0");
});

test("uninstall removes an install whose folder is lost", () => {
	const f = broken();
	assert.equal(invoke(f, "uninstall", {}).status, "dry-run");
	const result = invoke(f, "uninstall", { yes: true });
	assert.equal(result.status, "uninstalled", JSON.stringify(result));
	assert.equal(publicSource(f), null);
	assert.equal(existsSync(`${f.state}.plugin`), false);
	assert.equal(existsSync(root(f)), false);
	assert.equal(existsSync(`${root(f)}.lock`), false);
});

test("a symlink in the folder stops the repair before anything changes", () => {
	const f = broken(), before = calls(f), source = publicSource(f);
	symlinkSync(f.root, join(root(f), "link"));
	assert.equal(invoke(f, "uninstall", { yes: true }).status, "symlink-conflict");
	assert.equal(go(f, "3.0.0", { yes: true }).status, "symlink-conflict");
	assert.doesNotMatch(calls(f).slice(before.length), mutations);
	assert.equal(publicSource(f), source);
	assert.ok(existsSync(join(root(f), "install-manifest.json")));
	assert.ok(existsSync(join(root(f), manifest(f).previous.path)));
});

test("commands without --host reach the repair", () => {
	const f = broken("0.0.1", "0.0.2"); // the CLI runs with the version of this package
	const run = (...args) => {
		const result = spawnSync(process.execPath, ["dist/cli.js", ...args, "--json"], { encoding: "utf8", env: f.env });
		return JSON.parse(result.stdout);
	};
	assert.equal(run("doctor").status, "active-snapshot-missing");
	writeFileSync(join(f.root, "bin/claude"), "#!/bin/sh\necho 2.0.0\n", { mode: 0o755 });
	assert.match(run("doctor").message, /codex: active-snapshot-missing \(.*install --host codex/);
	rmSync(join(f.root, "bin/claude"));
	assert.equal(run("update").status, "dry-run");
	assert.equal(run("uninstall", "--yes").status, "uninstalled");
	assert.equal(existsSync(root(f)), false);
});

for (const version of ["3.0.0", "1.0.0"])
test(`a repair with ${version} that stops halfway can be run again`, () => {
	const f = broken();
	release(f, version);
	const result = invoke(f, "update", { yes: true }, { isInterrupted: (at) => at === "after-candidate-plugin-add" });
	assert.equal(result.code, 130);
	assert.equal(result.status, "rolled-back");
	assert.equal(publicSource(f), null);
	assert.equal(invoke(f, "doctor").status, "active-snapshot-missing");
	assert.equal(go(f, version, { yes: true }).status, HEALTHY);
	assertHealthy(f, version);
});

for (const failure of ["plugin marketplace remove ccl-skills-npm#2", "plugin remove ccl-skills@ccl-skills-npm#2"])
test(`a repair changes no files and can be run again after a failed ${failure.split("#")[0]}`, () => {
	const f = broken();
	f.env.FAKE_COMMAND_FAILURES = failure;
	const result = go(f, "3.0.0", { yes: true });
	assert.equal(result.status, "host-state-unknown", JSON.stringify(result));
	assert.match(result.message, /registration of the missing folder could not be removed/);
	assert.equal(manifest(f).active.version, "1.0.0");
	f.env.FAKE_COMMAND_FAILURES = "";
	assert.equal(go(f, "3.0.0", { yes: true }).status, HEALTHY);
	assertHealthy(f, "3.0.0");
});

for (const [name, elsewhere] of [
	["a folder this package did not install", (f) => {
		const other = join(f.root, "other/marketplace");
		cpSync(join(f.assets, "marketplace"), other, { recursive: true });
		return other;
	}],
	["another missing folder", (f) => join(f.root, "gone/marketplace")],
	["a missing folder whose path starts the same", (f) => `${publicSource(f)}-other`],
])
	test(`repair leaves a Codex entry alone that points to ${name}`, () => {
		const f = broken(), other = elsewhere(f);
		writeFileSync(`${f.state}.market`, other);
		const before = calls(f);
		for (const [command, options] of [["update", { yes: true }], ["uninstall", { yes: true }]]) {
			release(f, "3.0.0");
			const result = invoke(f, command, options);
			assert.equal(result.code, 3);
			assert.equal(result.status, "public-state-mismatch", JSON.stringify(result));
		}
		assert.doesNotMatch(calls(f).slice(before.length), mutations);
		assert.equal(publicSource(f), other);
	});

test("repair is not misled by another marketplace that names the lost folder", () => {
	const f = broken(), fake = join(f.root, "bin/codex");
	writeFileSync(fake, readFileSync(fake, "utf8").replace("- `ccl-skills-npm`", "- `other`"), { mode: 0o755 });
	const before = calls(f);
	assert.equal(go(f, "3.0.0", { yes: true }).status, "public-state-mismatch");
	assert.doesNotMatch(calls(f).slice(before.length), mutations);
});

test("the lost folder is recognized under both names that macOS gives it", (t) => {
	const platform = Object.getOwnPropertyDescriptor(process, "platform");
	t.after(() => Object.defineProperty(process, "platform", platform));
	const names = (reported, source) => namesLostFolder({ status: "unknown", marketplaceSource: null, marketplaceOutput: `Error:\n- \`ccl-skills-npm\` at ${reported}: no manifest\n` }, source);
	for (const [name, expected] of [["darwin", true], ["linux", false]]) {
		Object.defineProperty(process, "platform", { ...platform, value: name });
		assert.equal(names("/var/x/marketplace", "/private/var/x/marketplace"), expected);
		assert.equal(names("/private/var/x/marketplace", "/var/x/marketplace"), expected);
		assert.equal(names("/var/x/marketplace", "/var/x/marketplace"), true);
		assert.equal(names("/var/link/../x/marketplace", "/var/x/marketplace"), false, "only the exact path counts");
	}
});

test("a Codex failure that does not come from the lost folder is reported as before", () => {
	const f = installed("1.0.0");
	const fake = join(f.root, "bin/codex");
	writeFileSync(fake, readFileSync(fake, "utf8").replace("#!/bin/sh", "#!/bin/sh\nexit 9"), { mode: 0o755 });
	for (const command of ["doctor", "update"]) assert.equal(invoke(f, command, { yes: true }).status, "host-probe-failed");
});
