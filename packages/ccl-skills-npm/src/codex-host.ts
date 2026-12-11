import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, rmSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { isAbsolute, join, resolve } from "node:path";
import { LEGACY_REF, MARKET, REF } from "./paths.js";
import { assertSafeRoot, canonicalAlias } from "./fs-safe.js";
import { HOST_MAX_BUFFER, probeHostCommand } from "./host-probe.js";

export interface HostState {
	status: "known" | "unknown";
	marketplace: boolean;
	marketplaceSource: string | null;
	plugin: boolean;
	legacy: boolean;
	marketplaceOutput: string;
	pluginOutput: string;
}

// `codex plugin list` without a filter enumerates every configured catalog,
// including remote ones: megabytes of output and a cold fetch that can take
// minutes. Only the two marketplaces this package cares about are listed.
const LIST_MARKETS = [MARKET, "ccl-skills"] as const;
const LIST_TIMEOUT_MS = 60000;
const listArgs = (market: string) => ["plugin", "list", "-m", market];

function call(args: string[], codexHome?: string, timeout?: number) {
	const env = {
		...process.env,
		...(codexHome ? { CODEX_HOME: codexHome } : {}),
	};
	return spawnSync("codex", args, {
		encoding: "utf8",
		env,
		detached: process.platform !== "win32",
		maxBuffer: HOST_MAX_BUFFER,
		...(timeout ? { timeout, killSignal: "SIGKILL" } : {}),
	} as Parameters<typeof spawnSync>[2]);
}

export function checkHost(codexHome?: string) {
	const targetHome = codexHome || process.env.CODEX_HOME || join(process.env.HOME || "", ".codex");
	try {
		assertSafeRoot(targetHome, join(targetHome, "ccl-skills-npm"));
		try {
			if (!statSync(targetHome).isDirectory()) throw new Error(`Codex home is not a directory: ${targetHome}`);
		} catch (error) {
			if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error;
		}
	} catch (error) {
		return { ok: false as const, kind: "safety-refusal", message: String(error) };
	}
	// Codex refuses a nonexistent CODEX_HOME. Probe the binary against a private
	// empty home without creating the user's target just to discover capability.
	const temporaryHome = existsSync(targetHome) ? null : mkdtempSync(join(tmpdir(), "ccl-codex-probe-"));
	try {
		const env = { ...process.env, CODEX_HOME: temporaryHome || targetHome };
		const marketplace = probeHostCommand("codex", ["plugin", "marketplace", "list"], env);
		if (!marketplace.ok) return marketplace;
		const parsed = parseMarketplace(marketplace.stdout);
		for (const market of LIST_MARKETS) {
			const plugins = probeHostCommand("codex", listArgs(market), env, LIST_TIMEOUT_MS);
			if (!plugins.ok) return plugins;
			if (!parsed.ok || !parsePluginList(plugins.stdout, parsed.source, market).ok)
				return { ok: false as const, kind: "state-unknown", message: "Codex public state could not be verified" };
		}
		return { ok: true as const };
	} finally {
		if (temporaryHome) rmSync(temporaryHome, { recursive: true, force: true });
	}
}

