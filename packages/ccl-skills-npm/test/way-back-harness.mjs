import assert from "node:assert/strict";
import { existsSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { invoke as invokeDurably, manifest, publicSource, release, root } from "./fault-harness.mjs";

/** These tests check which files remain, not how they reach the disk, so they skip fsync. */
export const invoke = (f, command, options = {}, context = {}) => {
	const { fs, ...rest } = typeof context.fault === "function" ? { fs: context } : context;
	return invokeDurably(f, command, options, { ...rest, fs: { fsync() {}, ...fs } });
};
export const HEALTHY = "installed-hooks-pending";
export const back = { yes: true, allowDowngrade: true };
const trash = (f) => readdirSync(root(f)).filter((name) => name.startsWith(".trash-"));
export const go = (f, version, options = back, context = {}) => {
	release(f, version);
	return invoke(f, "update", options, context);
};
export function assertHealthy(f, version) {
	const { active } = manifest(f);
	assert.equal(active.version, version);
	assert.equal(publicSource(f), join(root(f), active.path, "marketplace"));
	assert.ok(existsSync(join(root(f), active.path, active.ownedFiles[0].path)), "active snapshot exists");
	const report = invoke(f, "doctor");
	assert.equal(report.status, HEALTHY, JSON.stringify(report));
	assert.equal(report.details.version, version);
	assert.deepEqual(trash(f), []);
}
