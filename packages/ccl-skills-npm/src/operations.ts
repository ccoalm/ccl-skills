import {
	copyFileSync,
	existsSync,
	lstatSync,
	mkdirSync,
	readFileSync,
	readdirSync,
	renameSync,
	rmSync,
	rmdirSync,
} from "node:fs";
import { join, relative, resolve, sep } from "node:path";
import {
	acquireLock,
	assertSafeRoot,
	atomicJson,
	canonicalAlias,
	contained,
	applyReleaseModes,
	copyRegularTree,
	durableRename,
	durableUnlink,
	sha256,
	verifyTree,
} from "./fs-safe.js";
import {
	checkHost,
	marketplaceAdd,
	marketplaceRemove,
	pluginAdd,
	pluginRemove,
	publicState,
	type HostState,
} from "./codex-host.js";
import {
	manifestFor,
	MetadataError,
	readManifest,
	readRelease,
} from "./manifest.js";
import {
	MARKET,
	paths,
	type InterruptionCheckpoint,
	type PathContext,
} from "./paths.js";
import type { Journal, Manifest, Options, OwnedFile, Result } from "./types.js";
import { compare } from "./version.js";
import { inspectHooks } from "./codex-hooks.js";

const pending = (
	message: string,
	details: Record<string, unknown> = {},
): Result => ({
	code: 3,
	status: "installed-hooks-pending",
	message,
	trust: "pending-unverified",
	details,
});
const activePath = (root: string, active: string): string => join(root, active);
const marketPath = (root: string, active: string): string =>
	join(activePath(root, active), "marketplace");

function writeJournal(
	path: string,
	value: Omit<Journal, "schema" | "startedAt">,
	context: PathContext = {},
): void {
	atomicJson(
		path,
		{ schema: 1, startedAt: new Date().toISOString(), ...value },
		context.fs,
	);
}

function journal(path: string, root: string): Journal | null {
	try {
		const value = JSON.parse(readFileSync(path, "utf8")) as Journal;
		if (
			value.schema !== 1 ||
			typeof value.operation !== "string" ||
			typeof value.step !== "string" ||
			typeof value.startedAt !== "string"
		)
			return null;
		if (
			value.completed &&
			!value.completed.every((item) => typeof item === "string")
		)
			return null;
		if (
			value.deletedFiles &&
			!value.deletedFiles.every(
				(item) =>
					typeof item === "string" &&
					!item.startsWith("/") &&
					!item.split(sep).includes(".."),
			)
		)
			return null;
		if (
			value.trashPath &&
			(!value.trashPath.startsWith(".trash-") ||
				value.trashPath.includes(sep) ||
				contained(root, value.trashPath) !== join(root, value.trashPath))
		)
			return null;
		return value;
	} catch {
		return null;
	}
}
function interrupted(
	context: PathContext,
	name: InterruptionCheckpoint,
): boolean {
	return (
		context.checkpoint?.(name) === true ||
		context.isInterrupted?.(name) === true
	);
}
function interruption(result: Result): Result {
	return { ...result, code: 130, interrupted: true };
}

function symlinkBelow(root: string): string | null {
	if (!existsSync(root)) return null;
	for (const entry of readdirSync(root, { withFileTypes: true })) {
		const path = join(root, entry.name);
		if (lstatSync(path).isSymbolicLink()) return path;
		if (entry.isDirectory()) {
			const found = symlinkBelow(path);
			if (found) return found;
		}
	}
	return null;
}

function exactState(
	codexHome: string,
	source: string | null,
	plugin: boolean,
): boolean {
	const state = publicState(codexHome);
	return (
		state.status === "known" &&
		(state.marketplaceSource
			? canonicalAlias(state.marketplaceSource)
			: null) === (source ? canonicalAlias(resolve(source)) : null) &&
		state.plugin === plugin
	);
}

function removeRegistration(codexHome: string): boolean {
	const state = publicState(codexHome);
	if (state.status === "unknown") return false;
	if (state.plugin && pluginRemove(codexHome).status !== 0) return false;
	const afterPlugin = publicState(codexHome);
	if (afterPlugin.status === "unknown") return false;
	if (afterPlugin.marketplace && marketplaceRemove(codexHome).status !== 0)
		return false;
	return exactState(codexHome, null, false);
}

function restoreOld(codexHome: string, source: string): boolean {
	if (!removeRegistration(codexHome)) return false;
	if (marketplaceAdd(source, codexHome).status !== 0) return false;
	if (pluginAdd(codexHome).status !== 0) return false;
	return exactState(codexHome, source, true);
}

/**
 * The manifest of an install whose active snapshot folder is gone. Going back to
 * 0.29.0 or older can leave this: Codex then fails to list its marketplaces, so
 * the normal checks of the public state cannot pass.
 */
export function lostInstall(context: PathContext): Manifest | null {
	const p = paths(context);
	try {
		const manifest = readManifest(p.manifest);
		if (!manifest) return null;
		try {
			lstatSync(activePath(p.root, manifest.active.path));
			return null;
		} catch (error) {
			return (error as NodeJS.ErrnoException).code === "ENOENT" ? manifest : null;
		}
	} catch {
		return null; // the normal path reports invalid metadata
	}
}

