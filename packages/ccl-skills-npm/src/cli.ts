#!/usr/bin/env node
import { delimiter, isAbsolute, join } from "node:path";
import { accessSync, constants, statSync, readFileSync, realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { Worker } from "node:worker_threads";
import { spawn, spawnSync } from "node:child_process";
import { paths } from "./paths.js";
import { cachePath, emitNotice } from "./update-notice.js";
import type { Host, Options, Result } from "./types.js";
import { autoUpdate, isAutoUpdateHost, type AutoUpdateHost, type AutoUpdateAction } from "./auto-update.js";
const pkg = JSON.parse(
	readFileSync(
		fileURLToPath(new URL("../package.json", import.meta.url)),
		"utf8",
	),
) as { version: string };
// Display default families only. Review gates verify the actual model independently.
function reviewClients() {
	const families = { claude: "Claude", codex: "GPT", gemini: "Gemini", grok: "Grok",
		kimi: "Kimi", dsh: "DeepSeek", opencode: "configured model" };
	const dirs = (process.env.PATH ?? "").split(delimiter).filter(isAbsolute);
	return Object.entries(families).filter(([client]) => dirs.some(dir => {
		try {
			const path = join(dir, client);
			accessSync(path, constants.X_OK);
			return statSync(path).isFile();
		} catch { return false; }
	})).map(([client, family]) => ({ client, family }));
}

const HELP = `ccl-skills — npm snapshot installer for Claude Code, Codex, OpenCode, Antigravity, and dsh Skills\n\nUsage:\n  ccl-skills install [--host claude|codex|opencode|antigravity|dsh] [--json]\n  ccl-skills update [--host claude|codex|opencode|antigravity|dsh] [--yes] [--allow-downgrade] [--json]\n  ccl-skills doctor [--host claude|codex|opencode|antigravity|dsh] [--json]\n  ccl-skills uninstall [--host claude|codex|opencode|antigravity|dsh] [--yes] [--json]\n  ccl-skills auto-update enable|disable|status [--host codex|opencode|antigravity|dsh] [--json]\n\nOn macOS, schedule daily updates for Codex Git (default) or an existing npm installation of OpenCode, Antigravity or dsh Skills.\ndsh installs Skills only. Use install --host dsh to opt in. Updates include npm-managed dsh Skills.\nUpdate and uninstall are dry-run unless --yes is supplied.\nBy default update --yes upgrades the global npm package to @latest before refreshing assets.\nSet CCL_SKILLS_SKIP_SELF_UPDATE=1 for an assets-only refresh; --allow-downgrade always uses the invoked package without installing @latest first.\n\nAn interactive run other than doctor prints an update notice on stderr at most once a day.\nSet CCL_SKILLS_NO_UPDATE_NOTIFIER=1 (or NO_UPDATE_NOTIFIER) to silence it; it is\nalready silent under --json, in CI, and when output is not a terminal.`;
type Parsed = {
	direct?: { code: number; stream: "stdout" | "stderr"; text: string };
	command?: string;
	options?: Options;
	json?: boolean;
	autoUpdateAction?: AutoUpdateAction;
};
export function parseArgs(args: string[]): Parsed {
	if (
		!args.length ||
		args.includes("--help") ||
		args.includes("-h") ||
		args[0] === "help"
	)
		return { direct: { code: 0, stream: "stdout", text: HELP } };
	if (args.includes("--version"))
		return { direct: { code: 0, stream: "stdout", text: pkg.version } };
	const command = args[0], flags = args.slice(1);
	if (command === "auto-update") {
		const action = flags[0];
		let host: AutoUpdateHost = "codex", json = false, seenHost = false, invalid = false;
		for (let index = 1; index < flags.length; index++) {
			if (flags[index] === "--json" && !json) json = true;
			else if (flags[index] === "--host" && !seenHost) {
				seenHost = true;
				const value = flags[++index];
				if (!isAutoUpdateHost(value)) invalid = true;
				else host = value;
			} else invalid = true;
		}
		if (!["enable", "disable", "status"].includes(action) || invalid)
			return { direct: { code: 2, stream: "stderr", text: "Usage: ccl-skills auto-update enable|disable|status [--host codex|opencode|antigravity|dsh] [--json] (macOS; default: codex)." } };
		return { command, autoUpdateAction: action as AutoUpdateAction, options: {host}, json };
	}
	let host: Host | undefined;
	const normalizedFlags: string[] = [];
	for (let index = 0; index < flags.length; index++) {
		const flag = flags[index];
		if (flag === "--host") {
			const value = flags[++index];
			if (!["claude", "codex", "opencode", "antigravity", "dsh"].includes(value || ""))
				return {
					direct: {
						code: 2,
						stream: "stderr",
						text: "--host requires claude, codex, opencode, antigravity, or dsh.",
					},
				};
			host = value as Host;
		} else normalizedFlags.push(flag);
	}
	const allowed = new Set(["--yes", "-y", "--json", "--allow-downgrade"]);
	if (
		!["install", "update", "doctor", "uninstall"].includes(command) ||
		normalizedFlags.some((x) => !allowed.has(x))
	)
		return {
			direct: {
				code: 2,
				stream: "stderr",
				text: "Invalid command or option. Run --help.",
			},
		};
	const yes = normalizedFlags.includes("--yes") || normalizedFlags.includes("-y"),
		allowDowngrade = normalizedFlags.includes("--allow-downgrade");
	if (allowDowngrade && (command !== "update" || !yes))
		return {
			direct: {
				code: 2,
				stream: "stderr",
				text: "--allow-downgrade is valid only with update --yes.",
			},
		};
	if (command === "install" && yes)
		return {
			direct: {
				code: 2,
				stream: "stderr",
				text: "install does not accept --yes; it executes after safety checks.",
			},
		};
	return {
		command,
		options: { yes, allowDowngrade, host },
		json: normalizedFlags.includes("--json"),
	};
}
const validResult = (x: unknown): x is Result =>
	!!x &&
	typeof x === "object" &&
	[0, 1, 2, 3, 4, 5, 130].includes((x as Result).code) &&
	typeof (x as Result).status === "string" &&
	typeof (x as Result).message === "string";
export type SupervisorDeps = {
	workerFactory?: (data: unknown) => Pick<Worker, "once" | "on">;
	onSignal?: (fn: () => void) => () => void;
};
export async function supervise(
	command: string,
	options: Options,
	deps: SupervisorDeps = {},
): Promise<Result> {
	const abortBuffer = new SharedArrayBuffer(Int32Array.BYTES_PER_ELEMENT),
		abort = new Int32Array(abortBuffer);
	let signalled = false,
		settled = false,
		messages = 0;
	const worker =
		deps.workerFactory?.({ protocol: 1, command, options, abortBuffer }) ||
		new Worker(new URL("./cli-worker.js", import.meta.url), {
			workerData: { protocol: 1, command, options, abortBuffer },
		});
	const remove = (
		deps.onSignal ||
		((fn) => {
			process.on("SIGINT", fn);
			return () => process.removeListener("SIGINT", fn);
		})
	)(() => {
		signalled = true;
		Atomics.store(abort, 0, 1);
	});
	return await new Promise((resolve) => {
		const finish = (r: Result) => {
			if (settled) return;
			settled = true;
			remove();
			resolve(
				signalled && r.code !== 5 ? { ...r, code: 130, interrupted: true } : r,
			);
		};
		worker.on("message", (x) => {
			messages++;
			if (messages > 1 || !validResult(x))
				finish({
					code: 5,
					status: "worker-error",
					message: "worker protocol returned an invalid result",
				});
			else
				queueMicrotask(() => {
					if (messages === 1) finish(x);
				});
		});
		worker.once("error", () =>
			finish({
				code: 5,
				status: "worker-error",
				message: "worker failed with unknown finality",
			}),
		);
		worker.once("exit", (code) => {
			if (!settled && code !== 0)
				finish({
					code: 5,
					status: "worker-error",
					message: "worker exited without a result; finality is unknown",
				});
			else if (!settled)
				queueMicrotask(() => {
					if (!settled)
						finish({
							code: 5,
							status: "worker-error",
							message: "worker exited without a result; finality is unknown",
						});
				});
		});
	});
}
function write(stream: NodeJS.WriteStream, text: string) {
	try {
		stream.write(`${text}\n`);
	} catch (e) {
		if (
			!["EPIPE", "ERR_STREAM_DESTROYED"].includes(
				(e as NodeJS.ErrnoException).code || "",
			)
		)
			throw e;
	}
}
function selfUpdate(options: Options): Result {
	const npm = spawnSync("npm", ["install", "--global", "@ccoalm/ccl-skills@latest", "--ignore-scripts"], {
		encoding: "utf8",
		env: process.env,
	});
	if (npm.error || npm.status !== 0)
		return { code: 5, status: "package-update-failed", message: `npm global update failed (${npm.status ?? "spawn"}); host assets were not refreshed` };
	const args = ["update", ...(options.host ? ["--host", options.host] : []), "--yes", ...(options.allowDowngrade ? ["--allow-downgrade"] : []), "--json"],
		fresh = spawnSync("ccl-skills", args, {
			encoding: "utf8",
			env: { ...process.env, CCL_SKILLS_SKIP_SELF_UPDATE: "1" },
		});
	if (fresh.error || fresh.status === null)
		return { code: 5, status: "package-updated-assets-unknown", message: "npm package updated, but the fresh ccl-skills CLI could not be started" };
	try {
		const result = JSON.parse(fresh.stdout) as unknown;
		if (!validResult(result)) throw new Error("invalid result");
		return result.code === 0 ? result : { ...result, details: { ...result.details, globalPackageUpdated: true } };
	} catch {
		return { code: 5, status: "package-updated-assets-unknown", message: "npm package updated, but the fresh CLI returned an invalid result" };
	}
}
/** Secondary guidance chrome. It is handed a stderr writer only, runs after the
 * command's own output, and schedules its registry check in a detached child,
 * so it can neither reach stdout nor add latency to this invocation. */
function notifyUpdate(json: boolean): void {
	emitNotice(
		{
			current: pkg.version,
			now: Date.now(),
			env: process.env,
			stdoutTTY: !!process.stdout.isTTY,
			stderrTTY: !!process.stderr.isTTY,
			columns: process.stdout.columns,
			json,
		},
		cachePath(paths().root),
		{
			stderr: (text) => write(process.stderr, text),
			spawnCheck: () =>
				spawn(
					process.execPath,
					[fileURLToPath(new URL("./version-check.js", import.meta.url))],
					{ detached: true, stdio: "ignore" },
				).unref(),
		},
	);
}
export async function main(args: string[]): Promise<number> {
	const parsed = parseArgs(args);
	if (parsed.direct) {
		write(
			parsed.direct.stream === "stdout" ? process.stdout : process.stderr,
			parsed.direct.text,
		);
		notifyUpdate(false);
		return parsed.direct.code;
	}
	const shouldSelfUpdate = parsed.command === "update" && parsed.options!.yes && !parsed.options!.allowDowngrade && process.env.CCL_SKILLS_SKIP_SELF_UPDATE !== "1";
	let result: Result;
	if (parsed.autoUpdateAction) {
		result = await autoUpdate(parsed.autoUpdateAction, { host: parsed.options!.host as AutoUpdateHost });
	} else if (shouldSelfUpdate) {
		const preflight = await supervise("update", { ...parsed.options!, yes: false });
		result = preflight.code === 0 ? selfUpdate(parsed.options!) : preflight;
	} else {
		result = await supervise(parsed.command!, parsed.options!);
	}
	if (parsed.command === "update" && !parsed.options!.yes && process.env.CCL_SKILLS_SKIP_SELF_UPDATE !== "1" && result.code === 0)
		result = { ...result, plan: ["upgrade the global npm package @ccoalm/ccl-skills to @latest", ...(result.plan || [])] };
	if (parsed.command === "doctor") {
		const clients = reviewClients();
		const list = clients.map(({ client, family }) => client + " (" + family + ")").join(", ");
		result = { ...result, details: { ...result.details, reviewClients: clients },
			message: result.message + "\nReview clients on PATH (default families, unverified): " + (list || "none") };
	}
	write(
		process.stdout,
		parsed.json
			? JSON.stringify(result)
			: `${result.status}: ${result.message}${result.plan ? `\n${result.plan.map((x) => `- ${x}`).join("\n")}` : ""}`,
	);
	if (!parsed.autoUpdateAction && parsed.command !== "doctor") notifyUpdate(!!parsed.json);
	return result.code;
}
export function isDirectEntrypoint(
	importMetaUrl: string,
	argv1: string | undefined,
): boolean {
	if (!argv1) return false;
	try {
		return realpathSync(fileURLToPath(importMetaUrl)) === realpathSync(argv1);
	} catch {
		return false;
	}
}
process.stdout.on("error", (e) => {
	if ((e as NodeJS.ErrnoException).code === "EPIPE") process.exitCode = 0;
	else throw e;
});
process.stderr.on("error", (e) => {
	if ((e as NodeJS.ErrnoException).code === "EPIPE") process.exitCode = 0;
	else throw e;
});
if (isDirectEntrypoint(import.meta.url, process.argv[1]))
	main(process.argv.slice(2)).then((code) => {
		process.exitCode = code;
	});
