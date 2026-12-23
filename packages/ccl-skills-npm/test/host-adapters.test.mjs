import test from "node:test";
import assert from "node:assert/strict";
import {
	chmodSync,
	cpSync,
	copyFileSync,
	existsSync,
	lstatSync,
	lutimesSync,
	mkdtempSync,
	mkdirSync,
	readFileSync,
	readdirSync,
	realpathSync,
	rmSync,
	symlinkSync,
	utimesSync,
	writeFileSync,
} from "node:fs";
import { join, resolve } from "node:path";
import { tmpdir } from "node:os";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { runClaude } from "../dist/claude-adapter.js";
import { runOpenCode } from "../dist/opencode-adapter.js";
import { runHostSequence } from "../dist/unified.js";
import { fixture as codexFixture, unpackedAssets, unpackedMode, UMASKS, UNEXPLAINED_MODES } from "./helpers.mjs";

const assets = resolve("dist/assets");

function listFiles(root, prefix = "") {
	return readdirSync(root, { withFileTypes: true }).flatMap((entry) => {
		const relative = prefix ? `${prefix}/${entry.name}` : entry.name;
		return entry.isDirectory() ? listFiles(join(root, entry.name), relative) : [relative];
	}).sort();
}

function fixture() {
	const root = mkdtempSync(join(tmpdir(), "ccl-unified-host-"));
	const home = join(root, "home"), bin = join(root, "bin"), state = join(root, "state");
	mkdirSync(home);
	mkdirSync(bin);
	mkdirSync(state);
	writeFileSync(join(bin, "opencode"), "#!/bin/sh\n[ \"$1\" = --version ] && { echo \"${FAKE_OPENCODE_VERSION:-opencode v2.4.4}\"; exit 0; }\nexit 0\n", { mode: 0o755 });
	writeFileSync(join(bin, "claude"), `#!/bin/sh
set -eu
state="$FAKE_STATE"
if [ "$1" = --version ]; then echo '2.1.233'; exit 0; fi
if [ "\${FAIL_MUTATION:-0}" = 1 ]; then
  case "$1 $2 $3" in
    'plugin uninstall '*|'plugin install '*|'plugin marketplace add'|'plugin marketplace remove') exit 9 ;;
  esac
fi
if [ "$1 $2 $3" = 'plugin marketplace list' ]; then
  if [ -f "$state/market" ]; then printf '[{"name":"ccl-skills-npm","source":"directory","path":"%s","installLocation":"%s"}]\\n' "$(cat "$state/market")" "$(cat "$state/market")"; else echo '[]'; fi
  exit 0
fi
if [ "$1 $2 $3" = 'plugin marketplace add' ]; then printf '%s' "$4" > "$state/market"; : > "$state/user-declared"; exit 0; fi
if [ "$1 $2 $3" = 'plugin marketplace remove' ]; then
  # Claude Code 2.1.354: a scoped remove drops that scope's declaration, and the
  # registration stays while the project of the working directory still declares
  # it. In the home directory, project and user settings are the same file.
  pwd -P >> "$state/remove-cwd"
  case " $* " in
    *' --scope user '*)
      [ -f "$state/user-declared" ] || { echo 'not declared in user settings' >&2; exit 1; }
      rm -f "$state/user-declared"
      if [ "$(pwd -P)" = "$(cd "$HOME" && pwd -P)" ]; then exit 0; fi ;;
  esac
  rm -f "$state/market" "$state/user-declared"; exit 0
fi
if [ "$1 $2" = 'plugin list' ]; then
  if [ -f "$state/plugin" ]; then echo '[{"id":"ccl-skills@ccl-skills-npm","scope":"user","enabled":true}]'; else echo '[]'; fi
  exit 0
fi
if [ "$1 $2" = 'plugin install' ]; then : > "$state/plugin"; exit 0; fi
if [ "$1 $2" = 'plugin uninstall' ]; then rm -f "$state/plugin"; exit 0; fi
exit 2
`, { mode: 0o755 });
	return {
		root,
		home,
		state,
		env: { ...process.env, HOME: home, PATH: `${bin}:${process.env.PATH}`, FAKE_STATE: state },
	};
}

test("Claude local marketplace lifecycle is self-contained", () => {
	const f = fixture(), context = { home: f.home, assets, env: f.env };
	let result = runClaude("install", {}, context);
	assert.equal(result.status, "installed", result.message);
	const market = readFileSync(join(f.state, "market"), "utf8");
	assert.match(market, new RegExp(`^${f.home.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`));
	assert.equal(existsSync(join(f.state, "plugin")), true);
	result = runClaude("doctor", {}, context);
	assert.equal(result.status, "healthy");
	result = runClaude("uninstall", {}, context);
	assert.equal(result.status, "dry-run");
	assert.equal(existsSync(join(f.state, "plugin")), true);
	result = runClaude("uninstall", { yes: true }, context);
	assert.equal(result.status, "uninstalled", result.message);
	assert.equal(existsSync(join(f.state, "plugin")), false);
});

// The adapter's child process inherits the working directory, so run it in one.
function claudeFrom(cwd, f, command) {
	const script = `import { runClaude } from ${JSON.stringify(resolve("dist/claude-adapter.js"))};
console.log(JSON.stringify(runClaude(${JSON.stringify(command)}, { yes: true }, { home: ${JSON.stringify(f.home)}, assets: ${JSON.stringify(assets)} })));`;
	const run = spawnSync(process.execPath, ["--input-type=module", "-e", script], { cwd, env: f.env, encoding: "utf8" });
	assert.equal(run.status, 0, run.stderr);
	return JSON.parse(run.stdout);
}

test("Claude uninstall started in the home directory clears the marketplace registration", () => {
	const f = fixture();
	assert.equal(claudeFrom(f.home, f, "install").status, "installed");
	const result = claudeFrom(f.home, f, "uninstall");
	assert.equal(result.status, "uninstalled", result.message);
	assert.equal(existsSync(join(f.state, "market")), false);
	assert.equal(existsSync(join(f.home, ".claude/ccl-skills-npm")), false);
});

test("Claude uninstall recovers a registration that an earlier uninstall left behind", () => {
	const f = fixture();
	assert.equal(claudeFrom(f.root, f, "install").status, "installed");
	// State after the partial uninstall of 0.27.0: registered, declared nowhere.
	rmSync(join(f.state, "user-declared"));
	rmSync(join(f.state, "plugin"));
	const result = claudeFrom(f.root, f, "uninstall");
	assert.equal(result.status, "uninstalled", result.message);
	assert.equal(existsSync(join(f.state, "market")), false);
});

test("Claude marketplace removal never runs in the caller's project", () => {
	const f = fixture(), project = join(f.root, "project");
	mkdirSync(project);
	assert.equal(claudeFrom(project, f, "install").status, "installed");
	assert.equal(claudeFrom(project, f, "uninstall").status, "uninstalled");
	const directories = readFileSync(join(f.state, "remove-cwd"), "utf8").trim().split("\n");
	assert.deepEqual(directories, [join(realpathSync(f.home), ".claude/ccl-skills-npm")]);
});

for (const umask of UMASKS) test(`Claude installs a package npm unpacked under umask ${umask.toString(8)}`, () => {
	const f = fixture(), context = { home: f.home, assets: unpackedAssets(f.root, umask), env: f.env };
	const result = runClaude("install", {}, context);
	assert.equal(result.status, "installed", result.message);
	assert.equal(runClaude("doctor", {}, context).status, "healthy");
	const [hash] = readdirSync(join(f.home, ".claude/ccl-skills-npm/snapshots")).filter((name) => /^[0-9a-f]{64}$/.test(name));
	const skill = join(f.home, ".claude/ccl-skills-npm/snapshots", hash, "marketplace/plugins/ccl-skills/skills/product-rd-workflow/SKILL.md");
	assert.equal(lstatSync(skill).mode & 0o777, 0o644);
	// Setting modes from the release must not hide a later change to them.
	chmodSync(skill, 0o600);
	assert.equal(runClaude("doctor", {}, context).status, "owned-drift");
});