/**
 * Whether Codex registers this package at the missing folder. While the folder is
 * missing, Codex fails to list, and only its error names the marketplace and path.
 */
export function namesLostFolder(state: Pick<HostState, "status" | "marketplaceSource" | "marketplaceOutput">, source: string): boolean {
	const lost = canonicalAlias(source);
	if (state.status === "known")
		return state.marketplaceSource !== null && canonicalAlias(state.marketplaceSource) === lost;
	// On macOS, Codex may print the same path without /private.
	const spellings = [lost, lost.replace(/^\/private/, "")].filter((path) => canonicalAlias(path) === lost);
	return state.marketplaceOutput
		.split(/\r?\n/)
		.some((line) => spellings.some((path) => line.startsWith(`- \`${MARKET}\` at ${path}: `)));
}

/**
 * Remove the registration of a lost install, and no other. This needs no journal:
 * until the commit, the manifest still names the missing folder, so after any
 * interruption the next run starts here again.
 */
function dropLostRegistration(codexHome: string, source: string): Result | null {
	const state = publicState(codexHome);
	if (state.status === "known" && !state.marketplace && !state.plugin) return null;
	if (!namesLostFolder(state, source))
		return {
			code: 3,
			status: "public-state-mismatch",
			message: "Codex does not name the missing folder; its registration was left alone",
			details: { missing: source },
		};
	// The marketplace is the evidence for a rerun, so it goes last.
	if (
		pluginRemove(codexHome).status === 0 &&
		marketplaceRemove(codexHome).status === 0 &&
		exactState(codexHome, null, false)
	)
		return null;
	return {
		code: 3,
		status: "host-state-unknown",
		message:
			"the Codex registration of the missing folder could not be removed; run the command again when `codex plugin marketplace list` works",
	};
}

