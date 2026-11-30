import test from "node:test";
import assert from "node:assert/strict";
import {
	cpSync,
	existsSync,
	linkSync,
	mkdtempSync,
	mkdirSync,
	readFileSync,
	readdirSync,
	renameSync,
	rmSync,
	symlinkSync,
	writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { spawnSync } from "node:child_process";
import ts from "typescript";

const assets = resolve("dist/assets/marketplace/plugins/ccl-skills");

function copyRuntime(home) {
	const runtime = join(home, ".config/opencode/ccl-skills/runtime");
	mkdirSync(runtime, { recursive: true });
	for (const path of ["hooks", "scripts/owner-dispatch", "agent-context"]) {
		cpSync(join(assets, path), join(runtime, path), { recursive: true });
	}
	return runtime;
}

function copyOwnerSkill(home) {
	const dir = join(home, ".config/opencode/skills/multi-agent-delegation");
	cpSync(join(assets, "skills/multi-agent-delegation"), dir, { recursive: true });
	return dir;
}

async function loadPlugin(home, directory, client = {}, installedModulePath) {
	const source = readFileSync(join(assets, "packages/opencode-plugin/ccl-skills.ts"), "utf8");
	const output = ts.transpileModule(source, {
		compilerOptions: { module: ts.ModuleKind.ES2022, target: ts.ScriptTarget.ES2022 },
	}).outputText;
	const modulePath = installedModulePath ?? join(mkdtempSync(join(tmpdir(), "ccl-opencode-plugin-")), "ccl-skills.mjs");
	mkdirSync(dirname(modulePath), { recursive: true });
	writeFileSync(modulePath, output);
	const previousHome = process.env.HOME;
	process.env.HOME = home;
	try {
		const module = await import(`${pathToFileURL(modulePath).href}?v=${Date.now()}-${Math.random()}`);
		// OpenCode treats every runtime export as a plugin entry point.
		for (const [name, entry] of Object.entries(module)) {
			assert.equal(typeof entry, "function", `OpenCode plugin export ${name} must be a function`);
		}
		return { module, hooks: await module.CclSkills({ directory, worktree: directory, client }) };
	} finally {
		if (previousHome === undefined) delete process.env.HOME;
		else process.env.HOME = previousHome;
	}
}

function initProtectedRepo(root) {
	mkdirSync(root, { recursive: true });
	assert.equal(spawnSync("git", ["init", "-q", root]).status, 0);
	writeFileSync(join(root, ".worktree-only"), "\n");
}

function commandHooks() {
	const manifest = JSON.parse(readFileSync(join(assets, "hooks/hooks.json"), "utf8"));
	return [...new Set(Object.values(manifest.hooks)
		.flatMap((groups) => groups)
		.flatMap((group) => group.hooks)
		.map((hook) => hook.command.match(/hooks\/([^"/]+\.sh)/)?.[1])
		.filter(Boolean))].sort();
}

function traceRuntimeHooks(runtime) {
	for (const script of commandHooks()) {
		const installed = join(runtime, "hooks", script);
		renameSync(installed, `${installed}.real`);
		writeFileSync(installed, `#!/bin/sh\nprintf '%s\\n' '${script}' >> "$CCL_HOOK_TRACE"\nexec bash "$0.real" "$@"\n`, { mode: 0o755 });
	}
}

test("OpenCode delivers task entry before analysis even with an existing bootstrap", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-entry-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(home);
	mkdirSync(project);
	copyRuntime(home);
	const { hooks } = await loadPlugin(home, project);
	const system = { system: ["existing ccl-skills-routing bootstrap"] };
	for (const sessionID of ["entry-a", "entry-a", "entry-b"]) {
		await hooks["experimental.chat.system.transform"]({ sessionID }, system);
		assert.equal(system.system.filter((entry) => entry.includes("<ccl-task-entry>")).length, 1);
	}
	assert.match(system.system.join("\n"), /Before task-specific investigation or substantive analysis/);
	assert.match(system.system.join("\n"), /\*\*product-rd-workflow\*\*/);
	assert.match(system.system.join("\n"), /\*\*defect-diagnosis\*\*/);
	const fresh = { system: ["existing ccl-skills-routing bootstrap"] };
	await hooks["experimental.chat.system.transform"]({ sessionID: "entry-b" }, fresh);
	assert.equal(fresh.system.filter((entry) => entry.includes("<ccl-task-entry>")).length, 1);
});

test("OpenCode binding inventory covers every command hook", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-bindings-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(home);
	mkdirSync(project);
	await loadPlugin(home, project);
	// Inspect the private inventory without exporting it to the host loader.
	const source = ts.createSourceFile("ccl-skills.ts",
		readFileSync(join(assets, "packages/opencode-plugin/ccl-skills.ts"), "utf8"),
		ts.ScriptTarget.Latest, true);
	const binding = source.statements.filter(ts.isVariableStatement)
		.flatMap((statement) => [...statement.declarationList.declarations])
		.find((declaration) => declaration.name.getText(source) === "OPENCODE_HOOK_BINDINGS");
	assert.ok(binding && ts.isCallExpression(binding.initializer));
	const inventory = binding.initializer.arguments[0];
	assert.ok(ts.isObjectLiteralExpression(inventory));
	assert.deepEqual(inventory.properties.map((property) => property.name.text).sort(), commandHooks());
});

test("OpenCode runs the headless background guard without an inherited Claude Code entrypoint", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-headless-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(home);
	mkdirSync(project);
	const runtime = copyRuntime(home);
	const seen = join(root, "entrypoint-seen");
	// A spy in place of the guard records what the adapter hands it.
	writeFileSync(join(runtime, "hooks/headless-background-stop.sh"),
		`#!/bin/sh\ncat >/dev/null\nprintf '%s' "\${CLAUDE_CODE_ENTRYPOINT-unset}" > '${seen}'\n`, { mode: 0o755 });
	const previous = process.env.CLAUDE_CODE_ENTRYPOINT;
	process.env.CLAUDE_CODE_ENTRYPOINT = "sdk-cli";
	let hooks;
	try {
		({ hooks } = await loadPlugin(home, project));
		await hooks.event({ event: { type: "session.status", properties: { sessionID: "inherited", status: { type: "idle" } } } });
		assert.equal(readFileSync(seen, "utf8"), "unset");
	} finally {
		if (hooks) await hooks.dispose();
		if (previous === undefined) delete process.env.CLAUDE_CODE_ENTRYPOINT;
		else process.env.CLAUDE_CODE_ENTRYPOINT = previous;
	}
});

test("OpenCode edit isolation resolves toplevel, git-dir, and git-common-dir in one git rev-parse call", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-revparse-"));
	const home = join(root, "home"), primary = join(root, "primary"), linked = join(root, "linked");
	mkdirSync(home);
	initProtectedRepo(primary);
	writeFileSync(join(primary, "README.md"), "seed\n");
	assert.equal(spawnSync("git", ["-C", primary, "add", "."]).status, 0);
	assert.equal(spawnSync("git", ["-C", primary, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "init"]).status, 0);
	assert.equal(spawnSync("git", ["-C", primary, "worktree", "add", "-q", "-b", "feat/one-revparse", linked]).status, 0);
	copyRuntime(home);

	const shimDir = join(root, "git-shim");
	const revParseLog = join(root, "rev-parse.log");
	const realGit = spawnSync("sh", ["-c", "command -v git"], { encoding: "utf8" }).stdout.trim();
	mkdirSync(shimDir);
	writeFileSync(join(shimDir, "git"), `#!/bin/sh
case "$*" in
  *rev-parse*) printf '%s\\n' "$*" >> '${revParseLog}' ;;
esac
exec '${realGit}' "$@"
`, { mode: 0o755 });

	const previousPath = process.env.PATH;
	let hooks;
	try {
		({ hooks } = await loadPlugin(home, linked));
		writeFileSync(revParseLog, "");
		process.env.PATH = `${shimDir}:${previousPath}`;
		await assert.doesNotReject(() => hooks["tool.execute.before"](
			{ tool: "write", sessionID: "revparse-linked", callID: "w-linked" },
			{ args: { filePath: join(linked, "notes.txt"), content: "ok\n" } },
		));
		const linkedCalls = readFileSync(revParseLog, "utf8").trim().split("\n").filter((line) => line.startsWith("rev-parse "));
		// ccl-skills.ts runs `git rev-parse ...` in `cwd` (without `-C`); shell hooks pass `-C`.
		assert.equal(linkedCalls.length, 1, `expected 1 plugin git rev-parse call on linked worktree edit, got ${linkedCalls.length}: ${linkedCalls.join(" | ")}`);

		await assert.rejects(() => hooks["tool.execute.before"](
			{ tool: "write", sessionID: "revparse-primary", callID: "w-primary" },
			{ args: { filePath: join(primary, "README.md"), content: "blocked\n" } },
		), /\.worktree-only/);
	} finally {
		process.env.PATH = previousPath;
		if (hooks) await hooks.dispose();
		rmSync(root, { recursive: true, force: true });
	}
});

test("OpenCode blocks apply_patch targets in a protected primary checkout", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-apply-patch-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(home);
	initProtectedRepo(project);
	copyRuntime(home);
	const { hooks } = await loadPlugin(home, project);
	try {
		for (const [callID, patchText] of [
			["call-add", `*** Begin Patch\n*** Add File: ${join(project, "blocked.txt")}\n+blocked\n*** End Patch`],
			["call-move-out", `*** Begin Patch\n*** Update File: ${join(project, "source.txt")}\n*** Move to: ${join(root, "outside.txt")}\n@@\n-old\n+new\n*** End Patch`],
			["call-move-in", `*** Begin Patch\n*** Update File: ${join(root, "outside.txt")}\n*** Move to: ${join(project, "destination.txt")}\n@@\n-old\n+new\n*** End Patch`],
		]) {
			await assert.rejects(
				() => hooks["tool.execute.before"](
					{ tool: "apply_patch", sessionID: "apply-patch", callID },
					{ args: { patchText } },
				),
				/worktree guard blocked this edit/,
			);
		}
	} finally {
		await hooks.dispose();
	}
});