test("Claude refuses a package whose content differs from its release, whatever its modes", () => {
	const f = fixture(), target = unpackedAssets(f.root, 0o077);
	writeFileSync(join(target, "marketplace/plugins/ccl-skills/skills/product-rd-workflow/SKILL.md"), "changed");
	const result = runClaude("install", {}, { home: f.home, assets: target, env: f.env });
	assert.equal(result.status, "safety-refusal");
	assert.match(result.message, /hash mismatch/);
	assert.equal(existsSync(join(f.state, "market")), false);
});

for (const [name, path, mode] of UNEXPLAINED_MODES) test(`Claude refuses a package with ${name}`, () => {
	const f = fixture(), target = unpackedAssets(f.root, 0o022);
	chmodSync(join(target, "marketplace/plugins/ccl-skills", path), mode);
	const result = runClaude("install", {}, { home: f.home, assets: target, env: f.env });
	assert.equal(result.status, "safety-refusal", result.message);
	assert.match(result.message, /mode mismatch/);
	assert.equal(existsSync(join(f.state, "market")), false);
});

test("Claude accepts the canonical macOS private-path alias", {
	skip: process.platform !== "darwin",
}, () => {
	const f = fixture(), context = { home: f.home, assets, env: f.env };
	assert.equal(runClaude("install", {}, context).status, "installed");
	const market = readFileSync(join(f.state, "market"), "utf8"), alias = market.startsWith("/private/var/") ? market.slice(8) : `/private${market}`;
	writeFileSync(join(f.state, "market"), alias);
	assert.equal(runClaude("doctor", {}, context).status, "healthy");
});

test("Claude keeps superseded npm snapshots for running sessions until a grace period passes", () => {
	const f = fixture();
	function versionedAssets(version) {
		const target = join(f.root, `assets-${version}`);
		cpSync(assets, target, { recursive: true });
		const releasePath = join(target, "release.json"), release = JSON.parse(readFileSync(releasePath, "utf8"));
		release.version = version;
		release.snapshotHash = createHash("sha256").update(JSON.stringify({ version, files: release.files })).digest("hex");
		writeFileSync(releasePath, `${JSON.stringify(release, null, 2)}\n`);
		return { target, hash: release.snapshotHash };
	}
	const [v1, v2, v3, v4, v5] = ["1.0.0", "2.0.0", "3.0.0", "4.0.0", "5.0.0"].map(versionedAssets);
	const snapshots = join(f.home, ".claude/ccl-skills-npm/snapshots"), ledgerPath = join(snapshots, ".retired.json");
	const present = () => readdirSync(snapshots).filter((name) => !name.startsWith(".")).sort();
	const ledger = () => JSON.parse(readFileSync(ledgerPath, "utf8"));
	const update = (v) => assert.equal(runClaude("update", { yes: true }, { home: f.home, assets: v.target, env: f.env }).status, "updated");
	const day = 24 * 60 * 60 * 1000, old = Date.now() - 8 * day, oldDate = new Date(old);
	assert.equal(runClaude("install", {}, { home: f.home, assets: v1.target, env: f.env }).status, "installed");
	update(v2);
	// Directory age is not a retirement time: v1 was installed long ago.
	utimesSync(join(snapshots, v1.hash), oldDate, oldDate);
	// The retirement record can be lost after the manifest commit (crash, failed
	// write) or be unreadable: an unrecorded snapshot counts as retired now.
	writeFileSync(ledgerPath, "{not json");
	const beforeRetire = Date.now();
	update(v3);
	assert.deepEqual(present(), [v1.hash, v2.hash, v3.hash].sort());
	assert.deepEqual(Object.keys(ledger()), [v1.hash]);
	assert.ok(ledger()[v1.hash] >= beforeRetire);
	// The current and previous snapshots are never removed, however old their
	// record; a record dated after the clock (clock set back) keeps its snapshot;
	// a non-directory or symlink with a snapshot name is never touched.
	const link = "e".repeat(64), file = "f".repeat(64), future = Date.now() + 30 * day;
	symlinkSync(v3.hash, join(snapshots, link));
	writeFileSync(join(snapshots, file), "not a snapshot");
	for (const name of [link, file]) lutimesSync(join(snapshots, name), oldDate, oldDate);
	writeFileSync(ledgerPath, JSON.stringify({ [v1.hash]: future, [v2.hash]: old, [v3.hash]: old, [link]: old, [file]: old }));
	update(v4);
	assert.deepEqual(present(), [v1.hash, v2.hash, v3.hash, v4.hash, link, file].sort());
	assert.equal(lstatSync(join(snapshots, link)).isSymbolicLink(), true);
	// v2 left the previous slot now; its stale record from when it was kept does not carry over,
	// while v1's existing unexpired retirement timestamp survives unchanged.
	assert.deepEqual(Object.keys(ledger()).sort(), [v1.hash, v2.hash].sort());
	assert.equal(ledger()[v1.hash], future);
	assert.ok(ledger()[v2.hash] >= beforeRetire);
	// A symlinked ledger is never followed: forged external timestamps cannot expire v2 early.
	const forged = join(f.root, "forged-retired.json");
	writeFileSync(forged, JSON.stringify({ [v1.hash]: old, [v2.hash]: old }));
	rmSync(ledgerPath, { force: true });
	symlinkSync(forged, ledgerPath);
	const [v6] = ["6.0.0"].map(versionedAssets);
	update(v5);
	assert.equal(lstatSync(ledgerPath).isSymbolicLink(), false);
	assert.deepEqual(present(), [v1.hash, v2.hash, v3.hash, v4.hash, v5.hash, link, file].sort());
	// Only a regular ledger record retired longer than the grace period is removed;
	// v2 lost its record, so it counts as retired now and stays.
	utimesSync(join(snapshots, v2.hash), oldDate, oldDate);
	writeFileSync(ledgerPath, JSON.stringify({ [v1.hash]: old }));
	update(v6);
	assert.deepEqual(present(), [v2.hash, v3.hash, v4.hash, v5.hash, v6.hash, link, file].sort());
	assert.deepEqual(Object.keys(ledger()).sort(), [v2.hash, v3.hash, v4.hash].sort());
	assert.equal(runClaude("doctor", {}, { home: f.home, assets: v6.target, env: f.env }).status, "healthy");
});

test("Claude serializes mutating operations with a managed lock while keeping doctor and dry-runs non-blocking", () => {
	const f = fixture();
	function versionedAssets(version) {
		const target = join(f.root, `assets-${version}`);
		cpSync(assets, target, { recursive: true });
		const releasePath = join(target, "release.json"), release = JSON.parse(readFileSync(releasePath, "utf8"));
		release.version = version;
		release.snapshotHash = createHash("sha256").update(JSON.stringify({ version, files: release.files })).digest("hex");
		writeFileSync(releasePath, `${JSON.stringify(release, null, 2)}\n`);
		return target;
	}
	const v1 = versionedAssets("1.0.0"), v2 = versionedAssets("2.0.0");
	const lockPath = join(f.home, ".claude/ccl-skills-npm.lock");
	assert.equal(runClaude("install", {}, { home: f.home, assets: v1, env: f.env }).status, "installed");
	assert.equal(existsSync(lockPath), false);
	writeFileSync(lockPath, "held\n");
	assert.equal(runClaude("doctor", {}, { home: f.home, assets: v1, env: f.env }).status, "healthy");
	assert.equal(runClaude("update", {}, { home: f.home, assets: v2, env: f.env }).status, "dry-run");
	assert.equal(runClaude("uninstall", {}, { home: f.home, assets: v1, env: f.env }).status, "dry-run");
	const contendedUpdate = runClaude("update", { yes: true }, { home: f.home, assets: v2, env: f.env });
	assert.equal(contendedUpdate.code, 3);
	assert.equal(contendedUpdate.status, "lock-contended");
	const contendedUninstall = runClaude("uninstall", { yes: true }, { home: f.home, assets: v1, env: f.env });
	assert.equal(contendedUninstall.code, 3);
	assert.equal(contendedUninstall.status, "lock-contended");
	rmSync(lockPath);
	assert.equal(runClaude("update", { yes: true }, { home: f.home, assets: v2, env: f.env }).status, "updated");
	assert.equal(existsSync(lockPath), false);
});