/** The folders of a tree, deepest first, or null if anything else is in it. */
function onlyFolders(root: string): string[] | null {
	if (!lstatSync(root).isDirectory()) return null;
	const folders: string[] = [];
	for (const name of readdirSync(root)) {
		const below = onlyFolders(join(root, name));
		if (!below) return null;
		folders.push(...below);
	}
	return [...folders, root];
}
/** Remove a tree that holds only folders; leave any other tree as it is. */
function removeEmptyTree(root: string): boolean {
	try {
		const folders = onlyFolders(root);
		folders?.forEach((folder) => rmdirSync(folder));
		return folders !== null;
	} catch {
		return false;
	}
}
function remainingErrors(
	root: string,
	snapshot: NonNullable<Manifest["previous"]>,
	deleted: string[],
): string[] {
	const deletedSet = new Set(deleted),
		remaining = snapshot.ownedFiles.filter(
			(file) => !deletedSet.has(file.path),
		),
		errors = verifyTree(root, remaining);
	for (const file of deleted)
		if (existsSync(contained(root, file)))
			errors.push(`${file}: recorded deleted but exists`);
	return errors;
}
function deleteTrash(
	path: string,
	snapshot: NonNullable<Manifest["previous"]>,
	operation: string,
	committed: boolean,
	deleted: string[],
	context: PathContext,
): string[] {
	const p = paths(context),
		errors: string[] = [];
	for (const file of [...snapshot.ownedFiles].sort(
		(a, b) => b.path.length - a.path.length,
	)) {
		if (deleted.includes(file.path)) continue;
		const target = contained(path, file.path);
		try {
			durableUnlink(target, context.fs, "trash-unlink");
			deleted.push(file.path);
			writeJournal(
				p.journal,
				{
					operation,
					step: "trash-deleting",
					trashPath: relative(p.root, path),
					snapshot,
					completed: ["trash-renamed"],
					deletedFiles: [...deleted],
					committed,
				},
				context,
			);
		} catch (error) {
			errors.push(`${file.path}: ${String(error)}`);
			break;
		}
	}
	if (!errors.length) removeEmptyTree(path);
	return errors;
}
function quarantine(
	path: string,
	snapshot: NonNullable<Manifest["previous"]>,
	operation: string,
	context: PathContext,
): { errors: string[]; trash?: string } {
	if (!existsSync(path)) return { errors: [] };
	const errors = verifyTree(path, snapshot.ownedFiles);
	if (errors.length) return { errors };
	const p = paths(context),
		trashRel = `.trash-${operation}-${snapshot.snapshotHash}`,
		trash = contained(p.root, trashRel),
		committed = operation === "prune";
	// Versions up to 0.29.0 left the empty folders of a pruned snapshot behind.
	removeEmptyTree(trash);
	if (existsSync(trash)) return { errors: ["trash path already exists"] };
	try {
		durableRename(path, trash, context.fs, "quarantine-rename");
	} catch (error) {
		const renamed = !existsSync(path) && existsSync(trash);
		writeJournal(
			p.journal,
			{
				operation,
				step: renamed ? "trash-renamed" : "quarantine-rename-failed",
				trashPath: renamed ? trashRel : undefined,
				snapshot,
				completed: renamed ? ["trash-renamed"] : [],
				deletedFiles: [],
				error: String(error),
				committed,
			},
			context,
		);
		return { errors: [String(error)], trash: renamed ? trash : undefined };
	}
	writeJournal(
		p.journal,
		{
			operation,
			step: "trash-renamed",
			trashPath: trashRel,
			snapshot,
			completed: ["trash-renamed"],
			deletedFiles: [],
			committed,
		},
		context,
	);
	return {
		errors: deleteTrash(trash, snapshot, operation, committed, [], context),
		trash,
	};
}
function cleanupCandidate(
	path: string,
	files: OwnedFile[],
	context: PathContext,
): string[] {
	if (!existsSync(path)) return [];
	const errors = verifyTree(path, files);
	if (errors.length) return errors;
	for (const file of [...files].sort((a, b) => b.path.length - a.path.length))
		try {
			durableUnlink(contained(path, file.path), context.fs);
		} catch (error) {
			return [`${file.path}: ${String(error)}`];
		}
	removeEmptyTree(path);
	return [];
}
function resumeJournal(context: PathContext, host: ReturnType<typeof checkHost>): Result | null {
	const p = paths(context),
		j = journal(p.journal, p.root);
	const hostFailure = host.ok ? undefined : { kind: host.kind, message: host.message };
	if (!j)
		return {
			code: 5,
			status: "partial-journal",
			message: "operation journal is malformed",
			...(hostFailure ? { details: { hostFailure } } : {}),
		};
	if (!host.ok)
		return {
			code: 5,
			status: "partial-journal",
			message: host.kind === "missing"
				? "operation journal retained; restore or reinstall the Codex CLI, then rerun this command"
				: "operation journal retained; restore readable Codex public plugin state, then rerun this command",
			details: { hostFailure },
		};
	if (j.step === "committed" || j.step === "journal-unlink-failed") {
		if (j.operation !== "install" && j.operation !== "update")
			return {
				code: 5,
				status: "partial-journal",
				message: "committed journal operation is invalid",
			};
		const manifest = readManifest(p.manifest);
		if (
			!manifest ||
			!exactState(p.codexHome, marketPath(p.root, manifest.active.path), true)
		)
			return {
				code: 5,
				status: "partial-journal",
				message: "committed journal does not match public and manifest state",
			};
		try {
			durableUnlink(p.journal, context.fs, "journal-unlink");
			return null;
		} catch (error) {
			return {
				code: 5,
				status: "committed-stale-journal",
				message: "committed state is intact; stale journal cleanup failed",
				details: { error: String(error) },
			};
		}
	}
	if (
		j.operation === "uninstall" &&
		j.step === "quarantine-rename-failed" &&
		j.snapshot
	) {
		if (!exactState(p.codexHome, null, false))
			return {
				code: 5,
				status: "partial",
				message: "uninstall resume requires absent public state",
			};
		const q = quarantine(
			activePath(p.root, j.snapshot.path),
			j.snapshot,
			"uninstall",
			context,
		);
		if (q.errors.length)
			return {
				code: 5,
				status: "partial",
				message: "registration removed; local cleanup requires resume",
				details: { errors: q.errors, trashPath: q.trash },
			};
		try {
			if (existsSync(p.manifest))
				durableUnlink(p.manifest, context.fs, "manifest-unlink");
			durableUnlink(p.journal, context.fs, "journal-unlink");
			rmSync(p.root, { recursive: true });
			return {
				code: 0,
				status: "uninstalled",
				message: "resumed verified uninstall cleanup",
			};
		} catch (error) {
			return {
				code: 5,
				status: "partial",
				message: "uninstall cleanup completed but metadata remains",
				details: { error: String(error) },
			};
		}
	}
	if (j.trashPath && j.snapshot) {
		if (j.operation === "uninstall" && !exactState(p.codexHome, null, false))
			return {
				code: 5,
				status: "partial",
				message: "uninstall resume requires absent public state",
			};
		const trash = contained(p.root, j.trashPath),
			deleted = j.deletedFiles || [],
			errors = remainingErrors(trash, j.snapshot, deleted);
		if (errors.length)
			return {
				code: 5,
				status: "unknown-trash",
				message: "trash metadata verification failed",
				details: { errors },
			};
		const deletion = deleteTrash(
			trash,
			j.snapshot,
			j.operation,
			!!j.committed,
			[...deleted],
			context,
		);
		if (deletion.length)
			return {
				code: 5,
				status: j.committed ? "committed-stale-cleanup" : "partial",
				message: "trash cleanup remains incomplete",
				details: { errors: deletion },
			};
		if (j.operation === "uninstall") {
			try {
				if (existsSync(p.manifest))
					durableUnlink(p.manifest, context.fs, "manifest-unlink");
				durableUnlink(p.journal, context.fs, "journal-unlink");
				rmSync(p.root, { recursive: true });
				return {
					code: 0,
					status: "uninstalled",
					message: "resumed verified uninstall cleanup",
				};
			} catch (error) {
				return {
					code: 5,
					status: "partial",
					message: "uninstall cleanup completed but metadata remains",
					details: { error: String(error) },
				};
			}
		}
		try {
			durableUnlink(p.journal, context.fs, "journal-unlink");
		} catch (error) {
			return {
				code: 5,
				status: j.committed ? "committed-stale-journal" : "partial",
				message: "cleanup completed but journal remains",
				details: { error: String(error) },
			};
		}
		return null;
	}
	return {
		code: 5,
		status: "partial-journal",
		message: "an incomplete operation journal requires repair",
	};
}