test("OpenCode fails closed when a safety hook runtime is unavailable", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-missing-runtime-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(home);
	mkdirSync(project);
	const { hooks } = await loadPlugin(home, project);
	await assert.rejects(
		() => hooks["tool.execute.before"](
			{ tool: "write", sessionID: "missing-runtime", callID: "call-1" },
			{ args: { filePath: join(project, "blocked.txt"), content: "blocked" } },
		),
		/hook runtime is unavailable|could not run/i,
	);
	await hooks.dispose();
});

test("OpenCode runs Bash when the broad-test guard fails and blocks on its deny", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-broad-test-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(home);
	mkdirSync(project);
	const runtime = copyRuntime(home);
	const guard = join(runtime, "hooks/guard-broad-local-test.sh");
	const { hooks } = await loadPlugin(home, project);
	try {
		writeFileSync(guard, "#!/bin/sh\ncat >/dev/null\nexit 1\n", { mode: 0o755 });
		await hooks["tool.execute.before"](
			{ tool: "bash", sessionID: "broad-test", callID: "broken-guard" },
			{ args: { command: "git status" } },
		);
		writeFileSync(guard, `#!/bin/sh
cat >/dev/null
printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"broad-test-denied"}}\\n'
`, { mode: 0o755 });
		await assert.rejects(
			() => hooks["tool.execute.before"](
				{ tool: "bash", sessionID: "broad-test", callID: "denied" },
				{ args: { command: "npm test" } },
			),
			/broad-test-denied/,
		);
	} finally {
		await hooks.dispose();
	}
});

test("OpenCode native events execute the installed CCL hook runtime", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-runtime-"));
	const home = join(root, "home"), project = join(root, "project"), runtimeTmp = join(root, "tmp");
	mkdirSync(home);
	mkdirSync(project);
	mkdirSync(runtimeTmp);
	const runtime = copyRuntime(home);
	const ownerDir = copyOwnerSkill(home);

	// Make the Stop behavior deterministic without depending on a repository-specific
	// owner-dispatch boundary; the adapter still executes the installed script path.
	writeFileSync(join(runtime, "hooks/owner-dispatch-stop.sh"), `#!/bin/sh
input=$(cat)
transcript=$(printf '%s' "$input" | jq -r '.transcript_path // empty')
file_path_seen=0
secret_seen=0
grep -q '"file_path":' "$transcript" && file_path_seen=1
grep -Eq 'super-secret-(prompt|file-content)' "$transcript" && secret_seen=1
printf '{"decision":"block","reason":"stop-backstop-fired:file_path=%s:secret=%s"}\\n' "$file_path_seen" "$secret_seen"
	`, { mode: 0o755 });
	writeFileSync(join(runtime, "hooks/skill-extraction-gate-stop.sh"), "#!/bin/sh\ncat >/dev/null\n", { mode: 0o755 });
	traceRuntimeHooks(runtime);

	const prompts = [];
	const client = { session: { promptAsync: async (value) => { prompts.push(value); } } };
	const previousTmp = process.env.TMPDIR;
	const previousTrace = process.env.CCL_HOOK_TRACE;
	const trace = join(root, "hook-trace.txt");
	process.env.TMPDIR = runtimeTmp;
	process.env.CCL_HOOK_TRACE = trace;
	let hooks;
	try {
		({ hooks } = await loadPlugin(home, project, client));
		const system = { system: [] };
		await hooks["experimental.chat.system.transform"]({ sessionID: "runtime-session" }, system);
		assert.match(system.system.join("\n"), /ccl-skills-routing/);

		await hooks["chat.message"](
			{ sessionID: "runtime-session" },
			{ message: { role: "user" }, parts: [{ type: "text", text: "合并" }] },
		);
		await hooks["tool.execute.before"](
			{ tool: "bash", sessionID: "runtime-session", callID: "merge-1" },
			{ args: { command: "gh pr merge 123 --merge" } },
		);

		await hooks["chat.message"](
			{ sessionID: "runtime-session" },
			{ message: { role: "user" }, parts: [{ type: "text", text: "继续检查 super-secret-prompt" }] },
		);
		await assert.rejects(
			() => hooks["tool.execute.before"](
				{ tool: "bash", sessionID: "runtime-session", callID: "merge-2" },
				{ args: { command: "gh pr merge 123 --merge" } },
			),
			/merge authorization|合并授权|blocked/i,
		);

		const blockedTask = { args: { description: "inspect", prompt: "Review the change" } };
		await assert.rejects(
			() => hooks["tool.execute.before"](
				{ tool: "task", sessionID: "runtime-session", callID: "task-blocked" },
				blockedTask,
			),
			/delegation-owner guard/i,
		);
		await hooks["tool.execute.before"](
			{ tool: "skill", sessionID: "runtime-session", callID: "skill-1" },
			{ args: { name: "multi-agent-delegation" } },
		);
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "runtime-session", callID: "skill-1", args: { name: "multi-agent-delegation" } },
			{ output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } },
		);
		const task = { args: { description: "inspect", prompt: "Review the change" } };
		await hooks["tool.execute.before"](
			{ tool: "task", sessionID: "runtime-session", callID: "task-1" },
			task,
		);
		assert.match(task.args.prompt, /ccl-skills-subagent-routing/);
		assert.match(task.args.prompt, /ccl-skills/);
		await hooks.event({ event: { type: "session.compacted", properties: { sessionID: "runtime-session" } } });

		await hooks["tool.execute.before"](
			{ tool: "write", sessionID: "runtime-session", callID: "write-1" },
			{ args: { filePath: join(project, "evidence.txt"), content: "super-secret-file-content" } },
		);

		const after = { title: "merge", output: "merged", metadata: { exitCode: 0 } };
		await hooks["tool.execute.after"](
			{ tool: "bash", sessionID: "runtime-session", callID: "merge-1", args: { command: "gh pr merge 123 --merge" } },
			after,
		);
		assert.match(after.output, /worktree-isolation/);

		await hooks.event({ event: { type: "session.status", properties: { sessionID: "runtime-session", status: { type: "idle" } } } });
		assert.equal(prompts.length, 1);
		assert.match(JSON.stringify(prompts[0]), /stop-backstop-fired:file_path=1:secret=0/);
		assert.deepEqual([...new Set(readFileSync(trace, "utf8").trim().split("\n"))].sort(), commandHooks());
	} finally {
		if (hooks) await hooks.dispose();
		if (previousTmp === undefined) delete process.env.TMPDIR;
		else process.env.TMPDIR = previousTmp;
		if (previousTrace === undefined) delete process.env.CCL_HOOK_TRACE;
		else process.env.CCL_HOOK_TRACE = previousTrace;
	}
	assert.deepEqual(readdirSync(runtimeTmp).filter((entry) => entry.startsWith("ccl-skills-opencode-")), []);
});

