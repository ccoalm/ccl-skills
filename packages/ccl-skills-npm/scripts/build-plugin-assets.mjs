import { createHash } from "node:crypto";
import { catalogName, marketplace, pluginDetails } from "./antigravity-marketplace.mjs";
import { execFileSync } from "node:child_process";
import { chmodSync, lstatSync, mkdirSync, mkdtempSync, readFileSync, renameSync, rmSync, utimesSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";
import { verifyArtifact } from "./verify-artifact.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const pkg = resolve(here, "..");
const prefix = "marketplace/plugins/ccl-skills/";
const plugin = "packages/opencode-plugin/";
const manifest = ".antigravity-plugin/plugin.json";
function readInput(path) {
	const stat = lstatSync(path);
	if (!stat.isFile() || stat.nlink !== 1) throw new Error("unsafe plugin input: " + path);
	return readFileSync(path);
}
const readJson = path => JSON.parse(readInput(path));
const json = value => JSON.stringify(value, null, 2) + "\n";

// Fix the mode, member order and DOS timestamp. -X omits uid/gid and extended timestamps.
function bundle(root) {
	const members = [];
	function add(path, data, mode = 0o644) {
		if (/[\\\r\n]/.test(path) || path.split("/").some(part => !part || [".", "..", ".git"].includes(part)))
			throw new Error("unsafe archive member");
		const file = join(root, path);
		mkdirSync(dirname(file), { recursive: true });
		writeFileSync(file, data, { flag: "wx" });
		chmodSync(file, mode);
		utimesSync(file, 946684800, 946684800);
		members.push(path);
	}
	function archive() {
		const env = { PATH: process.env.PATH, TZ: "UTC", LC_ALL: "C" };
		const zip = root + ".zip";
		execFileSync("zip", ["-X", "-q", "-9", zip, "-@"], {
			cwd: root, env, input: members.sort().join("\n") + "\n", timeout: 60_000,
		});
		execFileSync("unzip", ["-tqq", zip], { env, timeout: 60_000 });
	}
	return { add, archive };
}

export function buildPluginAssets(assets, output, packed) {
	if (!lstatSync(dirname(resolve(assets))).isDirectory() || !lstatSync(assets).isDirectory())
		throw new Error("unsafe plugin input directory");
	const metadata = readInput(join(assets, "release.json"));
	if (packed && !packed.equals(metadata)) throw new Error("plugin inputs differ from the packed release");
	const release = JSON.parse(metadata);
	const { version, sourceCommit } = release;
	const { license, version: expected } = readJson(join(pkg, "package.json"));
	if (version !== expected) throw new Error("plugin version mismatch");
	execFileSync(process.execPath, [join(here, "verify-packed.mjs"), assets], { stdio: "pipe", timeout: 60_000 });
	const parent = dirname(resolve(output));
	if (!lstatSync(parent).isDirectory() || lstatSync(output, { throwIfNoEntry: false }))
		throw new Error("expected a fresh plugin output path");

	const stage = mkdtempSync(join(parent, ".plugins-"));
	try {
		const agy = bundle(join(stage, "antigravity")), oc = bundle(join(stage, "opencode"));
		const source = join(assets, prefix);
		for (const { path: entry, mode } of release.files) {
			if (!entry.startsWith(prefix)) continue;
			const path = entry.slice(prefix.length);
			const data = readInput(join(source, path));
			if (/^(skills|hooks|agent-context|scripts\/owner-dispatch)\//.test(path)) {
				if (path !== "hooks/hooks.json") agy.add(path, data, mode);
				oc.add(path.startsWith("skills/") ? path : "ccl-skills/runtime/" + path, data, mode);
			}
			if (path === "hooks.json") agy.add(path, data, mode);
			if (path.startsWith(plugin + "commands/")) oc.add(path.slice(plugin.length), data, mode);
		}
		for (const target of [agy, oc]) target.add("LICENSE", readInput(join(pkg, "LICENSE")));
		const native = readJson(join(source, manifest));
		if (native.name !== "ccl-skills" || Object.hasOwn(native, "version")) throw new Error("invalid source plugin manifest");
		if (license !== pluginDetails.license || native.homepage !== pluginDetails.homepage ||
			native.repository !== pluginDetails.author.url) throw new Error("Antigravity publisher metadata mismatch");
		agy.add(manifest, json({ ...native, ...pluginDetails, version, logo: "assets/logo.svg" }));
		agy.add("assets/logo.svg", readInput(join(here, "antigravity-logo.svg")));
		agy.add("README.md", [
			"# CCL Skills", "", native.description, "",
			"Use Git, Bash, Python 3 and jq on macOS or Linux. Review hooks.json before installing.",
			"Unpack the archive into a new directory and run `agy plugin validate .` there.",
			"If CCL is already installed, update it through its current installer.",
			"Otherwise run `agy plugin install .`, restart Antigravity and ask it to diagnose a failing test.",
			"Long skills may be truncated at activation. Ask the agent to read the complete SKILL.md.",
			"Run `agy plugin disable ccl-skills` to pause the plugin or `agy plugin uninstall ccl-skills` to remove it.", "",
		].join("\n"));
		agy.archive();
		const sha256 = createHash("sha256").update(readInput(join(stage, "antigravity.zip"))).digest("hex");
		writeFileSync(join(stage, catalogName), json(marketplace(version, sha256)), { flag: "wx", mode: 0o644 });
		rmSync(join(stage, "antigravity"), { recursive: true });

		oc.add("package.json", json({
			name: "opencode-ccl-skills", version, sourceCommit, license, type: "module",
			exports: { ".": "./dist/git.js" },
		}));
		oc.add("ccl-skills/bootstrap.md", readInput(join(source, "agent-context/session-start.md")));
		oc.add("ccl-skills/session-policy.md", readInput(join(source, "agent-context/session-policy.md")));
		for (const name of ["ccl-skills", "git"]) {
			const input = readInput(join(source, plugin, name + ".ts")).toString("utf8");
			const js = ts.transpileModule(input, {
				compilerOptions: { module: ts.ModuleKind.ES2022, target: ts.ScriptTarget.ES2022 },
			});
			oc.add("dist/" + name + ".js", js.outputText);
		}
		oc.archive();
		renameSync(stage, output);
	} finally {
		rmSync(stage, { recursive: true, force: true });
	}
	return { version, sourceCommit };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
	const { artifact, metadata } = verifyArtifact();
	const packed = execFileSync("tar", ["-xOzf", artifact, "package/dist/assets/release.json"]);
	const assets = join(pkg, "dist/assets");
	if (JSON.parse(packed).version !== metadata.version) throw new Error("plugin package version mismatch");
	const source = buildPluginAssets(assets, join(pkg, "artifacts/plugins"), packed);
	console.log(json({ status: "plugin-assets-built", ...source }));
}
