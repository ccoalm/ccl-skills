// @ts-check
// Also used directly by scripts/install-dsh.sh from a checkout without a TS build.
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import {
	chmodSync, closeSync, constants, copyFileSync, lstatSync, mkdirSync, mkdtempSync, openSync,
	readdirSync, readFileSync, realpathSync, renameSync, rmSync, unlinkSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, isAbsolute, join, normalize, resolve } from "node:path";

/** @typedef {import("./types.js").Result} Result */
/** @typedef {"git" | "npm"} Source */
/** @typedef {{root:string, version:string, sourceCommit:string, testBranch?:boolean, files:import("./types.js").OwnedFile[]}} Bundle */
/** @typedef {{schema:1, source:Source, version:string, sourceCommit:string, testBranch?:boolean, skills:Record<string,string>}} Receipt */

const skillName = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const versionPattern = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/;
const marker = ".ccl-skills-owner";

/** @param {string} path */
function stat(path) {
	return lstatSync(path, { throwIfNoEntry: false });
}

/** @param {string} path */
function directory(path) {
	const parent = dirname(path);
	if (parent !== path) directory(parent);
	const entry = stat(path);
	if (process.platform === "darwin" && ["/tmp", "/var"].includes(path) && realpathSync(path) === "/private" + path) return;
	if (entry && !entry.isDirectory()) throw Error("unsafe dsh directory or symlink");
}

/** @param {string} path */
function regular(path) {
	const entry = stat(path);
	if (!entry?.isFile() || entry.nlink !== 1) throw Error("unsafe or missing dsh file");
	return entry;
}

/** @param {Source} source */
function locations(source) {
	const { DSH_HOME, HOME } = process.env;
	const base = DSH_HOME || (HOME && join(HOME, ".dsh"));
	if (!base || !isAbsolute(base) || base.split("/").includes("..") || resolve(base) === "/")
		throw Error("set an absolute DSH_HOME or HOME");
	const state = join(base, "ccl-skills-" + source);
	return { base, state, skills: join(base, "skills"), lock: join(base, "ccl-skills.lock"),
		receipt: join(state, "install-receipt.json"), pending: join(state, "pending") };
}

/** @param {Source} source */
function dshOwned(source) {
	const { receipt, pending } = locations(source);
	return Boolean(stat(receipt) || stat(pending));
}

export function npmDshOwned() {
	// Ignore an invalid unrelated profile during default host discovery.
	// An explicit --host dsh still validates the path and reports the cause.
	try { return dshOwned("npm"); } catch { return false; }
}

/** @param {string} base */
function checkProfile(base) {
	const profile = process.env.CCL_SKILLS_DSH_PROFILE || "headless";
	if (!/^[a-zA-Z0-9][a-zA-Z0-9_-]*$/.test(profile)) throw Error("invalid dsh profile");
	const dir = join(base, "profiles", profile);
	directory(dir);
	// A first --dump-config boot writes the shipped template. Keep this probe
	// outside the caller's home unless the selected profile already exists.
	const scratch = stat(dir) ? null : mkdtempSync(join(tmpdir(), "ccl-dsh-"));
	try {
		if (!scratch) regular(join(dir, "cordis.yml"));
		const check = spawnSync("dsh", ["--profile", profile, "--dump-config"], {
			env: { ...process.env, DSH_HOME: scratch || base }, encoding: "utf8",
			stdio: ["ignore", "pipe", "pipe"], timeout: 10_000, killSignal: "SIGKILL",
		});
		if (check.status !== 0) throw Error("cannot inspect dsh profile " + profile + " (check dsh on PATH)");
		// Only accept the standard provider. A custom root, disabled plugin or
		// expression makes the destination uncertain. Never log the profile.
		const entries = check.stdout.split(/^- /m);
		for (const name of ["@deepseek-ai/dsh-skill", "@deepseek-ai/dsh-skill-filesystem"]) {
			const matches = entries.filter(e => e.split("\n").some(line => line.trim() === "name: '" + name + "'"));
			if (matches.length !== 1 || /^\s*(disabled|config|when):/m.test(matches[0]))
				throw Error("dsh profile " + profile + " must enable default skill discovery");
		}
	} finally {
		if (scratch) rmSync(scratch, { recursive: true, force: true });
	}
}