test("Claude refuses an unowned npm marketplace before mutation", () => {
	const f = fixture(), foreign = join(f.root, "foreign-marketplace");
	writeFileSync(join(f.state, "market"), foreign);
	const result = runClaude("install", {}, { home: f.home, assets, env: f.env });
	assert.equal(result.status, "unowned-registration");
	assert.equal(readFileSync(join(f.state, "market"), "utf8"), foreign);
	assert.equal(existsSync(join(f.state, "plugin")), false);
});

test("Claude refuses a symlinked snapshots directory before mutation", () => {
	const f = fixture(), outside = join(f.root, "outside"), managed = join(f.home, ".claude/ccl-skills-npm");
	mkdirSync(outside);
	mkdirSync(managed, { recursive: true });
	symlinkSync(outside, join(managed, "snapshots"));
	const result = runClaude("install", {}, { home: f.home, assets, env: f.env });
	assert.equal(result.status, "safety-refusal");
	assert.deepEqual(readdirSync(outside), []);
	assert.equal(existsSync(join(f.state, "plugin")), false);
});

test("Claude reports a missing CLI as host-missing", () => {
	const f = fixture(), emptyBin = join(f.root, "empty-bin");
	mkdirSync(emptyBin);
	const result = runClaude("install", {}, { home: f.home, assets, env: { ...f.env, PATH: emptyBin } });
	assert.equal(result.code, 4);
	assert.equal(result.status, "host-missing");
});

test("OpenCode installs bundled skills and preserves shared files on uninstall", () => {
	const f = fixture(), context = { home: f.home, assets, env: f.env };
	let result = runOpenCode("install", {}, context);
	assert.equal(result.status, "installed", result.message);
	const skills = join(f.home, ".config/opencode/skills");
	const bundledSkills = join(assets, "marketplace/plugins/ccl-skills/skills"),
		expectedSkillCount = readdirSync(bundledSkills, { withFileTypes: true })
			.filter((entry) => entry.isDirectory() && existsSync(join(bundledSkills, entry.name, "SKILL.md"))).length;
	assert.equal(readdirSync(skills, { withFileTypes: true }).filter((entry) => entry.isDirectory()).length, expectedSkillCount);
	const sample = join(skills, "product-rd-workflow/SKILL.md");
	assert.equal(readFileSync(sample, "utf8"), readFileSync(join(assets, "marketplace/plugins/ccl-skills/skills/product-rd-workflow/SKILL.md"), "utf8"));
	const runtime = join(f.home, ".config/opencode/ccl-skills/runtime");
	const pluginAssets = join(assets, "marketplace/plugins/ccl-skills");
	const expectedRuntimeFiles = [
		"hooks/hazard_cards.py",
		"hooks/hooks.json",
		"hooks/host-input.py",
		"hooks/host_input_paths.py",
		"hooks/host_input_prose.py",
		"hooks/host_input_records.py",
		"hooks/skill-loading.py",
		"hooks/merge-guard-grant.py",
		...readdirSync(join(pluginAssets, "hooks"), { withFileTypes: true })
			.filter((entry) => entry.isFile() && entry.name.endsWith(".sh") && !entry.name.startsWith("test_"))
			.map((entry) => `hooks/${entry.name}`),
		"scripts/owner-dispatch/owner-dispatch.sh",
		"agent-context/session-start.md",
		"agent-context/session-policy.md",
		"agent-context/stop-recheck.md",
		"agent-context/subagent-start.md",
	].sort();
	assert.deepEqual(listFiles(runtime), expectedRuntimeFiles, "OpenCode runtime closure must be exact");
	for (const path of expectedRuntimeFiles) {
		assert.equal(
			readFileSync(join(runtime, path), "utf8"),
			readFileSync(join(pluginAssets, path), "utf8"),
			`OpenCode runtime asset drifted: ${path}`,
		);
	}
	const data = join(f.home, ".config/opencode/ccl-skills");
	assert.equal(readFileSync(join(data, "bootstrap.md"), "utf8"), readFileSync(join(pluginAssets, "agent-context/session-start.md"), "utf8"));
	assert.match(readFileSync(join(data, "bootstrap.md"), "utf8"), /\[session-policy\.md\]\(session-policy\.md\)/);
	assert.equal(readFileSync(join(data, "session-policy.md"), "utf8"), readFileSync(join(pluginAssets, "agent-context/session-policy.md"), "utf8"));
	const manifest = JSON.parse(readFileSync(join(f.home, ".config/opencode/ccl-skills-npm/install-manifest.json"), "utf8"));
	for (const destination of ["ccl-skills/session-policy.md", "ccl-skills/runtime/hooks/hazard_cards.py", "ccl-skills/runtime/hooks/host-input.py", "ccl-skills/runtime/hooks/skill-loading.py", "ccl-skills/runtime/hooks/skill-context-compact.sh", "ccl-skills/runtime/agent-context/session-policy.md"]) {
		assert.equal(manifest.entries.filter((entry) => entry.destination === destination).length, 1, `Missing owned runtime asset: ${destination}`);
	}
	assert.equal(runOpenCode("doctor", {}, context).status, "healthy");
	const project = join(f.root, "protected"), env = { ...f.env, GIT_CONFIG_GLOBAL: "/dev/null", GIT_CONFIG_SYSTEM: "/dev/null" };
	assert.equal(spawnSync("git", ["init", "-q", project], { env }).status, 0);
	writeFileSync(join(project, ".worktree-only"), "");
	const denied = spawnSync("bash", [join(runtime, "hooks/guard-edit-isolation.sh")], {
		env, encoding: "utf8", input: JSON.stringify({ tool_name: "apply_patch", cwd: project, tool_input: {
			command: "*** Begin Patch\n*** Add File: blocked.py\n+x\n*** End Patch",
		} }),
	});
	assert.equal(denied.status, 0, denied.stderr);
	const verdict = JSON.parse(denied.stdout).hookSpecificOutput;
	assert.equal(verdict.permissionDecision, "deny");
	assert.match(verdict.permissionDecisionReason, /\.worktree-only/);
	const startup = spawnSync("bash", [join(runtime, "hooks/session-start.sh")], { env, input: "{}", encoding: "utf8" });
	assert.equal(startup.status, 0, startup.stderr);
	assert.ok(JSON.parse(startup.stdout).hookSpecificOutput.additionalContext.includes(join(runtime, "agent-context/session-policy.md")), "Installed startup must expose its installed policy path");
	result = runOpenCode("uninstall", { yes: true }, context);
	assert.equal(result.status, "uninstalled-shared-retained", result.message);
	assert.equal(existsSync(sample), true);
	assert.equal(existsSync(join(runtime, "hooks/hooks.json")), true);
	assert.equal(existsSync(join(runtime, "hooks/hazard_cards.py")), true);
	assert.equal(existsSync(join(runtime, "hooks/host-input.py")), true);
	assert.equal(existsSync(join(runtime, "hooks/skill-loading.py")), true);
	assert.equal(existsSync(join(data, "session-policy.md")), true);
	assert.equal(existsSync(join(f.home, ".config/opencode/ccl-skills-npm")), false);
});