function rollbackResult(
	operation: string,
	old: Manifest | null,
	candidate: string,
	candidateFiles: OwnedFile[],
	error: string,
	context: PathContext,
): Result {
	const p = paths(context);
	const oldSource = old ? marketPath(p.root, old.active.path) : null;
	const restored =
		old && oldSource
			? restoreOld(p.codexHome, oldSource)
			: removeRegistration(p.codexHome);
	if (!restored) {
		writeJournal(p.journal, {
			operation,
			step: "rollback-partial",
			oldSource,
			candidateSource: join(candidate, "marketplace"),
			error,
		});
		return {
			code: 5,
			status: "partial",
			message: `${operation} failed and rollback finality is unknown`,
		};
	}
	// A way back reuses the previous snapshot, which the restored manifest still names.
	const previous = readManifest(p.manifest)?.previous;
	const cleanup =
		previous && activePath(p.root, previous.path) === candidate
			? []
			: cleanupCandidate(candidate, candidateFiles, context);
	if (cleanup.length === 0) {
		rmSync(p.journal, { force: true });
		return {
			code: 1,
			status: "rolled-back",
			message: `${operation} failed; prior public state was restored`,
		};
	}
	writeJournal(p.journal, {
		operation,
		step: "rollback-partial",
		oldSource,
		candidateSource: join(candidate, "marketplace"),
		error: `${error}${cleanup.length ? `; cleanup: ${cleanup.join(", ")}` : ""}`,
	});
	return {
		code: 5,
		status: "partial",
		message: `${operation} failed and rollback finality is unknown`,
	};
}

function linkConflict(context: PathContext): Result | null {
	const p = paths(context),
		legacy = symlinkBelow(join(p.codexHome, "skills"));
	if (legacy && /ccl-skills/.test(legacy))
		return {
			code: 3,
			status: "legacy-skill-symlink",
			message: `legacy ccl-skills symlink exists: ${legacy}`,
		};
	const managed = symlinkBelow(p.root);
	return managed
		? {
				code: 3,
				status: "symlink-conflict",
				message: `managed path contains symlink: ${managed}`,
			}
		: null;
}
function conflict(command: string, context: PathContext): Result | null {
	const p = paths(context),
		manifest = readManifest(p.manifest),
		state = publicState(p.codexHome);
	if (state.status === "unknown")
		return {
			code: 3,
			status: "host-state-unknown",
			message: "Codex public state could not be verified",
		};
	if (state.legacy)
		return {
			code: 3,
			status: "legacy-plugin-conflict",
			message: "Git-backed ccl-skills plugin is installed",
		};
	const link = linkConflict(context);
	if (link) return link;
	if (!manifest && (state.marketplace || state.plugin))
		return {
			code: 3,
			status: "unowned-registration",
			message: "ccl-skills-npm is registered without an owned manifest",
		};
	if (command !== "doctor" && existsSync(p.journal))
		return {
			code: 5,
			status: "partial-journal",
			message: "an incomplete operation journal requires repair",
		};
	return null;
}