export function parsePluginList(
	text: string,
	marketplaceSource: string | null,
	expectedMarketplace?: string,
): { ok: boolean; plugin: boolean; legacy: boolean } {
	const lines = text.split(/\r?\n/).filter((line) => line.trim());
	if (lines.length === 0 || (lines.length === 1 && lines[0] === "No marketplace plugins found."))
		return { ok: true, plugin: false, legacy: false };
	if (lines.length === 1) {
		const emptyMarket = lines[0].match(/^No plugins found in marketplace `([^`]+)`\.$/);
		if (emptyMarket) {
			if (expectedMarketplace && emptyMarket[1] !== expectedMarketplace)
				return { ok: false, plugin: false, legacy: false };
			return { ok: true, plugin: false, legacy: false };
		}
	}
	const header = /^PLUGIN\s+STATUS\s+VERSION\s+(?:PATH|SOURCE)\s*$/;
	const provenance = /^Marketplace `([^`]+)`$/;
	const sensitiveRefs = new Set<string>();
	let plugin = false;
	let legacy = false;
	const parseRow = (line: string, marketplace: string | null) => {
		const fourCol = line.match(
			/^(\S+)\s{2,}(\S+(?: \S+)*)\s{2,}(?!\/|https?:\/\/)(\S+)\s{2,}(\S.*)$/,
		);
		const threeCol = fourCol
			? null
			: line.match(/^(\S+)\s{2,}(not installed)\s{2,}(\S.*)$/);
		const parsedRow = fourCol
			? { ref: fourCol[1], status: fourCol[2], source: fourCol[4] }
			: threeCol
				? { ref: threeCol[1], status: threeCol[2], source: threeCol[3] }
				: null;
		if (!parsedRow) return false;
		// The npm target is a local snapshot; other rows (Git or remote
		// catalogs) may carry a URL or opaque id as SOURCE.
		if (parsedRow.ref === REF && !/^\/\S/.test(parsedRow.source)) return false;
		if (parsedRow.ref === REF || parsedRow.ref === LEGACY_REF) {
			if (
				!["not installed", "installed, enabled", "installed, disabled"].includes(
					parsedRow.status,
				)
			)
				return false;
			if (sensitiveRefs.has(parsedRow.ref)) return false;
			sensitiveRefs.add(parsedRow.ref);
			if (
				marketplace !== null &&
				((parsedRow.ref === REF && marketplace !== MARKET) ||
					(parsedRow.ref === LEGACY_REF && marketplace !== "ccl-skills"))
			)
				return false;
		}
		if (parsedRow.ref === REF && parsedRow.status === "installed, enabled") plugin = true;
		if (parsedRow.ref === LEGACY_REF && parsedRow.status.startsWith("installed,")) legacy = true;
		return true;
	};

	if (header.test(lines[0])) {
		for (const line of lines.slice(1)) if (!parseRow(line, null)) return { ok: false, plugin: false, legacy: false };
		return { ok: true, plugin, legacy };
	}
	if (!provenance.test(lines[0]))
		return { ok: false, plugin: false, legacy: false };

	const seenMarketplaces = new Set<string>();
	let index = 0;
	while (index < lines.length) {
		const match = lines[index].match(provenance);
		if (!match || index + 2 >= lines.length)
			return { ok: false, plugin: false, legacy: false };
		const marketplace = match[1];
		if (seenMarketplaces.has(marketplace))
			return { ok: false, plugin: false, legacy: false };
		seenMarketplaces.add(marketplace);
		const manifest = lines[index + 1];
		if (!isAbsolute(manifest) && !(manifest === "Remote catalog" && marketplace !== MARKET))
			return { ok: false, plugin: false, legacy: false };
		if (
			marketplace === MARKET &&
			(!isAbsolute(manifest) ||
				!marketplaceSource ||
				canonicalAlias(resolve(manifest)) !==
					canonicalAlias(
						resolve(join(marketplaceSource, ".agents/plugins/marketplace.json")),
					))
		)
			return { ok: false, plugin: false, legacy: false };
		index += 2;
		if (!header.test(lines[index]))
			return { ok: false, plugin: false, legacy: false };
		index++;
		while (index < lines.length && !provenance.test(lines[index]))
			if (!parseRow(lines[index++], marketplace))
				return { ok: false, plugin: false, legacy: false };
	}
	return { ok: true, plugin, legacy };
}

function parseMarketplace(text: string): {
	ok: boolean;
	source: string | null;
} {
	const lines = text.split(/\r?\n/).filter((line) => line.trim());
	if (lines.length === 0) return { ok: true, source: null };
	if (lines.length === 1 && lines[0] === "No plugin marketplaces in scope.")
		return { ok: true, source: null };
	if (!/^MARKETPLACE\s+ROOT\s*$/.test(lines[0]))
		return { ok: false, source: null };
	let source: string | null = null;
	const seen = new Set<string>();
	for (const line of lines.slice(1)) {
		const match = line.match(/^(\S+)\s{2,}(\S.*)$/);
		if (!match) return { ok: false, source: null };
		if (seen.has(match[1])) return { ok: false, source: null };
		seen.add(match[1]);
		if (match[1] === MARKET) {
			if (!isAbsolute(match[2])) return { ok: false, source: null };
			source = resolve(match[2]);
		}
	}
	return { ok: true, source };
}

export function publicState(codexHome: string): HostState {
	const empty = {
		marketplace: false,
		marketplaceSource: null,
		plugin: false,
		legacy: false,
		marketplaceOutput: "",
		pluginOutput: "",
	};
	if (!existsSync(codexHome)) return { status: "known", ...empty };
	const marketplace = call(["plugin", "marketplace", "list"], codexHome);
	const lists = LIST_MARKETS.map((market) => ({
		market,
		result: call(listArgs(market), codexHome, LIST_TIMEOUT_MS),
	}));
	const marketplaceOutput = `${marketplace.stdout ?? ""}${marketplace.stderr ?? ""}`;
	const pluginOutput = lists.map(({ result: l }) => `${l.stdout ?? ""}${l.stderr ?? ""}`).join("");
	const parsed = parseMarketplace(`${marketplace.stdout ?? ""}`);
	const parsedLists = lists.map(({ market, result: l }) =>
		parsePluginList(`${l.stdout ?? ""}`, parsed.source, market),
	);
	const parsedPlugins = {
		ok: parsedLists.every((l) => l.ok),
		plugin: parsedLists.some((l) => l.plugin),
		legacy: parsedLists.some((l) => l.legacy),
	};
	if (
		marketplace.error ||
		marketplace.status !== 0 ||
		lists.some(({ result: l }) => Boolean(l.error) || l.status !== 0) ||
		!parsed.ok ||
		!parsedPlugins.ok
	)
		return { status: "unknown", ...empty, marketplaceOutput, pluginOutput };
	return {
		status: "known",
		marketplace: parsed.source !== null,
		marketplaceSource: parsed.source,
		plugin: parsedPlugins.plugin,
		legacy: parsedPlugins.legacy,
		marketplaceOutput,
		pluginOutput,
	};
}

export const marketplaceAdd = (path: string, codexHome?: string) =>
	call(["plugin", "marketplace", "add", path], codexHome);
export const marketplaceRemove = (codexHome?: string) =>
	call(["plugin", "marketplace", "remove", MARKET], codexHome);
export const pluginAdd = (codexHome?: string) =>
	call(["plugin", "add", REF], codexHome);
export const pluginRemove = (codexHome?: string) =>
	call(["plugin", "remove", REF], codexHome);