for (const umask of UMASKS) test(`OpenCode installs a package npm unpacked under umask ${umask.toString(8)}`, () => {
	const f = fixture(), context = { home: f.home, assets: unpackedAssets(f.root, umask), env: f.env };
	const result = runOpenCode("install", {}, context), base = join(f.home, ".config/opencode");
	assert.equal(result.status, "installed", result.message);
	const doctor = runOpenCode("doctor", {}, context);
	assert.equal(doctor.status, "healthy", doctor.message);
	const { entries } = JSON.parse(readFileSync(join(base, "ccl-skills-npm/install-manifest.json"), "utf8"));
	assert.deepEqual([...new Set(entries.map((entry) => entry.mode))].sort(), [0o644, 0o755]);
	for (const entry of entries) assert.equal(lstatSync(join(base, entry.destination)).mode & 0o777, entry.mode, entry.destination);
	assert.equal(runOpenCode("uninstall", { yes: true }, context).status, "uninstalled-shared-retained");
});

for (const [name, path, mode] of UNEXPLAINED_MODES) test(`OpenCode refuses a package with ${name}`, () => {
	const f = fixture(), target = unpackedAssets(f.root, 0o022);
	chmodSync(join(target, "marketplace/plugins/ccl-skills", path), mode);
	const result = runOpenCode("install", {}, { home: f.home, assets: target, env: f.env });
	assert.equal(result.status, "safety-refusal", result.message);
	assert.match(result.message, /unsafe source mode/);
	assert.equal(existsSync(join(f.home, ".config/opencode/skills")), false);
});

test("OpenCode installs an override checked out under another umask and refuses a world-writable one", () => {
	const f = fixture(), target = unpackedAssets(f.root, 0o002), checkout = join(target, "marketplace/plugins/ccl-skills");
	const context = { home: f.home, assets, env: { ...f.env, CCL_SKILLS_REPO: checkout } };
	const skill = join(checkout, "skills/product-rd-workflow/SKILL.md");
	chmodSync(skill, 0o666);
	assert.equal(runOpenCode("install", {}, context).status, "invalid-source-override");
	chmodSync(skill, 0o664);
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	assert.equal(runOpenCode("doctor", {}, context).status, "healthy");
});

// 0.27.0 recorded the modes npm had unpacked and then refused its own manifest.
function asRecordedBy0270(f, umask) {
	const base = join(f.home, ".config/opencode"), path = join(base, "ccl-skills-npm/install-manifest.json");
	const manifest = JSON.parse(readFileSync(path, "utf8"));
	for (const entry of manifest.entries) {
		entry.mode = unpackedMode(entry.mode, umask);
		chmodSync(join(base, entry.destination), entry.mode);
	}
	writeFileSync(path, JSON.stringify(manifest));
	return { base, path, manifest };
}

for (const umask of UMASKS) test(`OpenCode recovers an install recorded with umask ${umask.toString(8)} modes`, () => {
	const f = fixture(), context = { home: f.home, assets, env: f.env };
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	const { base, path, manifest } = asRecordedBy0270(f, umask);
	assert.equal(runOpenCode("doctor", {}, context).status, "healthy");
	const skill = join(base, "skills/product-rd-workflow/SKILL.md"), recorded = lstatSync(skill).mode & 0o777;
	chmodSync(skill, 0o755);
	assert.equal(runOpenCode("doctor", {}, context).status, "shared-drift", "a mode the manifest did not record is still drift");
	chmodSync(skill, recorded);
	// An older package had another snapshot hash.
	const old = "a".repeat(64), snapshots = join(base, "ccl-skills-npm/snapshots");
	cpSync(join(snapshots, manifest.snapshotHash), join(snapshots, old), { recursive: true });
	writeFileSync(path, JSON.stringify({ ...manifest, snapshotHash: old, snapshot: `snapshots/${old}/source` }));
	const updated = runOpenCode("update", { yes: true }, context);
	assert.equal(updated.status, "updated", updated.message);
	assert.equal(lstatSync(skill).mode & 0o777, 0o644);
	asRecordedBy0270(f, umask);
	assert.equal(runOpenCode("uninstall", { yes: true }, context).status, "uninstalled-shared-retained");
});

test("OpenCode rejects a manifest mode no install could have recorded", () => {
	for (const mode of [0o646, 0o777, 0o444, 0o655, 0o4755, -1, 420.5, 2 ** 32 + 0o644, "644"]) {
		const f = fixture(), context = { home: f.home, assets, env: f.env };
		assert.equal(runOpenCode("install", {}, context).status, "installed");
		const path = join(f.home, ".config/opencode/ccl-skills-npm/install-manifest.json"), manifest = JSON.parse(readFileSync(path, "utf8"));
		manifest.entries[0].mode = mode;
		writeFileSync(path, JSON.stringify(manifest));
		const result = runOpenCode("doctor", {}, context);
		assert.equal(result.status, "safety-refusal", String(mode));
		assert.match(result.message, /invalid OpenCode manifest entry/);
	}
});

test("OpenCode refuses symlinked shared parents before writing outside its base", () => {
	const f = fixture(), base = join(f.home, ".config/opencode"), outside = join(f.root, "outside");
	mkdirSync(base, { recursive: true });
	mkdirSync(outside);
	symlinkSync(outside, join(base, "skills"));
	const result = runOpenCode("install", {}, { home: f.home, assets, env: f.env });
	assert.equal(result.code, 3);
	assert.equal(result.status, "collision");
	assert.deepEqual(readdirSync(outside), []);
	assert.equal(existsSync(join(base, "plugins/ccl-skills.ts")), false);
});

test("OpenCode refuses a symlinked snapshots directory before writing outside its root", (t) => {
	const f = fixture(), base = join(f.home, ".config/opencode"), managed = join(base, "ccl-skills-npm"), outside = join(f.root, "outside");
	t.after(() => rmSync(f.root, { recursive: true, force: true }));
	mkdirSync(managed, { recursive: true });
	mkdirSync(outside);
	symlinkSync(outside, join(managed, "snapshots"));
	const context = { home: f.home, assets, env: f.env }, result = runOpenCode("install", {}, context);
	assert.equal(result.code, 3, result.message);
	assert.equal(result.status, "safety-refusal");
	assert.deepEqual(readdirSync(outside), []);
	assert.equal(existsSync(join(managed, "install-manifest.json")), false);
	assert.equal(existsSync(join(base, "plugins/ccl-skills.ts")), false);
	rmSync(join(managed, "snapshots"));
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	assert.deepEqual(readdirSync(outside), []);
});

test("OpenCode doctor reports every changed content path without changing modes or entry sets", (t) => {
	const f = fixture(), base = join(f.home, ".config/opencode"), context = { home: f.home, assets, env: f.env };
	t.after(() => rmSync(f.root, { recursive: true, force: true }));
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	assert.equal(runOpenCode("doctor", {}, context).status, "healthy");
	const changed = ["ccl-skills/bootstrap.md", "ccl-skills/session-policy.md", "plugins/ccl-skills.ts"];
	const modes = changed.map((path) => lstatSync(join(base, path)).mode);
	const files = listFiles(base), manifestPath = join(base, "ccl-skills-npm/install-manifest.json"), manifest = readFileSync(manifestPath, "utf8");
	for (const path of changed) writeFileSync(join(base, path), `changed content for ${path}\n`);
	assert.deepEqual(changed.map((path) => lstatSync(join(base, path)).mode), modes);
	assert.deepEqual(listFiles(base), files);
	for (const command of ["doctor", "install", "update"]) {
		const result = runOpenCode(command, {}, context);
		assert.equal(result.code, 3, result.message);
		assert.equal(result.status, "shared-drift");
		assert.deepEqual(result.details.drift, changed);
	}
	assert.equal(readFileSync(manifestPath, "utf8"), manifest);
});