function doctor(context: PathContext): Result {
	const p = paths(context);
	try {
		assertSafeRoot(p.codexHome, p.root);
	} catch (error) {
		return { code: 3, status: "safety-refusal", message: String(error) };
	}
	const host = checkHost(p.codexHome);
	if (!host.ok && host.kind === "safety-refusal")
		return { code: 3, status: host.kind, message: host.message };
	// Diagnose pending journals first; unreadable public state cannot authorize cleanup.
	if (existsSync(p.journal)) {
		const repair = resumeJournal(context, host);
		if (repair) return repair;
	}
	const lost = lostInstall(context);
	if (lost && (host.ok || host.kind === "probe-failed"))
		return {
			code: 3,
			status: "active-snapshot-missing",
			message: `the folder of the installed version ${lost.active.version} is missing; run ccl-skills install --host codex to install the plugin again, or ccl-skills uninstall --host codex --yes to remove it`,
			details: { version: lost.active.version, missing: activePath(p.root, lost.active.path) },
		};
	if (!host.ok)
		return { code: host.kind === "state-unknown" ? 3 : 4, status: `host-${host.kind}`, message: host.message };
	const unknownTrash = existsSync(p.root)
		? readdirSync(p.root).filter(
				(name) => name.startsWith(".trash-") && !removeEmptyTree(join(p.root, name)),
			)
		: [];
	if (unknownTrash.length)
		return {
			code: 5,
			status: "unknown-trash",
			message: "unreferenced trash requires manual ownership verification",
			details: { trash: unknownTrash },
		};
	const problem = conflict("doctor", context);
	if (problem) return problem;
	const manifest = readManifest(p.manifest);
	if (!manifest)
		return {
			code: 3,
			status: "absent",
			message: "ccl-skills is not installed",
			trust: "pending-unverified",
		};
	const drift = verifyTree(
		activePath(p.root, manifest.active.path),
		manifest.active.ownedFiles,
	);
	if (drift.length)
		return {
			code: 3,
			status: "owned-drift",
			message: "owned files are missing or modified",
			details: { drift },
		};
	if (!exactState(p.codexHome, marketPath(p.root, manifest.active.path), true))
		return {
			code: 3,
			status: "public-state-mismatch",
			message:
				"owned files exist but Codex registration does not match the manifest",
		};
	const pluginPrefix = "marketplace/plugins/ccl-skills/";
	const pluginFiles = manifest.active.ownedFiles.filter(file => file.path.startsWith(pluginPrefix)).map(file => ({ ...file, path: file.path.slice(pluginPrefix.length) }));
	const hooks = inspectHooks(p.codexHome, join(marketPath(p.root, manifest.active.path), "plugins/ccl-skills"), pluginFiles);
	const details = { version: manifest.active.version, hooks };
	if (hooks.status === "trusted" || hooks.status === "managed")
		return { code: 0, status: "installed-hooks-trusted", message: "plugin hooks are configured and trusted; runtime execution is not verified", details };
	if (hooks.reason === "all-untrusted")
		return pending("All plugin hooks are untrusted. Reopen Codex in this home, review the plugin in /hooks and approve it if trusted. Rerun ccl-skills doctor --host codex.", details);
	if (hooks.status === "untrusted")
		return pending("Some plugin hooks are untrusted. Review the affected entries in /hooks, then rerun ccl-skills doctor --host codex.", details);
	return pending(`plugin is installed; hook trust: ${hooks.status}; runtime execution is not verified`, details);
}