/** @param {string} file */
function declaredName(file) {
	const entry = stat(file);
	if (!entry) return;
	if (!entry.isFile() || entry.size > 1024 * 1024) throw Error("cannot verify skill frontmatter");
	const header = readFileSync(file, "utf8").split(/^---\s*$/m)[1];
	return header?.match(/^name:\s*['"]?([a-z0-9-]+)['"]?\s*(?:#.*)?$/m)?.[1];
}

/** @param {string} target @param {string[]} names @param {string[]} owned */
function conflicts(target, names, owned) {
	const env = process.env;
	const agents = env.DSH_AGENTS_HOME || (env.HOME && join(env.HOME, ".agents"));
	const cwd = process.cwd();
	let project = cwd;
	while (!stat(join(project, ".git")) && dirname(project) !== project) project = dirname(project);
	if (dirname(project) === project) project = cwd;
	const roots = [target, join(project, ".dsh/skills"), join(project, ".agents/skills")];
	if (agents) roots.push(join(agents, "skills"));
	if (env.DSH_BUNDLED_SKILL_DIR) roots.push(env.DSH_BUNDLED_SKILL_DIR);
	for (const root of new Set(roots.map(path => resolve(path)))) {
		if (!stat(root)) continue;
		for (const entry of readdirSync(root, { withFileTypes: true })) {
			if (root === resolve(target) && owned.includes(entry.name)) continue;
			const hint = agents && root === resolve(agents, "skills")
				? " in .agents/skills (also used by OpenCode compatibility sync). Use one copy per skill." : "";
			if (names.includes(entry.name.replace(/\.md$/, ""))) throw Error("dsh skill name conflict: " + entry.name + hint);
			const file = entry.isDirectory() ? join(root, entry.name, "SKILL.md")
				: entry.name.endsWith(".md") ? join(root, entry.name) : null;
			const alias = file && declaredName(file);
			if (alias && names.includes(alias)) throw Error("dsh skill name conflict: " + alias + hint);
		}
	}
}

/** @param {string} path */
function sha(path) {
	regular(path);
	return createHash("sha256").update(readFileSync(path)).digest("hex");
}

/** @param {string} root @param {string} name @param {Source} source */
function digest(root, name, source) {
	const skill = join(root, name);
	directory(skill);
	regular(join(skill, marker));
	if (readFileSync(join(skill, marker), "utf8") !== source + ":" + name)
		throw Error("dsh skill belongs to another source: " + name);
	const hash = createHash("sha256");
	/** @param {string} sub */
	function visit(sub) {
		for (const entry of readdirSync(join(skill, sub)).sort()) {
			const rel = join(sub, entry), file = join(skill, rel);
			const st = lstatSync(file);
			hash.update(JSON.stringify([rel, st.mode, st.isDirectory() ? null : sha(file)]));
			if (st.isDirectory()) visit(rel);
		}
	}
	visit("");
	return hash.digest("hex");
}

/** @param {string} root @param {Receipt} receipt */
function verify(root, receipt) {
	for (const [name, expected] of Object.entries(receipt.skills)) {
		if (digest(root, name, receipt.source) !== expected)
			throw Error("dsh skill changed; back up local edits and restore the installed copy: " + name);
	}
}

/** @param {string} path @param {Source} source @returns {Receipt|null} */
function readReceipt(path, source) {
	if (!stat(path)) return null;
	if (regular(path).size > 1024 * 1024) throw Error("invalid dsh receipt size");
	/** @type {unknown} */
	const data = JSON.parse(readFileSync(path, "utf8"));
	if (!data || typeof data !== "object" || !("schema" in data) || data.schema !== 1 ||
		!("source" in data) || data.source !== source ||
		!("version" in data) || typeof data.version !== "string" || !versionPattern.test(data.version) ||
		!("sourceCommit" in data) || typeof data.sourceCommit !== "string" || !/^[a-f0-9]{40}$/.test(data.sourceCommit) ||
		!("skills" in data) || !data.skills || typeof data.skills !== "object" || !Object.keys(data.skills).length)
		throw Error("invalid dsh install receipt");
	/** @type {Record<string,string>} */
	const skills = {};
	for (const [name, hash] of Object.entries(data.skills)) {
		if (!skillName.test(name) || typeof hash !== "string" || !/^[a-f0-9]{64}$/.test(hash))
			throw Error("invalid dsh receipt skill");
		skills[name] = hash;
	}
	const testBranch = source === "git" && "testBranch" in data && data.testBranch === true;
	return { schema: 1, source, version: data.version, sourceCommit: data.sourceCommit, skills, testBranch };
}

/** @param {Bundle} bundle @param {Source} source @param {string} stage @returns {Receipt} */
function stageBundle(bundle, source, stage) {
	const { root, version, sourceCommit, files } = bundle;
	if (!versionPattern.test(version) || !/^[0-9a-f]{40}$/.test(sourceCommit) || !files.length)
		throw Error("invalid dsh source metadata");
	const names = new Set();
	for (const { path, mode, sha256 } of files) {
		const [name, ...parts] = path.split("/");
		if (!skillName.test(name) || !parts.length || normalize(path) !== path ||
			parts.some(part => !part || part === "." || part === ".." || part.includes("\\")) ||
			![0o644, 0o755].includes(mode)) throw Error("invalid dsh skill path or mode");
		const src = join(root, path), dst = join(stage, path);
		directory(dirname(src));
		regular(src);
		mkdirSync(dirname(dst), { recursive: true });
		copyFileSync(src, dst, constants.COPYFILE_EXCL);
		chmodSync(dst, mode);
		if (sha(dst) !== (source === "git" ? sha(src) : sha256)) throw Error("dsh skill source drift");
		names.add(name);
	}
	/** @type {Record<string, string>} */
	const skills = {};
	for (const name of names) {
		if (declaredName(join(stage, name, "SKILL.md")) !== name) throw Error("invalid dsh skill name: " + name);
		writeFileSync(join(stage, name, marker), source + ":" + name, { flag: "wx", mode: 0o600 });
		skills[name] = digest(stage, name, source);
	}
	return { schema: 1, source, version, sourceCommit, skills,
		...(source === "git" && bundle.testBranch ? { testBranch: true } : {}) };
}

/**
 * The pending directory is the journal. Keep it and the verified prior copies
 * on any uncertain result. The receipt rename is the commit point.
 * @param {ReturnType<typeof locations>} p @param {Source} source
 * @param {Receipt|null} old @param {Bundle|null} bundle @param {()=>boolean} interrupted
 * @returns {Result}
 */
function apply(p, source, old, bundle, interrupted) {
	const backup = join(p.pending, "backup"), stage = join(p.pending, "stage");
	mkdirSync(p.state, { recursive: true, mode: 0o700 });
	mkdirSync(p.pending, { mode: 0o700 });
	let retain = false;
	try {
		mkdirSync(backup);
		const next = bundle && stageBundle(bundle, source, stage);
		const updated = join(p.pending, "next.json");
		if (next) writeFileSync(updated, JSON.stringify(next), { flag: "wx", mode: 0o600 });
		if (old) {
			writeFileSync(join(p.pending, "previous.json"), JSON.stringify(old), { flag: "wx", mode: 0o600 });
			verify(p.skills, old);
			if (next && Boolean(old.testBranch) === Boolean(next.testBranch) && old.version === next.version && old.sourceCommit === next.sourceCommit &&
				JSON.stringify(old.skills) === JSON.stringify(next.skills))
				return { code: 0, status: "healthy", message: "dsh Skills already current (" + source + " " + old.version + ")" };
		}
		mkdirSync(p.skills, { recursive: true });
		/** @type {Array<[string,string,string]>} */
		const moved = [];
		try {
			for (const [name, hash] of Object.entries(old?.skills ?? {})) {
				if (interrupted()) throw Error("dsh operation interrupted");
				renameSync(join(p.skills, name), join(backup, name));
				moved.push([name, backup, hash]);
			}
			for (const [name, hash] of Object.entries(next?.skills ?? {})) {
				if (interrupted()) throw Error("dsh operation interrupted");
				if (stat(join(p.skills, name))) throw Error("new dsh skill conflict: " + name);
				renameSync(join(stage, name), join(p.skills, name));
				moved.push([name, p.skills, hash]);
			}
			if (next) verify(p.skills, next);
			if (old) verify(backup, old);
			if (interrupted()) throw Error("dsh operation interrupted");
			if (JSON.stringify(readReceipt(p.receipt, source)) !== JSON.stringify(old)) throw Error("dsh receipt changed");
			if (next) renameSync(updated, p.receipt);
			else unlinkSync(p.receipt);
		} catch (error) {
			const aborted = interrupted();
			try {
				for (const [name, from, hash] of moved.reverse()) {
					const to = join(from === backup ? p.skills : stage, name);
					if (stat(to) || digest(from, name, source) !== hash) throw Error("skill changed");
					renameSync(join(from, name), to);
				}
				if (old) verify(p.skills, old);
			} catch {
				retain = true;
				return { code: 5, status: "partial", message: "dsh rollback blocked; inspect " + p.pending };
			}
			return { code: aborted ? 130 : 1, status: "rolled-back", message: String(error) };
		}
		return { code: 0, status: !next ? "uninstalled" : old ? "updated" : "installed",
			message: next ? "dsh Skills " + source + " " + next.version + " " + next.sourceCommit : "dsh Skills removed" };
	} finally {
		if (!retain) rmSync(p.pending, { recursive: true, force: true });
	}
}

/**
 * @param {string} command @param {import("./types.js").Options} options
 * @param {Source} source @param {()=>Bundle} load @param {()=>boolean} [interrupted]
 * @returns {Result}
 */
export function runDsh(command, options, source, load, interrupted = () => false) {
	if (!["install", "doctor", "update", "uninstall"].includes(command))
		return { code: 2, status: "usage", message: "unknown dsh command" };
	try {
		const p = locations(source);
		directory(p.skills);
		directory(p.state);
		if (stat(p.pending)) return { code: 5, status: "recovery-pending", message: "inspect interrupted dsh operation at " + p.pending };
		const applyChanges = command === "install" || (command !== "doctor" && options.yes);
		if (stat(p.lock)) throw Error("another dsh operation holds ccl-skills.lock");
		if (applyChanges) mkdirSync(p.base, { recursive: true, mode: 0o700 });
		const lock = applyChanges ? openSync(p.lock, "wx", 0o600) : null;
		try {
			if (dshOwned(source === "npm" ? "git" : "npm")) throw Error("dsh Skills managed by another installer");
			const old = readReceipt(p.receipt, source);
			if (!old && command !== "install") return { code: command === "uninstall" ? 0 : 3,
				status: "absent", message: "no " + source + " dsh Skills installation" };
			if (old) verify(p.skills, old);
			if (command !== "uninstall") checkProfile(p.base);
			const bundle = command === "doctor" || command === "uninstall" ? null : load();
			const names = bundle ? [...new Set(bundle.files.map(f => f.path.split("/")[0]))] : Object.keys(old?.skills ?? {});
			if (command !== "uninstall") conflicts(p.skills, names, Object.keys(old?.skills ?? {}));
			if (old && command === "doctor") return { code: 0, status: "healthy", message: "dsh Skills " + source + " " + old.version,
				details: { version: old.version, sourceKind: source === "npm" ? "bundled" : "git" } };
			if (old && bundle) {
				// A Git preview can cross version boundaries in either direction. The
				// next ordinary update clears the marker with the receipt transaction.
				const preview = source === "git" && command === "update" && (old.testBranch || bundle.testBranch);
				if (!preview && !options.allowDowngrade && bundle.version.localeCompare(old.version, "en", { numeric: true }) < 0)
					throw Error("newer dsh Skills installed; refusing downgrade");
				if (source === "npm" && command === "install" && old.version !== bundle.version)
					throw Error("dsh Skills already installed; use update --host dsh");
			}
			if (!applyChanges) return { code: 0, status: "dry-run", message: "dsh Skills " + command + " preview" };
			return apply(p, source, old, bundle, interrupted);
		} finally {
			if (lock !== null) { closeSync(lock); unlinkSync(p.lock); }
		}
	} catch (error) {
		return { code: 3, status: "safety-refusal", message: String(error) };
	}
}