for (const [drift, expectedPaths, hasReason] of [
	["mode", ["skills/product-rd-workflow/SKILL.md"], false],
	["extra-file", ["skills/product-rd-workflow"], false],
	["symlink-parent", [], true],
]) {
	test(`OpenCode doctor and same-snapshot reentry reject ${drift} ownership drift`, (t) => {
		const f = fixture(), base = join(f.home, ".config/opencode"), skill = join(base, "skills/product-rd-workflow");
		t.after(() => rmSync(f.root, { recursive: true, force: true }));
		const context = { home: f.home, assets, env: f.env };
		assert.equal(runOpenCode("install", {}, context).status, "installed");
		for (const command of ["doctor", "install", "update"]) assert.equal(runOpenCode(command, {}, context).status, "healthy");
		const manifestPath = join(base, "ccl-skills-npm/install-manifest.json"), manifest = readFileSync(manifestPath, "utf8");
		if (drift === "mode") chmodSync(join(skill, "SKILL.md"), 0o755);
		else if (drift === "extra-file") writeFileSync(join(skill, "unowned.txt"), "user-owned extra file\n");
		else {
			const outside = join(f.root, "outside");
			cpSync(skill, outside, { recursive: true });
			rmSync(skill, { recursive: true });
			symlinkSync(outside, skill);
		}
		for (const command of ["doctor", "install", "update"]) {
			const result = runOpenCode(command, {}, context);
			assert.equal(result.code, 3, result.message);
			assert.equal(result.status, "shared-drift");
			assert.deepEqual(result.details.drift, expectedPaths);
			assert.equal("reason" in result.details, hasReason);
		}
		assert.equal(readFileSync(manifestPath, "utf8"), manifest);
		if (drift === "mode") assert.equal(lstatSync(join(skill, "SKILL.md")).mode & 0o777, 0o755);
		if (drift === "extra-file") assert.equal(readFileSync(join(skill, "unowned.txt"), "utf8"), "user-owned extra file\n");
		if (drift === "symlink-parent") assert.equal(lstatSync(skill).isSymbolicLink(), true);
	});
}

test("Claude and OpenCode fail closed when HOME is unavailable", () => {
	const f = fixture(), env = { PATH: f.env.PATH, FAKE_STATE: f.state };
	for (const result of [
		runClaude("install", {}, { assets, env }),
		runOpenCode("install", {}, { assets, env }),
	]) {
		assert.equal(result.code, 3);
		assert.equal(result.status, "safety-refusal");
		assert.match(result.message, /HOME is not set/);
	}
});

test("Claude and OpenCode honor interruption before public mutation", () => {
	for (const run of [runClaude, runOpenCode]) {
		const f = fixture(), result = run("install", {}, {
			home: f.home,
			assets,
			env: f.env,
			isInterrupted: () => true,
		});
		assert.equal(result.code, 130, result.message);
		assert.equal(result.interrupted, true);
		assert.equal(existsSync(join(f.state, "plugin")), false);
		assert.equal(existsSync(join(f.home, ".config/opencode/plugins/ccl-skills.ts")), false);
	}
});

test("Claude rolls back when interrupted after registration but before its manifest commit", () => {
	const f = fixture();
	let checks = 0;
	const result = runClaude("install", {}, {
		home: f.home,
		assets,
		env: f.env,
		isInterrupted: () => ++checks === 3,
	});
	assert.equal(result.code, 130, result.message);
	assert.equal(result.interrupted, true);
	assert.equal(existsSync(join(f.state, "plugin")), false);
	assert.equal(existsSync(join(f.state, "market")), false);
	assert.equal(existsSync(join(f.home, ".claude/ccl-skills-npm/install-manifest.json")), false);
});

test("Claude interruption before update mutation never enters rollback", () => {
	const f = fixture(), nextAssets = join(f.root, "claude-next-assets");
	cpSync(assets, nextAssets, { recursive: true });
	const releasePath = join(nextAssets, "release.json"), release = JSON.parse(readFileSync(releasePath, "utf8"));
	release.version = "2.0.0";
	release.snapshotHash = createHash("sha256").update(JSON.stringify({ version: release.version, files: release.files })).digest("hex");
	writeFileSync(releasePath, `${JSON.stringify(release, null, 2)}\n`);
	assert.equal(runClaude("install", {}, { home: f.home, assets, env: f.env }).status, "installed");
	const result = runClaude("update", { yes: true }, {
		home: f.home,
		assets: nextAssets,
		env: { ...f.env, FAIL_MUTATION: "1" },
		isInterrupted: () => true,
	});
	assert.equal(result.code, 130, result.message);
	assert.equal(result.status, "interrupted");
	assert.equal(existsSync(join(f.state, "plugin")), true);
});

test("OpenCode rolls back shared writes when interruption arrives mid-copy", () => {
	const f = fixture();
	let checks = 0;
	const result = runOpenCode("install", {}, {
		home: f.home,
		assets,
		env: f.env,
		isInterrupted: () => ++checks === 2,
	});
	assert.equal(result.code, 130, result.message);
	assert.equal(result.interrupted, true);
	assert.equal(existsSync(join(f.home, ".config/opencode/plugins/ccl-skills.ts")), false);
	assert.equal(existsSync(join(f.home, ".config/opencode/ccl-skills-npm/install-manifest.json")), false);
	const retry = runOpenCode("install", {}, { home: f.home, assets, env: f.env });
	assert.equal(retry.status, "installed", retry.message);
});

test("OpenCode removes a failed per-file temp and permits an immediate retry", () => {
	const f = fixture(), context = {
		home: f.home,
		assets,
		env: f.env,
		copyShared(from, to) {
			copyFileSync(from, to);
			throw new Error("injected temp-file failure");
		},
	};
	const failed = runOpenCode("install", {}, context);
	assert.equal(failed.code, 5);
	const retry = runOpenCode("install", {}, { home: f.home, assets, env: f.env });
	assert.equal(retry.status, "installed", retry.message);
});

test("OpenCode installs an override checkout that predates the optional hazard-card helper", (t) => {
	const f = fixture(), override = join(f.root, "checkout");
	t.after(() => rmSync(f.root, { recursive: true, force: true }));
	cpSync(join(assets, "marketplace/plugins/ccl-skills"), override, { recursive: true });
	rmSync(join(override, "hooks/hazard_cards.py"));
	const result = runOpenCode("install", {}, { home: f.home, assets, env: { ...f.env, CCL_SKILLS_REPO: override } });
	assert.equal(result.status, "installed", result.message);
	assert.equal(existsSync(join(f.home, ".config/opencode/ccl-skills/runtime/hooks/hazard_cards.py")), false);
	assert.equal(existsSync(join(f.home, ".config/opencode/ccl-skills/runtime/hooks/skill-loading.py")), true);
});

test("OpenCode installs an override whose hook predates the Stop rules file", (t) => {
	const f = fixture(), override = join(f.root, "checkout");
	t.after(() => rmSync(f.root, { recursive: true, force: true }));
	cpSync(join(assets, "marketplace/plugins/ccl-skills"), override, { recursive: true });
	rmSync(join(override, "agent-context/stop-recheck.md"));
	const hook = join(override, "hooks/host-input.py");
	writeFileSync(hook, readFileSync(hook, "utf8").replaceAll("stop-recheck.md", "inline rules"));
	const result = runOpenCode("install", {}, { home: f.home, assets, env: { ...f.env, CCL_SKILLS_REPO: override } });
	assert.equal(result.status, "installed", result.message);
	assert.equal(existsSync(join(f.home, ".config/opencode/ccl-skills/runtime/agent-context/stop-recheck.md")), false);
});

