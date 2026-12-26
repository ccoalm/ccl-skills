import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { injected, installed, manifest, release, root } from "./fault-harness.mjs";
import { HEALTHY, assertHealthy, back, go, invoke } from "./way-back-harness.mjs";

/** 1.0.0 is installed again after 2.0.0. */
function wentBack() {
	const f = installed("1.0.0");
	assert.equal(go(f, "2.0.0").status, HEALTHY);
	assert.equal(go(f, "1.0.0").status, HEALTHY);
	return f;
}
test("going back keeps the version it goes back to", () => {
	const f = wentBack();
	assertHealthy(f, "1.0.0");
	assert.equal(manifest(f).previous.version, "2.0.0");
	assert.equal(go(f, "1.0.0").status, HEALTHY, "same version again");
	assertHealthy(f, "1.0.0");
});

test("an install that went back can go forward, back again and be removed", () => {
	const f = wentBack();
	assert.equal(go(f, "2.0.0", { yes: true }).status, HEALTHY);
	assertHealthy(f, "2.0.0");
	assert.equal(go(f, "1.0.0").status, HEALTHY);
	assertHealthy(f, "1.0.0");
	assert.equal(go(f, "3.0.0", { yes: true }).status, HEALTHY);
	assertHealthy(f, "3.0.0");
	assert.equal(readdirSync(join(root(f), "snapshots")).length, 2);
	assert.equal(invoke(f, "uninstall", { yes: true }).status, "uninstalled");
	assert.equal(existsSync(root(f)), false);
});

test("a third version leaves no folders that doctor would refuse", () => {
	const f = installed("1.0.0");
	go(f, "2.0.0");
	go(f, "3.0.0");
	assertHealthy(f, "3.0.0");
});

test("doctor removes empty folders that an earlier version left", () => {
	const f = installed("1.0.0");
	mkdirSync(join(root(f), ".trash-prune-old/marketplace/plugins"), { recursive: true });
	assertHealthy(f, "1.0.0");
});

test("doctor leaves a folder alone that still holds a file", () => {
	const f = installed("1.0.0"), kept = join(root(f), ".trash-prune-old");
	mkdirSync(join(kept, "empty/deeper"), { recursive: true });
	mkdirSync(join(kept, "used"));
	writeFileSync(join(kept, "used/file"), "x");
	assert.equal(invoke(f, "doctor").status, "unknown-trash");
	assert.deepEqual(readdirSync(kept, { recursive: true }).sort(), ["empty", "empty/deeper", "used", "used/file"]);
});

test("empty folders of an earlier version do not stop the same snapshot from being removed again", () => {
	const f = installed("1.0.0");
	mkdirSync(join(root(f), `.trash-prune-${manifest(f).active.snapshotHash}`, "marketplace"), { recursive: true });
	go(f, "2.0.0");
	assert.equal(go(f, "3.0.0").status, HEALTHY);
	assertHealthy(f, "3.0.0");
});

for (const [name, fail] of [
	["interrupted", (f) => go(f, "1.0.0", back, { isInterrupted: (at) => at === "after-candidate-plugin-add" })],
	["failed", (f) => {
		f.env.FAKE_COMMAND_FAILURES = `plugin add ccl-skills@ccl-skills-npm#3`;
		const result = go(f, "1.0.0");
		f.env.FAKE_COMMAND_FAILURES = "";
		return result;
	}],
])
	test(`${name} way back restores the newer version and keeps the older snapshot`, () => {
		const f = installed("1.0.0");
		go(f, "2.0.0");
		const older = join(root(f), manifest(f).previous.path);
		assert.equal(fail(f).status, "rolled-back");
		assertHealthy(f, "2.0.0");
		assert.ok(existsSync(older));
		assert.equal(go(f, "1.0.0").status, HEALTHY);
		assertHealthy(f, "1.0.0");
	});

test("an update that was rolled back can be tried again, also after an earlier version rolled it back", () => {
	const f = installed("1.0.0");
	assert.equal(go(f, "2.0.0", back, { isInterrupted: (at) => at === "after-candidate-plugin-add" }).status, "rolled-back");
	const { snapshotHash } = JSON.parse(readFileSync(join(f.assets, "release.json"), "utf8"));
	const snapshot = join(root(f), "snapshots", snapshotHash);
	assert.equal(existsSync(snapshot), false);
	mkdirSync(join(snapshot, "marketplace/plugins"), { recursive: true });
	assert.equal(go(f, "2.0.0").status, HEALTHY);
	assertHealthy(f, "2.0.0");
});

test("interruption after the commit of a way back keeps the older version", () => {
	const f = installed("1.0.0");
	go(f, "2.0.0");
	const result = go(f, "1.0.0", back, { isInterrupted: (at) => at === "after-manifest-commit" });
	assert.equal(result.code, 130);
	assert.equal(result.status, "committed");
	assertHealthy(f, "1.0.0");
});

test("a pruned snapshot whose journal is open is still finished first", () => {
	const f = installed("1.0.0");
	go(f, "2.0.0");
	assert.equal(go(f, "3.0.0", { yes: true }, injected("trash-unlink", 2)).status, "committed-stale-cleanup");
	assertHealthy(f, "3.0.0");
});