test("OpenCode routes successful actor compaction to the shared reset", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-compact-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(home);
	mkdirSync(project);
	const runtime = copyRuntime(home), ownerDir = copyOwnerSkill(home);
	const receipt = join(root, "compact.json");
	// A transport spy keeps this boundary test independent of checkpoint policy.
	writeFileSync(join(runtime, "hooks/skill-context-compact.sh"), `#!/bin/sh
input=$(cat)
printf '%s\\n' "$input" >> '${receipt}'
printf '%s\\n' '{}'
`, { mode: 0o755 });
	const { hooks } = await loadPlugin(home, project);
	try {
		await hooks.event({ event: { type: "session.created", properties: { info: { id: "child", parentID: "parent" } } } });
		await hooks["tool.execute.before"]({ tool: "skill", sessionID: "child", callID: "old-read" }, { args: { name: "multi-agent-delegation" } });
		await hooks.event({ event: { type: "session.compacting", properties: { sessionID: "child" } } });
		assert.equal(existsSync(receipt), false, "a compaction request is not completion");
		await hooks.event({ event: { type: "session.compacted", properties: {} } });
		assert.equal(existsSync(receipt), false, "missing actor must not fall back to another session");
		await hooks.event({ event: { type: "session.compacted", properties: { info: { id: "parent" } } } });
		assert.equal(existsSync(receipt), false, "compaction requires the documented sessionID field");
		await hooks.event({ event: { type: "session.compacted", properties: { sessionID: "child" } } });
		assert.equal(existsSync(receipt), true, "successful compaction must execute the shared reset");
		const calls = readFileSync(receipt, "utf8").trim().split("\n").map((line) => JSON.parse(line));
		assert.deepEqual(calls.map((call) => call.hook_event_name), ["PreCompact", "PostCompact"]);
		const input = calls[1];
		assert.equal(input.hook_event_name, "PostCompact");
		assert.equal(input.session_id, "child");
		assert.equal(input.agent_id, "child");
		assert.notEqual(input.transcript_path, input.agent_transcript_path);
		assert.equal(existsSync(input.agent_transcript_path), true);
		assert.match(readFileSync(input.agent_transcript_path, "utf8"), /"subtype":"compact_boundary"/);
		await hooks["tool.execute.after"]({ tool: "skill", sessionID: "child", callID: "old-read" }, { output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } });
		assert.doesNotMatch(readFileSync(input.agent_transcript_path, "utf8"), /ccl-skills:multi-agent-delegation/, "completion of a pre-compaction request is stale");
		await hooks["tool.execute.before"]({ tool: "skill", sessionID: "child", callID: "fresh-read" }, { args: { name: "multi-agent-delegation" } });
		await hooks["tool.execute.after"]({ tool: "skill", sessionID: "child", callID: "fresh-read" }, { output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } });
		assert.match(readFileSync(input.agent_transcript_path, "utf8"), /ccl-skills:multi-agent-delegation/);
	} finally {
		await hooks.dispose();
		rmSync(root, { recursive: true, force: true });
	}
});

test("OpenCode completed compaction reopens source and delegation checkpoints only for that actor", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-checkpoint-"));
	const home = join(root, "home"), project = join(root, "project"), state = join(root, "tmp");
	mkdirSync(project, { recursive: true });
	mkdirSync(state);
	copyRuntime(home);
	const ownerDir = copyOwnerSkill(home);
	const { hooks } = await loadPlugin(home, project);
	const previousTmp = process.env.TMPDIR;
	process.env.TMPDIR = state;
	const load = async (sessionID, callID) => {
		const args = { name: "multi-agent-delegation" };
		await hooks["tool.execute.before"]({ tool: "skill", sessionID, callID }, { args });
		await hooks["tool.execute.after"]({ tool: "skill", sessionID, callID }, { output: "loaded", metadata: { name: args.name, dir: ownerDir } });
	};
	const dispatch = (sessionID) => hooks["tool.execute.before"]({ tool: "task", sessionID, callID: "dispatch" }, { args: { prompt: "Inspect synthetic input. required_skills: []" } });
	const edit = (sessionID, file) => hooks["tool.execute.before"]({ tool: "write", sessionID, callID: "edit" }, { args: { filePath: join(project, file), content: "synthetic" } });
	try {
		await hooks.event({ event: { type: "session.created", properties: { info: { id: "child", parentID: "parent" } } } });
		await load("parent", "parent-load");
		await load("child", "child-load");
		await assert.doesNotReject(() => dispatch("parent"));
		await assert.doesNotReject(() => dispatch("child"));
		await assert.doesNotReject(() => edit("child", "notes.txt"));
		await assert.rejects(() => edit("child", "source.py"), /First source-edit skill checkpoint/);
		await assert.doesNotReject(() => edit("child", "source.py"), "one delivery attempt is a bounded replan, not approval proof");
		await hooks.event({ event: { type: "session.compacted", properties: { sessionID: "child" } } });
		await assert.doesNotReject(() => dispatch("parent"));
		await assert.rejects(() => dispatch("child"), /Delegation skill checkpoint/);
		await assert.rejects(() => edit("child", "source.py"), /First source-edit skill checkpoint/);
		await load("child", "fresh-child-load");
		await assert.doesNotReject(() => dispatch("child"));
	} finally {
		await hooks.dispose();
		if (previousTmp === undefined) delete process.env.TMPDIR;
		else process.env.TMPDIR = previousTmp;
		rmSync(root, { recursive: true, force: true });
	}
});

test("OpenCode first delegation checkpoint requires a completed native skill load from the CCL source", async (t) => {
	for (const [label, args, resultName, source, completed, allowed] of [
		["native", { name: "multi-agent-delegation" }, "multi-agent-delegation", "owned", true, true],
		["pending", { name: "multi-agent-delegation" }, "multi-agent-delegation", "owned", false, false],
		["old-shape", { skill: "ccl-skills:multi-agent-delegation" }, "multi-agent-delegation", "owned", true, false],
		["missing-name", {}, "multi-agent-delegation", "owned", true, false],
		["malformed-name", { name: ["multi-agent-delegation"] }, "multi-agent-delegation", "owned", true, false],
		["scoped-caller", { name: "ccl-skills:multi-agent-delegation" }, "multi-agent-delegation", "owned", true, false],
		["unowned-source", { name: "multi-agent-delegation" }, "multi-agent-delegation", "external", true, false],
		["result-mismatch", { name: "multi-agent-delegation" }, "different-skill", "owned", true, false],
		["missing-result", { name: "multi-agent-delegation" }, undefined, "owned", true, false],
		["no-request", { name: "multi-agent-delegation" }, "multi-agent-delegation", "owned", true, false],
		["different-call", { name: "multi-agent-delegation" }, "multi-agent-delegation", "owned", true, false],
	]) await t.test(label, async () => {
		const root = mkdtempSync(join(tmpdir(), "ccl-native-owner-"));
		const home = join(root, "home"), project = join(root, "project");
		mkdirSync(project, { recursive: true });
		copyRuntime(home);
		const ownerDir = copyOwnerSkill(home);
		const externalDir = join(root, "external/multi-agent-delegation");
		cpSync(ownerDir, externalDir, { recursive: true });
		const { hooks } = await loadPlugin(home, project);
		const sessionID = `native-${label}`;
		try {
			if (label !== "no-request") await hooks["tool.execute.before"]({ tool: "skill", sessionID, callID: "load" }, { args });
			if (completed) await hooks["tool.execute.after"](
				{ tool: "skill", sessionID, callID: label === "different-call" ? "unrelated" : "load", args },
				{ output: "loaded", metadata: { name: resultName, dir: source === "owned" ? ownerDir : externalDir } },
			);
			const dispatch = () => hooks["tool.execute.before"](
				{ tool: "task", sessionID, callID: "dispatch" },
				{ args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } },
			);
			if (allowed) await assert.doesNotReject(dispatch);
			else await assert.rejects(dispatch, /delegation-owner guard/i);
		} finally { await hooks.dispose(); }
	});
});