test("OpenCode installs an override whose merge guard still uses the shell grant module", (t) => {
	const f = fixture(), override = join(f.root, "checkout");
	t.after(() => rmSync(f.root, { recursive: true, force: true }));
	cpSync(join(assets, "marketplace/plugins/ccl-skills"), override, { recursive: true });
	const hook = join(override, "hooks/guard-merge-authorization.sh");
	writeFileSync(hook, readFileSync(hook, "utf8").replaceAll("merge-guard-grant.py", "merge-guard-grant.sh"));
	const context = { home: f.home, assets, env: { ...f.env, CCL_SKILLS_REPO: override } };
	assert.equal(runOpenCode("install", {}, context).status, "invalid-source-override");
	writeFileSync(join(override, "hooks/merge-guard-grant.sh"), "# synthetic merge module\n");
	rmSync(join(override, "hooks/merge-guard-grant.py"));
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	assert.equal(existsSync(join(f.home, ".config/opencode/ccl-skills/runtime/hooks/merge-guard-grant.sh")), true);
});

test("OpenCode update refuses a retired skill with a symlinked parent before deleting external files", (t) => {
	const f = fixture(), override = join(f.root, "checkout"), outside = join(f.root, "outside");
	t.after(() => rmSync(f.root, { recursive: true, force: true }));
	cpSync(join(assets, "marketplace/plugins/ccl-skills"), override, { recursive: true });
	mkdirSync(join(override, "skills/synthetic"), { recursive: true });
	writeFileSync(join(override, "skills/synthetic/SKILL.md"), "retain this external file\n");
	const context = { home: f.home, assets, env: { ...f.env, CCL_SKILLS_REPO: override } };
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	const base = join(f.home, ".config/opencode"), installed = join(base, "skills/synthetic"), manifestPath = join(base, "ccl-skills-npm/install-manifest.json");
	const manifest = readFileSync(manifestPath, "utf8");
	cpSync(installed, outside, { recursive: true });
	rmSync(installed, { recursive: true });
	symlinkSync(outside, installed);
	rmSync(join(override, "skills/synthetic"), { recursive: true });
	const results = [runOpenCode("update", {}, context), runOpenCode("update", { yes: true }, context)];
	assert.equal(existsSync(join(outside, "SKILL.md")), true, "retired skill must not delete through an external parent");
	assert.equal(readFileSync(join(outside, "SKILL.md"), "utf8"), "retain this external file\n");
	assert.equal(readFileSync(manifestPath, "utf8"), manifest);
	for (const result of results) {
		assert.equal(result.code, 3, result.message);
		assert.equal(result.status, "collision");
	}
	assert.equal(lstatSync(installed).isSymbolicLink(), true);
});

test("OpenCode update removes dropped owned files and superseded snapshots", () => {
	const f = fixture(), override = join(f.root, "checkout"), synthetic = join(override, "skills/synthetic/SKILL.md");
	cpSync(join(assets, "marketplace/plugins/ccl-skills"), override, { recursive: true });
	mkdirSync(join(override, "skills/synthetic"), { recursive: true });
	writeFileSync(synthetic, "first\n");
	const context = { home: f.home, assets, env: { ...f.env, CCL_SKILLS_REPO: override } };
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	const installed = join(f.home, ".config/opencode/skills/synthetic/SKILL.md");
	assert.equal(existsSync(installed), true);
	rmSync(synthetic);
	let result = runOpenCode("update", { yes: true }, context);
	assert.equal(result.status, "updated", result.message);
	assert.equal(existsSync(installed), false);
	writeFileSync(join(override, "skills/product-rd-workflow/SKILL.md"), "third snapshot\n");
	result = runOpenCode("update", { yes: true }, context);
	assert.equal(result.status, "updated", result.message);
	const snapshots = join(f.home, ".config/opencode/ccl-skills-npm/snapshots");
	assert.equal(readdirSync(snapshots, { withFileTypes: true }).filter((entry) => entry.isDirectory()).length, 1);
});

test("OpenCode version-only update keeps the shared active snapshot", () => {
	const f = fixture(), nextAssets = join(f.root, "version-only-assets");
	cpSync(assets, nextAssets, { recursive: true });
	const releasePath = join(nextAssets, "release.json"), release = JSON.parse(readFileSync(releasePath, "utf8"));
	release.version = "2.0.0";
	release.snapshotHash = createHash("sha256").update(JSON.stringify({ version: release.version, files: release.files })).digest("hex");
	writeFileSync(releasePath, `${JSON.stringify(release, null, 2)}\n`);
	const base = { home: f.home, env: f.env };
	assert.equal(runOpenCode("install", {}, { ...base, assets }).status, "installed");
	const result = runOpenCode("update", { yes: true }, { ...base, assets: nextAssets });
	assert.equal(result.status, "updated", result.message);
	assert.equal(runOpenCode("doctor", {}, { ...base, assets: nextAssets }).status, "healthy");
});

test("Claude reports cleanup failure after registration removal as partial", () => {
	const f = fixture(), context = {
		home: f.home,
		assets,
		env: f.env,
		removeRoot: () => { throw new Error("injected cleanup failure"); },
	};
	assert.equal(runClaude("install", {}, context).status, "installed");
	const result = runClaude("uninstall", { yes: true }, context);
	assert.equal(result.code, 5);
	assert.equal(result.status, "partial");
	assert.equal(existsSync(join(f.state, "plugin")), false);
});

test("Claude retains ownership evidence when its CLI is unavailable during uninstall", () => {
	const f = fixture(), context = { home: f.home, assets, env: f.env }, emptyBin = join(f.root, "empty-bin");
	assert.equal(runClaude("install", {}, context).status, "installed");
	mkdirSync(emptyBin);
	const result = runClaude("uninstall", { yes: true }, { ...context, env: { ...f.env, PATH: emptyBin } });
	assert.equal(result.code, 4);
	assert.equal(result.status, "host-missing");
	assert.equal(existsSync(join(f.home, ".claude/ccl-skills-npm/install-manifest.json")), true);
	assert.equal(existsSync(join(f.state, "plugin")), true);
});

function stallClaudeVersion(f, afterRemoval = false) {
	const slow = join(f.root, "slow-version.cjs"), trigger = join(f.state, "stall-version");
	writeFileSync(slow, `process.on('SIGTERM', () => {}); setTimeout(() => process.exit(0), 15000);\n`);
	const quote = (value) => `'${value.replaceAll("'", "'\\''")}'`;
	const cli = join(f.root, "bin", "claude");
	let script = readFileSync(cli, "utf8");
	script = script.replace('if [ "$1" = --version ];', `if [ "$1" = --version ] && [ -f "$state/stall-version" ]; then exec ${quote(process.execPath)} ${quote(slow)}; fi\nif [ "$1" = --version ];`);
	if (afterRemoval) {
		const removed = 'rm -f "$state/market" "$state/user-declared"; exit 0';
		assert.ok(script.includes(removed), "the fake no longer has the line this stall hooks into");
		script = script.replace(removed, 'rm -f "$state/market" "$state/user-declared"; touch "$state/stall-version"; exit 0');
	}
	else writeFileSync(trigger, "stall");
	writeFileSync(cli, script, { mode: 0o755 });
}

test("Claude cannot claim absent when its version probe times out", (t) => {
	const f = fixture();
	t.after(() => rmSync(f.root, { recursive: true, force: true }));
	stallClaudeVersion(f);
	const result = runClaude("uninstall", { yes: true }, { home: f.home, assets, env: f.env });
	assert.equal(result.code, 4);
	assert.equal(result.status, "host-timeout");
});

test("Claude retains ownership when its post-uninstall version probe times out", (t) => {
	const f = fixture(), context = { home: f.home, assets, env: f.env };
	t.after(() => rmSync(f.root, { recursive: true, force: true }));
	assert.equal(runClaude("install", {}, context).status, "installed");
	const root = join(f.home, ".claude/ccl-skills-npm"), manifestPath = join(root, "install-manifest.json");
	const receipt = readFileSync(manifestPath, "utf8");
	stallClaudeVersion(f, true);
	const result = runClaude("uninstall", { yes: true }, context);
	assert.equal(result.code, 5);
	assert.equal(result.status, "partial");
	assert.match(result.message, /timed out/i);
	assert.equal(readFileSync(manifestPath, "utf8"), receipt);
	assert.equal(existsSync(join(root, JSON.parse(receipt).active.path)), true);
	assert.equal(existsSync(join(f.state, "plugin")), false);
	assert.equal(existsSync(join(f.state, "market")), false);
});