function installOrUpdate(
	command: "install" | "update",
	options: Options,
	context: PathContext,
): Result {
	const p = paths(context);
	try {
		assertSafeRoot(p.codexHome, p.root, true);
	} catch (error) {
		return { code: 3, status: "safety-refusal", message: String(error) };
	}
	const host = checkHost(p.codexHome);
	if (!host.ok && host.kind === "safety-refusal")
		return { code: 3, status: host.kind, message: host.message };
	// Diagnose pending journals first; unreadable public state cannot authorize cleanup.
	if (existsSync(p.journal)) {
		const repair = resumeJournal(context, host);
		if (repair) return repair;
	}
	const lost = lostInstall(context);
	if (!host.ok && !(lost && host.kind === "probe-failed"))
		return { code: host.kind === "state-unknown" ? 3 : 4, status: `host-${host.kind}`, message: host.message };
	const problem = lost ? linkConflict(context) : conflict(command, context);
	if (problem) return problem;
	const old = lost ? null : readManifest(p.manifest),
		release = readRelease(p.release);
	if (command === "update" && !old && !lost)
		return {
			code: 3,
			status: "not-installed",
			message: "update requires an existing owned installation",
		};
	if (old) {
		const drift = verifyTree(
			activePath(p.root, old.active.path),
			old.active.ownedFiles,
		);
		if (drift.length)
			return {
				code: 3,
				status: "owned-drift",
				message: "owned files drifted",
				details: { drift },
			};
		if (!exactState(p.codexHome, marketPath(p.root, old.active.path), true))
			return {
				code: 3,
				status: "public-state-mismatch",
				message: "public state does not match the owned manifest",
			};
		const comparison = compare(release.version, old.active.version);
		if (comparison === 0) {
			const report = doctor(context);
			return command === "install"
				? { ...report, message: `same version is already installed; ${report.message}` }
				: report;
		}
		if (command === "install")
			return {
				code: 3,
				status: "use-update",
				message: "an owned version exists; use update",
			};
		if (comparison < 0 && !options.allowDowngrade)
			return {
				code: 3,
				status: "downgrade-refused",
				message: "newer version is installed; pass --allow-downgrade --yes",
			};
	}
	if (lost && compare(release.version, lost.active.version) < 0 && !options.allowDowngrade)
		return {
			code: 3,
			status: "downgrade-refused",
			message: "the missing version was newer; use update --allow-downgrade --yes",
		};
	if (command === "update" && !options.yes)
		return {
			code: 0,
			status: "dry-run",
			message: "update preview",
			plan: [
				...(lost
					? [`remove the Codex registration of ${lost.active.version}, whose folder is missing`]
					: []),
				"prepare immutable snapshot",
				"replace Codex registration",
				"verify exact candidate source",
				"commit active/previous manifest pointers",
			],
		};
	if (options.allowDowngrade && !options.yes)
		return {
			code: 2,
			status: "usage",
			message: "--allow-downgrade requires --yes",
		};
	const snapshotRel = join("snapshots", release.snapshotHash),
		snapshot = contained(p.root, snapshotRel);
	let unlock: () => void;
	try {
		unlock = acquireLock(p.lock);
	} catch {
		return {
			code: 3,
			status: "lock-contended",
			message: "another operation holds the lock",
		};
	}
	let candidateCreated = false;
	try {
		if (interrupted(context, "before-first-mutation"))
			return interruption({
				code: 1,
				status: "rolled-back",
				message: "interrupted before mutation",
			});
		mkdirSync(p.root, { recursive: true });
		if (lost) {
			const refused =
				dropLostRegistration(p.codexHome, marketPath(p.root, lost.active.path)) ||
				conflict(command, context);
			if (refused) return refused;
		}
		// Versions up to 0.29.0 left the empty folders of a rolled-back snapshot behind.
		removeEmptyTree(snapshot);
		if (existsSync(snapshot)) {
			const drift = verifyTree(snapshot, release.files);
			if (drift.length)
				return {
					code: 3,
					status: "snapshot-drift",
					message: "existing snapshot failed verification",
					details: { drift },
				};
		} else {
			const staging = contained(
				p.root,
				join("snapshots", `.staging-${release.snapshotHash}-${process.pid}`),
			);
			rmSync(staging, { recursive: true, force: true });
			copyRegularTree(
				join(p.assets, "marketplace"),
				join(staging, "marketplace"),
			);
			applyReleaseModes(staging, release.files);
			const drift = verifyTree(staging, release.files);
			if (drift.length) {
				rmSync(staging, { recursive: true, force: true });
				return {
					code: 3,
					status: "safety-refusal",
					message: "staged snapshot failed verification",
					details: { drift },
				};
			}
			renameSync(staging, snapshot);
			candidateCreated = true;
		}
		const candidateMarket = join(snapshot, "marketplace"),
			hidden = join(candidateMarket, ".agents/plugins/marketplace.json"),
			carrier = join(candidateMarket, "marketplace-manifest.json");
		if (!existsSync(hidden)) {
			if (!existsSync(carrier))
				throw new Error("packed marketplace manifest carrier is missing");
			mkdirSync(join(candidateMarket, ".agents/plugins"), { recursive: true });
			copyFileSync(carrier, hidden);
		}
		const oldSource = old ? marketPath(p.root, old.active.path) : null;
		writeJournal(p.journal, {
			operation: command,
			step: "candidate-prepared",
			oldSource,
			candidateSource: candidateMarket,
			completed: ["candidate-prepared"],
		});
		if (old && pluginRemove(p.codexHome).status !== 0)
			return rollbackResult(
				command,
				old,
				snapshot,
				release.files,
				"old plugin remove failed",
				context,
			);
		if (old)
			writeJournal(p.journal, {
				operation: command,
				step: "old-plugin-removed",
				oldSource,
				candidateSource: candidateMarket,
				completed: ["candidate-prepared", "old-plugin-removed"],
			});
		if (old && interrupted(context, "after-old-plugin-remove"))
			return interruption(
				rollbackResult(
					command,
					old,
					snapshot,
					release.files,
					"interrupted after old plugin remove",
					context,
				),
			);
		if (old && marketplaceRemove(p.codexHome).status !== 0)
			return rollbackResult(
				command,
				old,
				snapshot,
				release.files,
				"old marketplace remove failed",
				context,
			);
		if (old)
			writeJournal(p.journal, {
				operation: command,
				step: "old-marketplace-removed",
				oldSource,
				candidateSource: candidateMarket,
				completed: [
					"candidate-prepared",
					"old-plugin-removed",
					"old-marketplace-removed",
				],
			});
		if (old && interrupted(context, "after-old-marketplace-remove"))
			return interruption(
				rollbackResult(
					command,
					old,
					snapshot,
					release.files,
					"interrupted after old marketplace remove",
					context,
				),
			);
		if (marketplaceAdd(candidateMarket, p.codexHome).status !== 0)
			return rollbackResult(
				command,
				old,
				snapshot,
				release.files,
				"candidate marketplace add failed",
				context,
			);
		writeJournal(p.journal, {
			operation: command,
			step: "candidate-marketplace-added",
			oldSource,
			candidateSource: candidateMarket,
			completed: [
				"candidate-prepared",
				"old-plugin-removed",
				"old-marketplace-removed",
				"candidate-marketplace-added",
			],
		});
		if (interrupted(context, "after-candidate-marketplace-add"))
			return interruption(
				rollbackResult(
					command,
					old,
					snapshot,
					release.files,
					"interrupted after candidate marketplace add",
					context,
				),
			);
		if (pluginAdd(p.codexHome).status !== 0)
			return rollbackResult(
				command,
				old,
				snapshot,
				release.files,
				"candidate plugin add failed",
				context,
			);
		writeJournal(p.journal, {
			operation: command,
			step: "candidate-plugin-added",
			oldSource,
			candidateSource: candidateMarket,
			completed: [
				"candidate-prepared",
				"old-plugin-removed",
				"old-marketplace-removed",
				"candidate-marketplace-added",
				"candidate-plugin-added",
			],
		});
		if (interrupted(context, "after-candidate-plugin-add"))
			return interruption(
				rollbackResult(
					command,
					old,
					snapshot,
					release.files,
					"interrupted after candidate plugin add",
					context,
				),
			);
		if (!exactState(p.codexHome, candidateMarket, true))
			return rollbackResult(
				command,
				old,
				snapshot,
				release.files,
				"candidate public verification failed",
				context,
			);
		writeJournal(p.journal, {
			operation: command,
			step: "candidate-verified",
			oldSource,
			candidateSource: candidateMarket,
			completed: [
				"candidate-prepared",
				"old-removed",
				"candidate-added",
				"candidate-verified",
			],
		});
		if (interrupted(context, "after-public-verify-before-manifest"))
			return interruption(
				rollbackResult(
					command,
					old,
					snapshot,
					release.files,
					"interrupted before manifest commit",
					context,
				),
			);
		try {
			atomicJson(
				p.manifest,
				manifestFor(release, snapshotRel, old?.active || null),
				context.fs,
			);
		} catch (error) {
			return {
				code: 5,
				status: "partial",
				message: "manifest durability is unknown; journal retained",
				details: { error: String(error) },
			};
		}
		writeJournal(
			p.journal,
			{
				operation: command,
				step: "committed",
				oldSource,
				candidateSource: candidateMarket,
				completed: ["manifest-committed"],
				committed: true,
			},
			context,
		);
		const interruptedAfterCommit = interrupted(
			context,
			"after-manifest-commit",
		);
		const retainedDrift: string[] = [];
		const stale = (old || lost)?.previous;
		// A way back makes the previous snapshot active again: never prune that one.
		if (stale && stale.path !== snapshotRel) {
			const obsolete = activePath(p.root, stale.path);
			const errors = verifyTree(obsolete, stale.ownedFiles);
			if (errors.length) {
				retainedDrift.push(...errors);
				atomicJson(
					join(p.root, "ownership-evidence.json"),
					{ schema: 1, snapshot: stale, drift: errors },
					context.fs,
				);
			} else {
				const q = quarantine(obsolete, stale, "prune", context);
				if (q.errors.length)
					return {
						code: 5,
						status: "committed-stale-cleanup",
						message:
							"new version committed; obsolete snapshot cleanup requires resume",
						details: { errors: q.errors, trashPath: q.trash },
					};
			}
		}
		try {
			durableUnlink(p.journal, context.fs, "journal-unlink");
		} catch (error) {
			writeJournal(
				p.journal,
				{
					operation: command,
					step: "journal-unlink-failed",
					committed: true,
					error: String(error),
				},
				context,
			);
			return {
				code: 5,
				status: "committed-stale-journal",
				message: "new version committed; stale journal requires cleanup",
			};
		}
		const result = pending(
			"plugin installed and publicly verified; hooks trust is pending/unverified",
			{ version: release.version, retainedDrift },
		);
		return interruptedAfterCommit
			? interruption({
					...result,
					status: "committed",
					message:
						"interrupted after manifest commit; new state remains active",
				})
			: result;
	} catch (error) {
		if (!candidateCreated)
			writeJournal(p.journal, {
				operation: command,
				step: "exception",
				error: String(error),
			});
		return rollbackResult(
			command,
			old,
			snapshot,
			release.files,
			String(error),
			context,
		);
	} finally {
		unlock!();
	}
}