test("OpenCode owner evidence binds inactive progressive-disclosure files to the active skill", async (t) => {
	const cases = [
		...['source', 'project', 'compatibility'].flatMap((layout) => ['matching', 'reference', 'script'].map((change) => [layout, change])),
		['source', 'missing-reference'], ['source', 'extra-script'], ['source', 'extra-repo-test-script'], ['source', 'tampered-shared-repo-test-script'], ['source', 'symlink-repo-test-script'], ['source', 'hardlink-repo-test-script'], ['source', 'symlink-reference'],
		['source-active', 'edited'], ['project-active', 'edited'],
	];
	for (const [layout, change] of cases) await t.test(`${layout}-${change}`, async () => {
		const root = mkdtempSync(join(tmpdir(), "ccl-owner-closure-"));
		const home = join(root, 'home'), project = join(root, 'project');
		mkdirSync(project, { recursive: true });
		const runtime = copyRuntime(home), active = copyOwnerSkill(home);
		const reference = 'references/owner-probe.md', script = 'scripts/owner-probe.sh';
		mkdirSync(join(active, 'scripts'), { recursive: true });
		writeFileSync(join(active, 'SKILL.md'), `${readFileSync(join(active, 'SKILL.md'), 'utf8')}\nRead [owner probe](${reference}) and run ${script}.\n`);
		writeFileSync(join(active, reference), 'Require the delegated task owner.\n');
		writeFileSync(join(active, script), '#!/bin/sh\nexit 0\n');
		let dir, modulePath;
		if (layout.startsWith('source')) {
			dir = join(project, 'skills/multi-agent-delegation');
			cpSync(active, dir, { recursive: true });
			cpSync(join(assets, '.claude-plugin'), join(project, '.claude-plugin'), { recursive: true });
			if (layout === 'source-active') {
				for (const path of ['hooks', 'scripts/owner-dispatch', 'agent-context']) cpSync(join(assets, path), join(project, path), { recursive: true });
				modulePath = join(project, 'packages/opencode-plugin/ccl-skills.mjs');
				renameSync(runtime, `${runtime}-unused`);
			}
		} else if (layout.startsWith('project')) {
			dir = join(project, '.opencode/skills/multi-agent-delegation');
			cpSync(active, dir, { recursive: true });
			cpSync(runtime, join(project, '.opencode/ccl-skills/runtime'), { recursive: true });
			if (layout === 'project-active') modulePath = join(project, '.opencode/plugins/ccl-skills.mjs');
		} else {
			dir = join(home, '.agents/skills/multi-agent-delegation');
			cpSync(active, dir, { recursive: true });
			writeFileSync(join(home, '.config/opencode/ccl-skills/install-manifest.json'), JSON.stringify({ installer: 'scripts/install-opencode.sh', install_mode: 'global' }));
		}
		if (change === 'reference' || change === 'edited') writeFileSync(join(dir, reference), 'Different reference instructions.\n');
		if (change === 'script' || change === 'edited') writeFileSync(join(dir, script), '#!/bin/sh\nexit 42\n');
		if (change === 'missing-reference') rmSync(join(dir, reference));
		if (change === 'extra-script') writeFileSync(join(dir, 'scripts/extra.sh'), 'exit 42\n');
		if (change === 'extra-repo-test-script') {
			writeFileSync(join(dir, 'scripts/test_synthetic.sh'), '#!/bin/sh\nexit 0\n');
			writeFileSync(join(dir, 'scripts/smoke.test.sh'), '#!/bin/sh\nexit 0\n');
		}
		if (change === 'tampered-shared-repo-test-script') {
			writeFileSync(join(active, 'scripts/test_shared.sh'), '#!/bin/sh\nexit 0\n');
			writeFileSync(join(dir, 'scripts/test_shared.sh'), '#!/bin/sh\nexit 99\n');
		}
		if (change === 'symlink-repo-test-script') {
			symlinkSync(join(active, reference), join(dir, 'scripts/test_symlink.sh'));
		}
		if (change === 'hardlink-repo-test-script') {
			linkSync(join(active, reference), join(dir, 'scripts/test_hardlink.sh'));
		}
		if (change === 'symlink-reference') {
			rmSync(join(dir, reference));
			symlinkSync(join(active, reference), join(dir, reference));
		}
		assert.deepEqual(readFileSync(join(dir, 'SKILL.md')), readFileSync(join(active, 'SKILL.md')));
		const { hooks } = await loadPlugin(home, project, {}, modulePath);
		try {
			const args = { name: 'multi-agent-delegation' }, sessionID = `${layout}-${change}`;
			const dispatch = () => hooks['tool.execute.before']({ tool: 'task', sessionID, callID: 'dispatch' }, { args: { description: 'inspect', prompt: 'Inspect a file. required_skills: []' } });
			// Test the first dispatch after the candidate read. The bounded cold
			// checkpoint is covered separately and must not consume this attempt.
			await hooks['tool.execute.before']({ tool: 'skill', sessionID, callID: 'load' }, { args });
			await hooks['tool.execute.after']({ tool: 'skill', sessionID, callID: 'load', args }, { output: 'loaded', metadata: { name: args.name, dir } });
			if (change === 'matching' || change === 'edited' || change === 'extra-repo-test-script') await assert.doesNotReject(dispatch);
			else await assert.rejects(dispatch, /delegation-owner guard/);
		} finally { await hooks.dispose(); }
	});
});

test("OpenCode owner evidence follows supported CCL skill layouts independently of the runtime location", async (t) => {
	for (const layout of ["global-native", "project-native", "project-with-global-runtime", "project-drifted-global", "project-runtime-edited", "source-with-global-runtime", "source-drifted-global", "source-runtime", "source-runtime-edited", "source-wrong-manifest", "compatibility", "unreceipted-compatibility", "drifted-compatibility"]) await t.test(layout, async () => {
		const root = mkdtempSync(join(tmpdir(), "ccl-skill-layout-"));
		const home = join(root, "home"), project = join(root, "project");
		mkdirSync(project, { recursive: true });
		const runtime = copyRuntime(home);
		let dir = copyOwnerSkill(home), modulePath;
		if (layout.startsWith("source")) {
			dir = join(project, "skills/multi-agent-delegation");
			cpSync(join(assets, "skills/multi-agent-delegation"), dir, { recursive: true });
			cpSync(join(assets, ".claude-plugin"), join(project, ".claude-plugin"), { recursive: true });
			if (layout === "source-wrong-manifest") writeFileSync(join(project, ".claude-plugin/plugin.json"), JSON.stringify({ name: "other-plugin", skills: "./skills/" }));
			if (layout.startsWith("source-runtime")) {
				for (const path of ["hooks", "scripts/owner-dispatch", "agent-context"]) cpSync(join(assets, path), join(project, path), { recursive: true });
				modulePath = join(project, "packages/opencode-plugin/ccl-skills.mjs");
				renameSync(runtime, `${runtime}-unused`);
			}
		} else if (layout.startsWith("project")) {
			cpSync(runtime, join(project, ".opencode/ccl-skills/runtime"), { recursive: true });
			dir = join(project, ".opencode/skills/multi-agent-delegation");
			cpSync(join(assets, "skills/multi-agent-delegation"), dir, { recursive: true });
			if (layout === "project-native" || layout === "project-runtime-edited") modulePath = join(project, ".opencode/plugins/ccl-skills.mjs");
		} else if (layout.includes("compatibility")) {
			dir = join(home, ".agents/skills/multi-agent-delegation");
			cpSync(join(assets, "skills/multi-agent-delegation"), dir, { recursive: true });
			if (layout !== "unreceipted-compatibility") writeFileSync(join(home, ".config/opencode/ccl-skills/install-manifest.json"), JSON.stringify({ installer: "scripts/install-opencode.sh", install_mode: "global" }));
			if (layout === "drifted-compatibility") writeFileSync(join(dir, "SKILL.md"), "---\nname: multi-agent-delegation\n---\nDifferent instructions\n");
		}
		if (layout.endsWith("-edited") || layout.endsWith("-drifted-global")) writeFileSync(join(dir, "SKILL.md"), "---\nname: multi-agent-delegation\n---\nDifferent instructions\n");
		const { hooks } = await loadPlugin(home, project, {}, modulePath);
		try {
			const args = { name: "multi-agent-delegation" }, sessionID = `layout-${layout}`;
			await hooks["tool.execute.before"]({ tool: "skill", sessionID, callID: "load" }, { args });
			await hooks["tool.execute.after"]({ tool: "skill", sessionID, callID: "load", args }, { output: "loaded", metadata: { name: args.name, dir } });
			const dispatch = () => hooks["tool.execute.before"]({ tool: "task", sessionID, callID: "dispatch" }, { args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } });
			if (["unreceipted-compatibility", "drifted-compatibility", "source-wrong-manifest", "source-drifted-global", "project-drifted-global"].includes(layout)) await assert.rejects(dispatch, /delegation-owner guard/);
			else await assert.doesNotReject(dispatch);
		} finally { await hooks.dispose(); }
	});
});