test("Claude preserves candidate when verification and rollback host observation fail", (t) => {
	const f = fixture(), context = { home: f.home, assets, env: f.env };
	t.after(() => rmSync(f.root, { recursive: true, force: true }));
	const cli = join(f.root, "bin", "claude");
	let script = readFileSync(cli, "utf8");
	script = script.replace('if [ "$1" = --version ];', 'if [ "$1" = --version ] && [ -f "$state/stall-version" ]; then exit 9; fi\nif [ "$1" = --version ];');
	script = script.replace(': > "$state/plugin"; exit 0;', ': > "$state/plugin"; touch "$state/stall-version"; exit 0;');
	writeFileSync(cli, script, { mode: 0o755 });
	const result = runClaude("install", {}, context);
	assert.equal(result.code, 5);
	assert.equal(result.status, "partial");
	assert.match(result.message, /rollback failed/);
	assert.equal(existsSync(join(f.state, "plugin")), true);
	assert.equal(existsSync(join(f.state, "market")), true);
	assert.ok(readdirSync(join(f.home, ".claude/ccl-skills-npm/snapshots")).length > 0);
});

test("OpenCode reports exclusive metadata cleanup failure as partial", () => {
	const f = fixture(), context = {
		home: f.home,
		assets,
		env: f.env,
		removeRoot: () => { throw new Error("injected cleanup failure"); },
	};
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	const result = runOpenCode("uninstall", { yes: true }, context);
	assert.equal(result.code, 5);
	assert.equal(result.status, "partial");
});

test("multi-host execution stops on partial and preserves the strongest exit code", () => {
	const called = [], result = runHostSequence(["claude", "codex", "opencode"], (host) => {
		called.push(host);
		if (host === "claude") return { code: 3, status: "safety-refusal", message: "no mutation" };
		if (host === "codex") return { code: 5, status: "partial", message: "unknown finality" };
		return { code: 0, status: "installed", message: "must not run" };
	});
	assert.deepEqual(called, ["claude", "codex"]);
	assert.equal(result.code, 5);
	assert.equal(result.status, "multi-host-partial");
});

test("OpenCode collision and invalid override fail before writes", () => {
	const f = fixture(), skills = join(f.home, ".config/opencode/skills");
	mkdirSync(join(skills, "product-rd-workflow"), { recursive: true });
	writeFileSync(join(skills, "product-rd-workflow/SKILL.md"), "custom\n");
	let result = runOpenCode("install", {}, { home: f.home, assets, env: f.env });
	assert.equal(result.status, "collision");
	assert.equal(readFileSync(join(skills, "product-rd-workflow/SKILL.md"), "utf8"), "custom\n");
	assert.equal(existsSync(join(f.home, ".config/opencode/plugins/ccl-skills.ts")), false);

	const g = fixture(), missing = join(g.root, "missing");
	result = runOpenCode("install", {}, { home: g.home, assets, env: { ...g.env, CCL_SKILLS_REPO: missing } });
	assert.equal(result.status, "invalid-source-override");
	assert.equal(existsSync(join(g.home, ".config/opencode")), false);
	const source = join(g.root, "incomplete-source");
	cpSync(join(assets, "marketplace/plugins/ccl-skills"), source, { recursive: true });
	const parts = ["hooks/host_input_paths.py", "hooks/host_input_prose.py", "hooks/host_input_records.py"];
	for (const omitted of ["hooks/host-input.py", ...parts, "hooks/skill-loading.py", "agent-context/session-policy.md", "agent-context/stop-recheck.md"]) {
		const path = join(source, omitted);
		rmSync(path);
		result = runOpenCode("install", {}, { home: g.home, assets, env: { ...g.env, CCL_SKILLS_REPO: source } });
		assert.equal(result.status, "invalid-source-override", omitted);
		assert.equal(existsSync(join(g.home, ".config/opencode")), false);
		copyFileSync(join(assets, "marketplace/plugins/ccl-skills", omitted), path);
	}
	for (const part of parts) rmSync(join(source, part));
	const override = { home: g.home, assets, env: { ...g.env, CCL_SKILLS_REPO: source } };
	assert.equal(runOpenCode("install", {}, override).status, "invalid-source-override");
	assert.equal(existsSync(join(g.home, ".config/opencode")), false);
	writeFileSync(join(source, "hooks/host-input.py"), "# Legacy monolithic normalizer fixture\n");
	assert.equal(runOpenCode("install", {}, override).status, "installed");
});

for (const [layout, marker, eol] of [
	["CRLF", "# CCL host-input runtime: split", "\r\n"],
	["space-padded", " \t# CCL host-input runtime: split\t ", "\n"],
]) test(`OpenCode copies a ${layout} split override closure and refuses a missing sibling`, () => {
	const f = fixture(), source = join(f.root, "crlf-source");
	cpSync(join(assets, "marketplace/plugins/ccl-skills"), source, { recursive: true });
	const entry = join(source, "hooks/host-input.py");
	writeFileSync(entry, readFileSync(entry, "utf8").replace("# CCL host-input runtime: split", marker).replace(/\n/g, eol));
	const relative = "hooks/host_input_prose.py", sibling = join(source, relative);
	rmSync(sibling);
	const context = { home: f.home, assets, env: { ...f.env, CCL_SKILLS_REPO: source } };
	assert.equal(runOpenCode("install", {}, context).status, "invalid-source-override");
	assert.equal(existsSync(join(f.home, ".config/opencode")), false);
	copyFileSync(join(assets, "marketplace/plugins/ccl-skills", relative), sibling);
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	const installed = join(f.home, ".config/opencode/ccl-skills/runtime", relative);
	assert.deepEqual(readFileSync(installed), readFileSync(sibling));
});

test("OpenCode refuses incomplete split merge guards but accepts a legacy override", () => {
	const f = fixture(), source = join(f.root, "merge-source");
	cpSync(join(assets, "marketplace/plugins/ccl-skills"), source, { recursive: true });
	const hook = join(source, "hooks/guard-merge-authorization.sh");
	const parts = ["hooks/merge-guard-scan.sh", "hooks/merge-guard-grant.py"];
	const context = { home: f.home, assets, env: { ...f.env, CCL_SKILLS_REPO: source } };
	const runtime = join(f.home, ".config/opencode/ccl-skills/runtime");
	writeFileSync(hook, "#!/usr/bin/env bash\n \t# CCL merge guard runtime: split\t \r\n");
	for (const path of parts) writeFileSync(join(source, path), "# synthetic merge module\n");
	for (const path of parts) {
		rmSync(join(source, path));
		assert.equal(runOpenCode("install", {}, context).status, "invalid-source-override", path);
		assert.equal(existsSync(runtime), false);
		writeFileSync(join(source, path), "# synthetic merge module\n");
	}
	for (const path of parts) rmSync(join(source, path));
	assert.equal(runOpenCode("install", {}, context).status, "invalid-source-override");
	assert.equal(existsSync(runtime), false);
	writeFileSync(hook, "#!/usr/bin/env bash\n# synthetic legacy monolith\n");
	assert.equal(runOpenCode("install", {}, context).status, "installed");
});

test("production CLI honors an invalid CCL_SKILLS_REPO override before writes", () => {
	const f = fixture(), missing = join(f.root, "missing");
	const result = spawnSync(process.execPath, ["dist/cli.js", "install", "--host", "opencode", "--json"], {
		encoding: "utf8",
		env: { ...f.env, CCL_SKILLS_REPO: missing },
	});
	assert.equal(result.status, 3, result.stderr);
	assert.equal(JSON.parse(result.stdout).status, "invalid-source-override");
	assert.equal(existsSync(join(f.home, ".config/opencode")), false);
});