/** Delete the owned files. Codex must no longer know the plugin. */
function finishUninstall(
	manifest: Manifest,
	source: string,
	context: PathContext,
): Result {
	const p = paths(context);
	writeJournal(
		p.journal,
		{
			operation: "uninstall",
			step: "public-absent-committed",
			oldSource: source,
			completed: [
				"old-plugin-removed",
				"old-marketplace-removed",
				"public-absent-committed",
			],
			committed: true,
		},
		context,
	);
	const interruptedCommitted = interrupted(
		context,
		"after-uninstall-public-absent-commit",
	);
	const snapshots = [manifest.active, manifest.previous].filter(
		Boolean,
	) as Array<NonNullable<typeof manifest.previous>>;
	for (const snapshot of snapshots) {
		const q = quarantine(
			activePath(p.root, snapshot.path),
			snapshot,
			"uninstall",
			context,
		);
		if (q.errors.length) {
			const stale: Result = {
				code: 5,
				status: "committed-stale-cleanup",
				message:
					"registration removal committed; local cleanup requires resume",
				details: { errors: q.errors, trashPath: q.trash },
			};
			return interruptedCommitted ? interruption(stale) : stale;
		}
	}
	durableUnlink(p.manifest, context.fs);
	durableUnlink(p.journal, context.fs);
	rmSync(p.root, { recursive: true });
	const result: Result = {
		code: 0,
		status: "uninstalled",
		message: "Codex registration removed and verified owned files deleted",
	};
	return interruptedCommitted ? interruption(result) : result;
}