test("OpenCode pairs omitted and empty callID across before/after, rolls back failed before, and bounds pendingSkills", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-callid-"));
	const home = join(root, "home"), project = join(root, "project"), state = join(root, "tmp");
	mkdirSync(home);
	mkdirSync(project, { recursive: true });
	mkdirSync(state);
	copyRuntime(home);
	const ownerDir = copyOwnerSkill(home);
	const protectedRepo = join(root, "protected");
	initProtectedRepo(protectedRepo);
	const previousTmp = process.env.TMPDIR;
	process.env.TMPDIR = state;
	const { hooks } = await loadPlugin(home, project);
	try {
		// 1. Omitted callID on Skill before/after (including out-of-order parallel completions) pairs and authorizes Task dispatch.
		const secondarySkillDir = join(home, ".config/opencode/skills/product-rd-workflow");
		cpSync(join(assets, "skills/product-rd-workflow"), secondarySkillDir, { recursive: true });
		await hooks["tool.execute.before"](
			{ tool: "skill", sessionID: "omitted-callid" },
			{ args: { name: "multi-agent-delegation" } },
		);
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "omitted-callid", args: { name: "multi-agent-delegation" } },
			{ output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } },
		);
		await assert.doesNotReject(() => hooks["tool.execute.before"](
			{ tool: "task", sessionID: "omitted-callid" },
			{ args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } },
		));
		await hooks["tool.execute.after"](
			{ tool: "task", sessionID: "omitted-callid", args: {} },
			{ output: "ok", metadata: {} },
		);

		await hooks["tool.execute.before"](
			{ tool: "skill", sessionID: "parallel-omitted-callid" },
			{ args: { name: "multi-agent-delegation" } },
		);
		await hooks["tool.execute.before"](
			{ tool: "skill", sessionID: "parallel-omitted-callid" },
			{ args: { name: "product-rd-workflow" } },
		);
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "parallel-omitted-callid", args: { name: "product-rd-workflow" } },
			{ output: "loaded", metadata: { name: "product-rd-workflow", dir: secondarySkillDir } },
		);
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "parallel-omitted-callid", args: { name: "multi-agent-delegation" } },
			{ output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } },
		);
		await assert.doesNotReject(() => hooks["tool.execute.before"](
			{ tool: "task", sessionID: "parallel-omitted-callid" },
			{ args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } },
		));
		await hooks["tool.execute.after"](
			{ tool: "task", sessionID: "parallel-omitted-callid", args: {} },
			{ output: "ok", metadata: {} },
		);

		// 2. Empty-string callID ("") behaves identically to omitted callID, and transcript IDs match 1:1.
		await hooks["tool.execute.before"](
			{ tool: "skill", sessionID: "empty-callid", callID: "" },
			{ args: { name: "multi-agent-delegation" } },
		);
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "empty-callid", callID: "", args: { name: "multi-agent-delegation" } },
			{ output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } },
		);
		await assert.doesNotReject(() => hooks["tool.execute.before"](
			{ tool: "task", sessionID: "empty-callid", callID: "" },
			{ args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } },
		));
		await hooks["tool.execute.after"](
			{ tool: "task", sessionID: "empty-callid", callID: "", args: {} },
			{ output: "ok", metadata: {} },
		);
		const stateDir = readdirSync(state).find((entry) => entry.startsWith("ccl-skills-opencode-"));
		assert.ok(stateDir, "expected OpenCode bridge state dir");
		const jsonlFiles = readdirSync(join(state, stateDir)).filter((entry) => entry.endsWith(".jsonl"));
		for (const file of jsonlFiles) {
			const events = readFileSync(join(state, stateDir, file), "utf8").trim().split("\n").filter(Boolean).map((line) => JSON.parse(line));
			const uses = events.filter((e) => e.type === "assistant").map((e) => e.message.content[0].id);
			const results = events.filter((e) => e.type === "user").map((e) => e.message.content[0].tool_use_id);
			assert.deepEqual(results, uses, "every omitted/empty callID tool_result must match its tool_use id");
			assert.ok(uses.every((id) => id && id !== "unknown-call"));
		}

		// 3. Aborted tool.execute.before (without callID) rolls back queued synthetic ID so next call pairs cleanly.
		const protectedHooks = (await loadPlugin(home, protectedRepo)).hooks;
		try {
			await assert.rejects(
				() => protectedHooks["tool.execute.before"](
					{ tool: "write", sessionID: "rollback-session" },
					{ args: { filePath: join(protectedRepo, "blocked.txt"), content: "x" } },
				),
				/worktree guard blocked this edit/,
			);
			await assert.rejects(
				() => protectedHooks["tool.execute.before"](
					{ tool: "task", sessionID: "rollback-session" },
					{ args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } },
				),
				/delegation-owner guard/i,
			);
			await protectedHooks["tool.execute.before"](
				{ tool: "skill", sessionID: "rollback-session" },
				{ args: { name: "multi-agent-delegation" } },
			);
			await protectedHooks["tool.execute.after"](
				{ tool: "skill", sessionID: "rollback-session", args: { name: "multi-agent-delegation" } },
				{ output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } },
			);
			await assert.doesNotReject(() => protectedHooks["tool.execute.before"](
				{ tool: "task", sessionID: "rollback-session" },
				{ args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } },
			));
			await protectedHooks["tool.execute.after"](
				{ tool: "task", sessionID: "rollback-session", args: {} },
				{ output: "ok", metadata: {} },
			);
			for (const dir of readdirSync(state).filter((entry) => entry.startsWith("ccl-skills-opencode-"))) {
				for (const file of readdirSync(join(state, dir)).filter((entry) => entry.endsWith(".jsonl"))) {
					const events = readFileSync(join(state, dir, file), "utf8").trim().split("\n").filter(Boolean).map((line) => JSON.parse(line));
					const uses = events.filter((e) => e.type === "assistant").map((e) => e.message.content[0].id);
					const results = events.filter((e) => e.type === "user").map((e) => e.message.content[0].tool_use_id);
					assert.deepEqual(results, uses, "aborted before without callID must not shift subsequent same-tool callID pairing");
				}
			}
		} finally {
			await protectedHooks.dispose();
		}

		// 3b. Unmatched skillHint in after (unqueued valid name or invalid name) does not steal another queued skill's synthetic callID.
		await hooks["tool.execute.before"](
			{ tool: "skill", sessionID: "unmatched-hint-session" },
			{ args: { name: "multi-agent-delegation" } },
		);
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "unmatched-hint-session", args: { name: "unqueued-valid-skill" } },
			{ output: "ignored", metadata: { name: "unqueued-valid-skill", dir: secondarySkillDir } },
		);
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "unmatched-hint-session", args: { name: "INVALID_SKILL!" } },
			{ output: "ignored", metadata: { name: "INVALID_SKILL!", dir: secondarySkillDir } },
		);
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "unmatched-hint-session", args: { name: "multi-agent-delegation" } },
			{ output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } },
		);
		await assert.doesNotReject(
			() => hooks["tool.execute.before"](
				{ tool: "task", sessionID: "unmatched-hint-session" },
				{ args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } },
			),
			"unmatched skillHint in after must not steal another queued skill's synthetic callID",
		);
		await hooks["tool.execute.after"](
			{ tool: "task", sessionID: "unmatched-hint-session", args: {} },
			{ output: "ok", metadata: {} },
		);

		// 4. >64 orphaned Skill before calls evict oldest entries per session (without evicting other sessions) and still allow fresh loads.
		await hooks["tool.execute.before"](
			{ tool: "skill", sessionID: "other-session-ok", callID: "keep-me" },
			{ args: { name: "multi-agent-delegation" } },
		);
		for (let i = 0; i < 65; i++) {
			await hooks["tool.execute.before"](
				{ tool: "skill", sessionID: "bounded-explicit", callID: `exp-${i}` },
				{ args: { name: "multi-agent-delegation" } },
			);
		}
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "other-session-ok", callID: "keep-me", args: { name: "multi-agent-delegation" } },
			{ output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } },
		);
		await assert.doesNotReject(
			() => hooks["tool.execute.before"](
				{ tool: "task", sessionID: "other-session-ok", callID: "other-session-task" },
				{ args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } },
			),
			"one session flooding >64 pending skills must not evict another session's pending skill",
		);
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "bounded-explicit", callID: "exp-0", args: { name: "multi-agent-delegation" } },
			{ output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } },
		);
		await assert.rejects(
			() => hooks["tool.execute.before"](
				{ tool: "task", sessionID: "bounded-explicit", callID: "exp-task-stale" },
				{ args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } },
			),
			/delegation-owner guard/,
			"oldest explicit-callID pendingSkill beyond 64 must be evicted",
		);
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "bounded-explicit", callID: "exp-64", args: { name: "multi-agent-delegation" } },
			{ output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } },
		);
		await assert.doesNotReject(() => hooks["tool.execute.before"](
			{ tool: "task", sessionID: "bounded-explicit", callID: "exp-task-ok" },
			{ args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } },
		));

		await hooks["tool.execute.before"](
			{ tool: "skill", sessionID: "bounded-session" },
			{ args: { name: "multi-agent-delegation" } },
		);
		for (let i = 0; i < 64; i++) {
			await hooks["tool.execute.before"](
				{ tool: "skill", sessionID: "bounded-session" },
				{ args: { name: "product-rd-workflow" } },
			);
		}
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "bounded-session", args: { name: "multi-agent-delegation" } },
			{ output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } },
		);
		await assert.rejects(
			() => hooks["tool.execute.before"](
				{ tool: "task", sessionID: "bounded-session" },
				{ args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } },
			),
			/delegation-owner guard/,
			"oldest synthetic-callID entry beyond 64 must be evicted",
		);
		await hooks["tool.execute.before"](
			{ tool: "skill", sessionID: "bounded-session" },
			{ args: { name: "multi-agent-delegation" } },
		);
		await hooks["tool.execute.after"](
			{ tool: "skill", sessionID: "bounded-session", args: { name: "multi-agent-delegation" } },
			{ output: "loaded", metadata: { name: "multi-agent-delegation", dir: ownerDir } },
		);
		await assert.doesNotReject(() => hooks["tool.execute.before"](
			{ tool: "task", sessionID: "bounded-session" },
			{ args: { description: "inspect", prompt: "Inspect a file. required_skills: []" } },
		));
	} finally {
		await hooks.dispose();
		if (previousTmp === undefined) delete process.env.TMPDIR;
		else process.env.TMPDIR = previousTmp;
		rmSync(root, { recursive: true, force: true });
	}
});