test("OpenCode update preview runs ownership preflight before package self-update", () => {
	const f = fixture(), nextAssets = join(f.root, "preflight-next-assets"), context = { home: f.home, assets, env: f.env };
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	cpSync(assets, nextAssets, { recursive: true });
	const releasePath = join(nextAssets, "release.json"), release = JSON.parse(readFileSync(releasePath, "utf8"));
	release.version = "2.0.0";
	release.snapshotHash = createHash("sha256").update(JSON.stringify({ version: release.version, files: release.files })).digest("hex");
	writeFileSync(releasePath, `${JSON.stringify(release, null, 2)}\n`);
	writeFileSync(join(f.home, ".config/opencode/skills/product-rd-workflow/SKILL.md"), "user change\n");
	const result = runOpenCode("update", {}, { ...context, assets: nextAssets });
	assert.equal(result.code, 3);
	assert.equal(result.status, "collision");
});

test("OpenCode honors a valid source override and rejects a tampered manifest", () => {
	const f = fixture(), override = join(f.root, "checkout");
	cpSync(join(assets, "marketplace/plugins/ccl-skills"), override, { recursive: true });
	writeFileSync(join(override, "skills/product-rd-workflow/SKILL.md"), "override-source\n");
	const context = { home: f.home, assets, env: { ...f.env, CCL_SKILLS_REPO: override } };
	let result = runOpenCode("install", {}, context);
	assert.equal(result.status, "installed", result.message);
	assert.equal(readFileSync(join(f.home, ".config/opencode/skills/product-rd-workflow/SKILL.md"), "utf8"), "override-source\n");
	const manifestPath = join(f.home, ".config/opencode/ccl-skills-npm/install-manifest.json"), manifest = JSON.parse(readFileSync(manifestPath, "utf8"));
	manifest.snapshot = "../../escape";
	writeFileSync(manifestPath, JSON.stringify(manifest));
	result = runOpenCode("uninstall", { yes: true }, context);
	assert.equal(result.status, "safety-refusal");
	assert.equal(existsSync(join(f.home, ".config/opencode/skills/product-rd-workflow/SKILL.md")), true);
	assert.equal(existsSync(join(f.home, ".config/opencode/ccl-skills-npm")), true);
});

test("doctor reports legacy plus npm installs as double-install", () => {
	const f = fixture(), context = { home: f.home, assets, env: f.env };
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	mkdirSync(join(f.home, ".config/opencode/ccl-skills"), { recursive: true });
	writeFileSync(join(f.home, ".config/opencode/ccl-skills/install-manifest.json"), "{}\n");
	assert.equal(runOpenCode("doctor", {}, context).status, "double-install");
});

test("default CLI selects every detected host", () => {
	const f = fixture(), result = spawnSync(process.execPath, ["dist/cli.js", "install", "--json"], {
		encoding: "utf8",
		env: { ...f.env, PATH: `${join(f.root, "bin")}:/bin:/usr/bin` },
	});
	assert.equal(result.status, 0, result.stderr);
	const output = JSON.parse(result.stdout);
	assert.equal(output.status, "multi-host-complete");
	assert.equal(existsSync(join(f.state, "plugin")), true);
	assert.equal(existsSync(join(f.home, ".config/opencode/plugins/ccl-skills.ts")), true);
});

test("default update selects owned hosts and ignores available unowned hosts", () => {
	const f = fixture(), context = { home: f.home, assets, env: f.env };
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	const result = spawnSync(process.execPath, ["dist/cli.js", "update", "--json"], {
		encoding: "utf8",
		env: { ...f.env, PATH: `${join(f.root, "bin")}:/bin:/usr/bin` },
	});
	assert.equal(result.status, 0, result.stderr);
	const output = JSON.parse(result.stdout);
	assert.equal(output.status, "healthy");
	assert.match(output.message, /^OpenCode uses/);
});

test("self-update failure after npm mutation discloses the global package change", () => {
	const f = fixture(), context = { home: f.home, assets, env: f.env }, bin = join(f.root, "bin");
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	writeFileSync(join(bin, "npm"), "#!/bin/sh\nexit 0\n", { mode: 0o755 });
	writeFileSync(join(bin, "ccl-skills"), "#!/bin/sh\necho '{\"code\":3,\"status\":\"collision\",\"message\":\"owned drift\"}'\nexit 3\n", { mode: 0o755 });
	const result = spawnSync(process.execPath, ["dist/cli.js", "update", "--host", "opencode", "--yes", "--json"], {
		encoding: "utf8",
		env: f.env,
	});
	assert.equal(result.status, 3, result.stderr);
	const output = JSON.parse(result.stdout);
	assert.equal(output.status, "collision");
	assert.equal(output.details.globalPackageUpdated, true);
});

test("default uninstall processes an owned host even after its CLI disappears", () => {
	const f = fixture(), context = { home: f.home, assets, env: f.env };
	assert.equal(runOpenCode("install", {}, context).status, "installed");
	const result = spawnSync(process.execPath, ["dist/cli.js", "uninstall", "--yes", "--json"], {
		encoding: "utf8",
		env: { ...f.env, PATH: "/usr/bin:/bin" },
	});
	assert.equal(result.status, 0, result.stderr);
	assert.equal(JSON.parse(result.stdout).status, "uninstalled-shared-retained");
	assert.equal(existsSync(join(f.home, ".config/opencode/ccl-skills-npm")), false);
});

test("explicit Codex host has zero Claude and OpenCode side effects", () => {
	const f = codexFixture(), bin = join(f.root, "bin");
	writeFileSync(join(bin, "claude"), "#!/bin/sh\ntouch \"$FAKE_STATE.claude-called\"\nexit 0\n", { mode: 0o755 });
	writeFileSync(join(bin, "opencode"), "#!/bin/sh\ntouch \"$FAKE_STATE.opencode-called\"\nexit 0\n", { mode: 0o755 });
	const result = spawnSync(process.execPath, ["dist/cli.js", "install", "--host", "codex", "--json"], { encoding: "utf8", env: f.env });
	assert.notEqual(result.status, 5, result.stderr);
	assert.equal(existsSync(`${f.state}.claude-called`), false);
	assert.equal(existsSync(`${f.state}.opencode-called`), false);
	assert.equal(existsSync(join(f.home, ".config/opencode")), false);
});

test("OpenCode install, update and doctor refuse versions the plugin is not verified on", () => {
	for (const version of ["1.3.0", "opencode v2.3.0", "opencode v3.0.0", "opencode dev", "opencode v2.4.0-beta.1", "1.4.0-rc.1", "wrapper 1.0.0\\nopencode v2.4.4"]) {
		const f = fixture(), env = { ...f.env, FAKE_OPENCODE_VERSION: version }, context = { home: f.home, assets, env };
		for (const command of ["install", "update", "doctor"]) {
			const result = runOpenCode(command, command === "update" ? { yes: true } : {}, context);
			assert.equal(result.code, 4, `${version} ${command}`);
			assert.equal(result.status, "host-unsupported", `${version} ${command}`);
			assert.match(result.message, /OpenCode 1\.4 or later 1\.x, and 2\.4 or later 2\.x/);
		}
		assert.equal(existsSync(join(f.home, ".config/opencode")), false, `${version} wrote nothing`);
	}
	for (const version of ["1.4.0", "1.19.6", "opencode v2.4.4", "opencode v2.5.0-beta.2"]) {
		const f = fixture(), context = { home: f.home, assets, env: { ...f.env, FAKE_OPENCODE_VERSION: version } };
		assert.equal(runOpenCode("install", {}, context).status, "installed", version);
		assert.equal(runOpenCode("doctor", {}, context).status, "healthy", version);
	}
});