function uninstall(options: Options, context: PathContext): Result {
	const p = paths(context);
	if (!options.yes)
		return {
			code: 0,
			status: "dry-run",
			message: "uninstall preview",
			plan: [
				"verify ownership and exact public state",
				"remove plugin and marketplace",
				"verify absent",
				"delete only verified owned files",
			],
		};
	try {
		assertSafeRoot(p.codexHome, p.root);
	} catch (error) {
		return { code: 3, status: "safety-refusal", message: String(error) };
	}
	if (existsSync(p.journal)) {
		const host = checkHost(p.codexHome);
		if (!host.ok && host.kind === "safety-refusal")
			return { code: 3, status: host.kind, message: host.message };
		const repair = resumeJournal(context, host);
		if (repair) return repair;
	}
	const lost = lostInstall(context);
	if (lost) {
		const host = checkHost(p.codexHome);
		if (!host.ok && host.kind !== "probe-failed")
			return { code: host.kind === "state-unknown" || host.kind === "safety-refusal" ? 3 : 4, status: host.kind === "safety-refusal" ? host.kind : `host-${host.kind}`, message: host.message };
	}
	const problem = lost ? linkConflict(context) : conflict("uninstall", context);
	if (problem) return problem;
	const manifest = readManifest(p.manifest);
	if (!manifest)
		return { code: 0, status: "absent", message: "nothing to uninstall" };
	const active = activePath(p.root, manifest.active.path),
		source = marketPath(p.root, manifest.active.path),
		drift = lost ? [] : verifyTree(active, manifest.active.ownedFiles);
	if (drift.length)
		return {
			code: 3,
			status: "modified-owned-files",
			message: "modified owned files were retained with ownership evidence",
			details: { drift },
		};
	if (!lost && !exactState(p.codexHome, source, true))
		return {
			code: 3,
			status: "public-state-mismatch",
			message: "public state does not match the owned manifest",
		};
	let unlock: () => void;
	try {
		unlock = acquireLock(p.lock);
	} catch {
		return {
			code: 3,
			status: "lock-contended",
			message: "another operation holds the lock",
		};
	}
	try {
		if (lost)
			return (
				dropLostRegistration(p.codexHome, source) ||
				conflict("uninstall", context) ||
				finishUninstall(manifest, source, context)
			);
		writeJournal(
			p.journal,
			{
				operation: "uninstall",
				step: "started",
				oldSource: source,
				completed: [],
			},
			context,
		);
		const rollback = (wasInterrupted: boolean): Result => {
			const restored = restoreOld(p.codexHome, source);
			let result: Result;
			if (restored) {
				rmSync(p.journal, { force: true });
				result = {
					code: 1,
					status: "rolled-back",
					message: `uninstall ${wasInterrupted ? "interrupted" : "failed"}; prior public state was restored`,
				};
			} else {
				writeJournal(
					p.journal,
					{
						operation: "uninstall",
						step: "restore-partial",
						oldSource: source,
						error: "public removal or restore failed",
					},
					context,
				);
				result = {
					code: 5,
					status: "partial",
					message: `uninstall ${wasInterrupted ? "interrupted" : "failed"} and restore finality is unknown`,
				};
			}
			return wasInterrupted ? interruption(result) : result;
		};
		if (pluginRemove(p.codexHome).status !== 0) return rollback(false);
		writeJournal(
			p.journal,
			{
				operation: "uninstall",
				step: "old-plugin-removed",
				oldSource: source,
				completed: ["old-plugin-removed"],
			},
			context,
		);
		if (interrupted(context, "after-uninstall-plugin-remove"))
			return rollback(true);
		if (marketplaceRemove(p.codexHome).status !== 0) return rollback(false);
		writeJournal(
			p.journal,
			{
				operation: "uninstall",
				step: "old-marketplace-removed",
				oldSource: source,
				completed: ["old-plugin-removed", "old-marketplace-removed"],
			},
			context,
		);
		if (interrupted(context, "after-uninstall-marketplace-remove"))
			return rollback(true);
		if (!exactState(p.codexHome, null, false)) {
			const restored = restoreOld(p.codexHome, source);
			if (restored) {
				rmSync(p.journal, { force: true });
				return {
					code: 1,
					status: "rolled-back",
					message: "uninstall failed; prior public state was restored",
				};
			}
			writeJournal(p.journal, {
				operation: "uninstall",
				step: "restore-partial",
				oldSource: source,
				error: "public removal or restore failed",
			});
			return {
				code: 5,
				status: "partial",
				message: "uninstall failed and restore finality is unknown",
			};
		}
		return finishUninstall(manifest, source, context);
	} finally {
		unlock!();
	}
}

export function run(
	command: string,
	options: Options = {},
	context: PathContext = {},
): Result {
	try {
		if (command === "doctor") return doctor(context);
		if (command === "install")
			return installOrUpdate("install", options, context);
		if (command === "update")
			return installOrUpdate("update", options, context);
		if (command === "uninstall") return uninstall(options, context);
		return { code: 2, status: "usage", message: "unknown command" };
	} catch (error) {
		if (error instanceof MetadataError)
			return { code: 3, status: "safety-refusal", message: error.message };
		return { code: 5, status: "partial", message: String(error) };
	}
}