test("OpenCode surfaces candidate stack owner and hazard micro-cards on deny and post-checkpoint allow without mutating edit args", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-hazard-"));
	const home = join(root, "home"), project = join(root, "project"), state = join(root, "tmp");
	mkdirSync(home);
	mkdirSync(project, { recursive: true });
	mkdirSync(state);
	copyRuntime(home);
	const previousTmp = process.env.TMPDIR;
	process.env.TMPDIR = state;
	const { hooks } = await loadPlugin(home, project);
	try {
		const firstArgs = {
			filePath: join(project, "order.go"),
			content: "package order\nfunc spawn() { go func() {}() }\n",
		};
		await assert.rejects(
			async () => {
				await hooks["tool.execute.before"](
					{ tool: "write", sessionID: "haz-oc", callID: "w-1" },
					{ args: firstArgs },
				);
			},
			(err) => {
				assert.match(String(err), /ccl-skills:go-microservice-dev/);
				assert.match(String(err), /\[ccl-hazard-card:concurrency\]/);
				return true;
			},
		);
		assert.deepEqual(Object.keys(firstArgs).sort(), ["content", "filePath"]);

		// Post-checkpoint edit introducing a transaction hazard allows before, leaves args untouched,
		// and appends the hazard micro-card once to tool.execute.after output.output.
		const editArgs = {
			filePath: join(project, "order.go"),
			oldString: "func spawn()",
			newString: "err := db.Transaction(func(tx *gorm.DB) error { return nil })",
		};
		const listHazardClaims = () => readdirSync(state)
			.filter((name) => name.startsWith("ccl-skill-loading-"))
			.flatMap((entry) => readdirSync(join(state, entry)).flatMap((actorDir) => readdirSync(join(state, entry, actorDir)).filter((f) => f.startsWith("hazard-"))));
		const claimsAfterFirstDeny = listHazardClaims().sort();
		await assert.doesNotReject(() => hooks["tool.execute.before"](
			{ tool: "edit", sessionID: "haz-oc", callID: "e-2" },
			{ args: editArgs },
		));
		assert.deepEqual(
			listHazardClaims().sort(),
			claimsAfterFirstDeny,
			"M12: tool.execute.before must defer allow hazard claims until output.output accepts card",
		);
		assert.deepEqual(Object.keys(editArgs).sort(), ["filePath", "newString", "oldString"]);
		const afterOut = { title: "edit", output: "Applied edit.", metadata: {} };
		await hooks["tool.execute.after"](
			{ tool: "edit", sessionID: "haz-oc", callID: "e-2", args: editArgs },
			afterOut,
		);
		assert.match(afterOut.output, /Applied edit\./);
		assert.match(afterOut.output, /\[ccl-hazard-card:tx_money_auth\]/, "M11: tool.execute.after must append hazard micro-card to output.output");

		// Repeating the same hazard tag in the same epoch does not re-append the card.
		await hooks["tool.execute.before"](
			{ tool: "edit", sessionID: "haz-oc", callID: "e-3" },
			{ args: editArgs },
		);
		const repeatOut = { title: "edit", output: "Applied second edit.", metadata: {} };
		await hooks["tool.execute.after"](
			{ tool: "edit", sessionID: "haz-oc", callID: "e-3", args: editArgs },
			repeatOut,
		);
		assert.equal(repeatOut.output, "Applied second edit.");

		// Multi-target apply_patch where target 2 is denied in a protected primary checkout
		// does not consume target 1's hazard claim: retrying target 1 alone delivers its card.
		const protectedPrimary = join(root, "protected-primary");
		initProtectedRepo(protectedPrimary);
		const rejectedPatch = [
			"*** Begin Patch",
			`*** Update File: ${join(project, "retry_worker.go")}`,
			"@@",
			"+rdb.SetNX(ctx, key, val, ttl)",
			`*** Update File: ${join(protectedPrimary, "blocked.go")}`,
			"@@",
			"+package blocked",
			"*** End Patch",
		].join("\n");
		await assert.rejects(
			() => hooks["tool.execute.before"](
				{ tool: "apply_patch", sessionID: "haz-oc", callID: "p-denied" },
				{ args: { patchText: rejectedPatch } },
			),
			/worktree guard blocked this edit/,
		);
		const retrySingleArgs = {
			filePath: join(project, "retry_worker.go"),
			content: "package order\nfunc lock() { rdb.SetNX(ctx, key, val, ttl) }\n",
		};
		await assert.doesNotReject(() => hooks["tool.execute.before"](
			{ tool: "write", sessionID: "haz-oc", callID: "w-retry-ok" },
			{ args: retrySingleArgs },
		));
		const retryAfterOut = { title: "write", output: "Wrote retry_worker.go.", metadata: {} };
		await hooks["tool.execute.after"](
			{ tool: "write", sessionID: "haz-oc", callID: "w-retry-ok", args: retrySingleArgs },
			retryAfterOut,
		);
		assert.match(retryAfterOut.output, /\[ccl-hazard-card:retry_idempotency\]/);

		// Permitted multi-target apply_patch (including .mts / .cjs targets) scans read-only in
		// tool.execute.before and claims once after output.output accepts the card in tool.execute.after.
		const pyTrace = join(root, "py-commit-trace.log");
		writeFileSync(pyTrace, "");
		const pyShimDir = join(root, "py-shim");
		mkdirSync(pyShimDir);
		const realPython = spawnSync("sh", ["-c", "command -v python3"], { encoding: "utf8" }).stdout.trim();
		writeFileSync(join(pyShimDir, "python3"), `#!/bin/sh
case "$*" in
  *--scan-hazards-batch*) printf 'scan\\n' >> '${pyTrace}' ;;
  *--claim-hazards-tags*) printf 'claim\\n' >> '${pyTrace}' ;;
  *skill-loading.py*) printf 'single:%s\\n' "$*" >> '${pyTrace}' ;;
esac
exec '${realPython}' "$@"
`, { mode: 0o755 });
		const allowedMultiPatch = [
			"*** Begin Patch",
			`*** Add File: ${join(project, "migrations/001_schema.sql")}`,
			"+ALTER TABLE orders ADD COLUMN status VARCHAR(32);",
			`*** Add File: ${join(project, "client.mts")}`,
			"+export const k = 1;",
			`*** Add File: ${join(project, "worker.cjs")}`,
			"+module.exports = {};",
			`*** Add File: ${join(project, "README.md")}`,
			"+notes",
			"*** End Patch",
		].join("\n");
		const baselineHazardClaims = listHazardClaims().sort();
		const prevPath = process.env.PATH;
		process.env.PATH = `${pyShimDir}:${prevPath}`;
		try {
			// Aborted multi-target call (tool.execute.before runs, tool.execute.after never runs)
			// must leave zero new hazard-* claims on disk so subsequent edits still receive the card.
			await assert.doesNotReject(() => hooks["tool.execute.before"](
				{ tool: "apply_patch", sessionID: "haz-oc", callID: "p-aborted" },
				{ args: { patchText: allowedMultiPatch } },
			));
			assert.deepEqual(
				listHazardClaims().sort(),
				baselineHazardClaims,
				"aborted OpenCode multi-target before-hook must stay read-only with zero new hazard-* claims",
			);

			// Concurrent overlapping multi-target calls: both run tool.execute.before, then both run
			// tool.execute.after; atomic --claim-hazards-tags emits contract_schema in exactly one output.
			await assert.doesNotReject(() => hooks["tool.execute.before"](
				{ tool: "apply_patch", sessionID: "haz-oc", callID: "p-allowed-a" },
				{ args: { patchText: allowedMultiPatch } },
			));
			await assert.doesNotReject(() => hooks["tool.execute.before"](
				{ tool: "apply_patch", sessionID: "haz-oc", callID: "p-allowed-b" },
				{ args: { patchText: allowedMultiPatch } },
			));
			assert.deepEqual(
				listHazardClaims().sort(),
				baselineHazardClaims,
				"tool.execute.before must not persist hazard-* claims prior to tool.execute.after delivery",
			);
			const multiAfterOutA = { title: "apply_patch", output: "Patched 4 files (A).", metadata: {} };
			const multiAfterOutB = { title: "apply_patch", output: "Patched 4 files (B).", metadata: {} };
			await Promise.all([
				hooks["tool.execute.after"](
					{ tool: "apply_patch", sessionID: "haz-oc", callID: "p-allowed-a", args: { patchText: allowedMultiPatch } },
					multiAfterOutA,
				),
				hooks["tool.execute.after"](
					{ tool: "apply_patch", sessionID: "haz-oc", callID: "p-allowed-b", args: { patchText: allowedMultiPatch } },
					multiAfterOutB,
				),
			]);
			const deliveredBatchOutputs = [multiAfterOutA.output, multiAfterOutB.output].filter((out) =>
				/\[ccl-hazard-card:contract_schema\]/.test(out),
			);
			assert.equal(
				deliveredBatchOutputs.length,
				1,
				`concurrent multi-target tool.execute.after must emit contract_schema card once, got ${deliveredBatchOutputs.length}`,
			);
		} finally {
			process.env.PATH = prevPath;
		}
		const pyCalls = readFileSync(pyTrace, "utf8").trim().split("\n").filter(Boolean);
		assert.equal(pyCalls.filter((line) => line === "scan").length, 3, `expected 3 --scan-hazards-batch calls, got: ${pyCalls.join(", ")}`);
		assert.equal(pyCalls.filter((line) => line === "claim").length, 1, `expected 1 post-output --claim-hazards-tags call after host-boundary dedupe, got: ${pyCalls.join(", ")}`);
		assert.equal(
			listHazardClaims().length,
			baselineHazardClaims.length + 1,
			"completed multi-target tool.execute.after must persist exactly 1 new hazard-* directory",
		);
		await hooks["tool.execute.before"](
			{ tool: "edit", sessionID: "haz-oc", callID: "e-post-batch" },
			{ args: { filePath: join(project, "client.mts"), oldString: "k = 1", newString: "k = 2" } },
		);
		const postBatchOut = { title: "edit", output: "Updated client.mts.", metadata: {} };
		await hooks["tool.execute.after"](
			{ tool: "edit", sessionID: "haz-oc", callID: "e-post-batch", args: {} },
			postBatchOut,
		);
		assert.equal(postBatchOut.output, "Updated client.mts.", "already-claimed hazard tag must not repeat on subsequent edit");

		// Contingent post-output claim & helper interruption resilience on a fresh session:
		// 1) If output.output rejects mutation (throwing setter), zero memory or disk claims are recorded;
		// 2) If --claim-hazards-tags fails/interrupts after output.output accepted the card, output.output
		//    keeps the card and host-side deduplication still suppresses duplicate emissions in that epoch.
		await assert.rejects(() => hooks["tool.execute.before"](
			{ tool: "write", sessionID: "haz-contingent", callID: "hc-seed" },
			{ args: { filePath: join(project, "hc_seed.go"), content: "package order\n" } },
		));
		const contingentPatch = [
			"*** Begin Patch",
			`*** Add File: ${join(project, "hc_one.go")}`,
			"+package order\n+func bg() { go func() {}() }",
			`*** Add File: ${join(project, "hc_two.go")}`,
			"+package order",
			"*** End Patch",
		].join("\n");
		const beforeRejectClaims = listHazardClaims().sort();
		await hooks["tool.execute.before"](
			{ tool: "apply_patch", sessionID: "haz-contingent", callID: "hc-reject" },
			{ args: { patchText: contingentPatch } },
		);
		const throwingOutput = {};
		Object.defineProperty(throwingOutput, "output", {
			get() { return "readonly"; },
			set() { throw new Error("host rejected output mutation"); },
		});
		await hooks["tool.execute.after"](
			{ tool: "apply_patch", sessionID: "haz-contingent", callID: "hc-reject", args: { patchText: contingentPatch } },
			throwingOutput,
		);
		assert.deepEqual(
			listHazardClaims().sort(),
			beforeRejectClaims,
			"rejected output.output mutation must not persist hazard-* claims on disk",
		);
		// Single-target edit with rejected output.output also leaves zero disk claims.
		await hooks["tool.execute.before"](
			{ tool: "write", sessionID: "haz-contingent", callID: "hc-single-reject" },
			{ args: { filePath: join(project, "hc_single.go"), content: "package order\nfunc tx() { db.Transaction(fn) }\n" } },
		);
		await hooks["tool.execute.after"](
			{ tool: "write", sessionID: "haz-contingent", callID: "hc-single-reject", args: {} },
			throwingOutput,
		);
		assert.deepEqual(
			listHazardClaims().sort(),
			beforeRejectClaims,
			"rejected single-target output.output mutation must not persist hazard-* claims on disk",
		);

		// Partial retention: setter retains first card (concurrency) and truncates second card (tx_money_auth);
		// OpenCode records and claims ONLY concurrency so tx_money_auth still fires on the next edit.
		const twoCardArgs = {
			filePath: join(project, "hc_partial.go"),
			content: "package order\nfunc both() { go func() { db.Transaction(fn) }() }\n",
		};
		await hooks["tool.execute.before"](
			{ tool: "write", sessionID: "haz-contingent", callID: "hc-partial-1" },
			{ args: twoCardArgs },
		);
		let storedPartial = "Applied partial.";
		const truncatingFirstOnly = {};
		Object.defineProperty(truncatingFirstOnly, "output", {
			get() { return storedPartial; },
			set(val) {
				const blocks = String(val).split("\n\n");
				storedPartial = blocks.slice(0, 2).join("\n\n");
			},
		});
		await hooks["tool.execute.after"](
			{ tool: "write", sessionID: "haz-contingent", callID: "hc-partial-1", args: twoCardArgs },
			truncatingFirstOnly,
		);
		assert.match(storedPartial, /\[ccl-hazard-card:concurrency\]/);
		assert.doesNotMatch(storedPartial, /\[ccl-hazard-card:tx_money_auth\]/);
		assert.equal(listHazardClaims().length, beforeRejectClaims.length + 1, "partial output must claim only the 1 retained card");

		await hooks["tool.execute.before"](
			{ tool: "write", sessionID: "haz-contingent", callID: "hc-partial-2" },
			{ args: twoCardArgs },
		);
		const secondPartialOut = { title: "write", output: "Applied followup.", metadata: {} };
		await hooks["tool.execute.after"](
			{ tool: "write", sessionID: "haz-contingent", callID: "hc-partial-2", args: twoCardArgs },
			secondPartialOut,
		);
		assert.doesNotMatch(secondPartialOut.output, /\[ccl-hazard-card:concurrency\]/, "retained card 1 must not repeat");
		assert.match(secondPartialOut.output, /\[ccl-hazard-card:tx_money_auth\]/, "truncated card 2 must deliver on followup edit");

		// 64-bit st_ino above Number.MAX_SAFE_INTEGER (9007199254740993 = 2^53 + 1) survives
		// OpenCode JSON.parse / JSON.stringify wire-epoch round-trip and persists disk claim.
		const bigInodeShim = join(root, "py-big-inode-shim");
		mkdirSync(bigInodeShim);
		const runtimeSl = join(home, ".config/opencode/ccl-skills/runtime/hooks/skill-loading.py");
		writeFileSync(join(bigInodeShim, "python3"), `#!/bin/sh
case "$*" in
  *skill-loading.py*)
    shift
    exec '${realPython}' -c '
import importlib.util, sys
from types import SimpleNamespace
spec = importlib.util.spec_from_file_location("sl", "'"${runtimeSl}"'")
sl = importlib.util.module_from_spec(spec); spec.loader.exec_module(sl)
real_reg = sl.regular_info
sl.regular_info = lambda p: SimpleNamespace(st_dev=9007199254740995, st_ino=9007199254740993, st_size=real_reg(p).st_size)
sys.argv = ["skill-loading.py"] + sys.argv[1:]
sys.exit(sl.main())
' "$@"
    ;;
esac
exec '${realPython}' "$@"
`, { mode: 0o755 });
		const prevBigPath = process.env.PATH;
		process.env.PATH = `${bigInodeShim}:${prevBigPath}`;
		try {
			await assert.rejects(() => hooks["tool.execute.before"](
				{ tool: "write", sessionID: "haz-big-ino", callID: "bi-seed" },
				{ args: { filePath: join(project, "bi_seed.go"), content: "package order\n" } },
			));
			const beforeBigClaims = listHazardClaims().length;
			await hooks["tool.execute.before"](
				{ tool: "write", sessionID: "haz-big-ino", callID: "bi-allow" },
				{ args: { filePath: join(project, "bi_work.go"), content: "package order\nfunc r() { rdb.SetNX(ctx, k, v, ttl) }\n" } },
			);
			const bigOut = { title: "write", output: "Wrote bi_work.go.", metadata: {} };
			await hooks["tool.execute.after"](
				{ tool: "write", sessionID: "haz-big-ino", callID: "bi-allow", args: {} },
				bigOut,
			);
			assert.match(bigOut.output, /\[ccl-hazard-card:retry_idempotency\]/);
			assert.equal(
				listHazardClaims().length,
				beforeBigClaims + 1,
				"M24: 64-bit st_ino above Number.MAX_SAFE_INTEGER must persist disk claim across OpenCode JSON round-trip",
			);
		} finally {
			process.env.PATH = prevBigPath;
		}

		// Delayed after-callback across an epoch advance must not reserve old scan's tag in new epoch.
		await hooks["tool.execute.before"](
			{ tool: "write", sessionID: "haz-contingent", callID: "hc-delayed-epoch" },
			{ args: { filePath: join(project, "hc_epoch.sql"), content: "ALTER TABLE orders ADD COLUMN note TEXT;\n" } },
		);
		const ocBridgeDir = readdirSync(state).find((entry) => entry.startsWith("ccl-skills-opencode-"));
		assert.ok(ocBridgeDir);
		const contingentKey = (await import("node:crypto")).createHash("sha256").update("haz-contingent").digest("hex");
		const contingentJsonl = join(state, ocBridgeDir, `${contingentKey}.jsonl`);
		writeFileSync(contingentJsonl, `${readFileSync(contingentJsonl, "utf8")}{"type":"system","subtype":"compact_boundary"}\n`);
		await assert.rejects(() => hooks["tool.execute.before"](
			{ tool: "write", sessionID: "haz-contingent", callID: "hc-new-epoch-seed" },
			{ args: { filePath: join(project, "hc_seed2.go"), content: "package order\n" } },
		));
		const delayedEpochOut = { title: "write", output: "Delayed completion from old epoch.", metadata: {} };
		await hooks["tool.execute.after"](
			{ tool: "write", sessionID: "haz-contingent", callID: "hc-delayed-epoch", args: {} },
			delayedEpochOut,
		);
		await hooks["tool.execute.before"](
			{ tool: "write", sessionID: "haz-contingent", callID: "hc-new-epoch-fresh" },
			{ args: { filePath: join(project, "hc_epoch2.sql"), content: "ALTER TABLE orders ADD COLUMN note2 TEXT;\n" } },
		);
		const freshNewEpochOut = { title: "write", output: "Fresh edit in new epoch.", metadata: {} };
		await hooks["tool.execute.after"](
			{ tool: "write", sessionID: "haz-contingent", callID: "hc-new-epoch-fresh", args: {} },
			freshNewEpochOut,
		);
		assert.match(
			freshNewEpochOut.output,
			/\[ccl-hazard-card:contract_schema\]/,
			"delayed after-callback from prior epoch must not suppress hazard card in newer epoch",
		);

		const failClaimShim = join(root, "py-fail-claim-shim");
		mkdirSync(failClaimShim);
		writeFileSync(join(failClaimShim, "python3"), `#!/bin/sh
case "$*" in
  *--claim-hazards-tags*) exit 1 ;;
esac
exec '${realPython}' "$@"
`, { mode: 0o755 });
		const prevFailPath = process.env.PATH;
		process.env.PATH = `${failClaimShim}:${prevFailPath}`;
		try {
			await hooks["tool.execute.before"](
				{ tool: "apply_patch", sessionID: "haz-contingent", callID: "hc-claim-fail-1" },
				{ args: { patchText: contingentPatch } },
			);
			const acceptedDespiteClaimFail = { title: "apply_patch", output: "Applied contingent patch.", metadata: {} };
			await hooks["tool.execute.after"](
				{ tool: "apply_patch", sessionID: "haz-contingent", callID: "hc-claim-fail-1", args: { patchText: contingentPatch } },
				acceptedDespiteClaimFail,
			);
			assert.match(
				acceptedDespiteClaimFail.output,
				/\[ccl-hazard-card:concurrency\]/,
				"output.output must retain card even when post-append --claim-hazards-tags fails",
			);

			await hooks["tool.execute.before"](
				{ tool: "apply_patch", sessionID: "haz-contingent", callID: "hc-claim-fail-2" },
				{ args: { patchText: contingentPatch } },
			);
			const dedupedByHost = { title: "apply_patch", output: "Applied second contingent patch.", metadata: {} };
			await hooks["tool.execute.after"](
				{ tool: "apply_patch", sessionID: "haz-contingent", callID: "hc-claim-fail-2", args: { patchText: contingentPatch } },
				dedupedByHost,
			);
			assert.equal(
				dedupedByHost.output,
				"Applied second contingent patch.",
				"host-side epoch deduplication must suppress duplicate card even if disk claim failed",
			);
		} finally {
			process.env.PATH = prevFailPath;
		}

		// Ordinary non-hazard additionalContext (and CCL_DISABLE_HAZARD_CARDS=1) never alters edit output.output.
		const runtimeGuard = join(home, ".config/opencode/ccl-skills/runtime/hooks/owner-dispatch-guard.sh");
		const originalGuard = readFileSync(runtimeGuard, "utf8");
		writeFileSync(
			runtimeGuard,
			`#!/bin/sh\ncat >/dev/null\nprintf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","additionalContext":"ordinary-owner-advisory"}}\\n'\n`,
			{ mode: 0o755 },
		);
		try {
			await hooks["tool.execute.before"](
				{ tool: "edit", sessionID: "haz-oc", callID: "e-ord" },
				{ args: { filePath: join(project, "plain.go"), oldString: "a", newString: "b" } },
			);
			const ordOut = { title: "edit", output: "Unchanged edit output.", metadata: {} };
			await hooks["tool.execute.after"](
				{ tool: "edit", sessionID: "haz-oc", callID: "e-ord", args: {} },
				ordOut,
			);
			assert.equal(ordOut.output, "Unchanged edit output.", "non-hazard additionalContext must never pollute edit output.output");
		} finally {
			writeFileSync(runtimeGuard, originalGuard, { mode: 0o755 });
		}

		// Multibyte batch snippet (> 32,768 3-byte UTF-8 chars = 98,304 UTF-8 bytes) is truncated
		// strictly by UTF-8 byte count (<= 32,768 UTF-8 bytes) at valid Unicode code-point boundaries,
		// with zero pending-delivery-*.json files created at any point.
		const mbCaptureFile = join(root, "mb-batch-stdin.json");
		const mbShimDir = join(root, "py-mb-shim");
		mkdirSync(mbShimDir);
		writeFileSync(join(mbShimDir, "python3"), `#!/bin/sh
case "$*" in
  *--scan-hazards-batch*)
    tee '${mbCaptureFile}' | exec '${realPython}' "$@"
    ;;
esac
exec '${realPython}' "$@"
`, { mode: 0o755 });
		const mbPatch = [
			"*** Begin Patch",
			`*** Add File: ${join(project, "mb_one.go")}`,
			`+// ${"中".repeat(32768)}`,
			`*** Add File: ${join(project, "mb_two.go")}`,
			"+package order",
			"*** End Patch",
		].join("\n");
		assert.ok(Buffer.byteLength(mbPatch, "utf8") > 96 * 1024);
		const prevMbPath = process.env.PATH;
		process.env.PATH = `${mbShimDir}:${prevMbPath}`;
		try {
			await assert.doesNotReject(() => hooks["tool.execute.before"](
				{ tool: "apply_patch", sessionID: "haz-oc", callID: "p-mb-utf8" },
				{ args: { patchText: mbPatch } },
			));
		} finally {
			process.env.PATH = prevMbPath;
		}
		const receivedBatch = JSON.parse(readFileSync(mbCaptureFile, "utf8"));
		const sentPatchBytes = Buffer.byteLength(receivedBatch.base.tool_input.patchText, "utf8");
		assert.ok(sentPatchBytes <= 32 * 1024, `boundedBatchEditInput must cap multibyte patchText at <= 32768 UTF-8 bytes, got ${sentPatchBytes}`);
		assert.equal(receivedBatch.base.tool_input.patchText.includes("\uFFFD"), false, "truncateUtf8Bytes must cut cleanly at valid UTF-8 code-point boundary");
		for (const entry of readdirSync(state).filter((name) => name.startsWith("ccl-skill-loading-"))) {
			for (const actorDir of readdirSync(join(state, entry))) {
				const leftovers = readdirSync(join(state, entry, actorDir)).filter((f) => f.startsWith("pending-"));
				assert.deepEqual(leftovers, [], "two-phase scan/claim protocol must write zero pending-* journal files");
			}
		}
	} finally {
		await hooks.dispose();
		if (previousTmp === undefined) delete process.env.TMPDIR;
		else process.env.TMPDIR = previousTmp;
		rmSync(root, { recursive: true, force: true });
	}
});
