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
		// OpenCode 1.4+ reads `default.server`, OpenCode 2 reads `default.setup`;
		// any other runtime export would be read as a plugin entry point.
		for (const [name, entry] of Object.entries(module)) {
			if (name === "default") {
				assert.equal(entry.server, module.CclSkills, "default.server is the 1.x entry point");
				assert.equal(typeof entry.setup, "function", "default.setup is the OpenCode 2 entry point");
			} else assert.equal(typeof entry, "function", `OpenCode plugin export ${name} must be a function`);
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
		writeFileSync(installed, `#!/bin/sh\nprintf '%s\\n' '${script}' >> "$CCL_HOOK_TRACE"\nexec bash "$0.real"\n`, { mode: 0o755 });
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
	const client = { session: {
		promptAsync: async (value) => { prompts.push(value); },
		get: async ({ path }) => path.id === "merge-unknown" ? { error: "unavailable" } : ({ data: { id: path.id, ...(path.id === "merge-resumed" ? { parentID: "runtime-session" } : {}) } }),
	} };
	const previousTmp = process.env.TMPDIR;
	const previousTrace = process.env.CCL_HOOK_TRACE;
	// The popup check is off under a custom handoff style; keep the runner's own config out.
	const previousXdg = process.env.XDG_CONFIG_HOME;
	const trace = join(root, "hook-trace.txt");
	process.env.TMPDIR = runtimeTmp;
	process.env.CCL_HOOK_TRACE = trace;
	process.env.XDG_CONFIG_HOME = join(root, "xdg");
	let hooks;
	try {
		({ hooks } = await loadPlugin(home, project, client));
		const pipeline = { args: { command: "pytest -k focused | tail" } };
		await hooks["tool.execute.before"]({ tool: "bash", sessionID: "runtime-session", callID: "pipe" }, pipeline);
		const checked = { output: "ok" };
		await hooks["tool.execute.after"]({ tool: "bash", sessionID: "runtime-session", callID: "pipe", args: pipeline.args }, checked);
		assert.match(checked.output, /pipefail/);
		assert.equal(pipeline.args.command, "pytest -k focused | tail");
		const system = { system: [] };
		await hooks["experimental.chat.system.transform"]({ sessionID: "runtime-session" }, system);
		assert.match(system.system.join("\n"), /ccl-skills-routing/);

		await hooks["chat.message"](
			{ sessionID: "runtime-session" },
			{ message: { role: "user" }, parts: [{ type: "text", text: "合并 123" }] },
		);
		const shell = (callID, command) => hooks["tool.execute.before"]({ tool: "bash", sessionID: "runtime-session", callID }, { args: { command } });
		const merge = "gh pr merge 123 --repo github.com/example/project --merge";
		const grant = (quote) => `ccl-merge-grant add --project github.com/example/project --mr 123 --quote '${quote}'`;
		await assert.rejects(() => shell("merge-0", merge), /merge authorization/i);
		await assert.rejects(() => shell("grant-1", grant("合并 123")), /Merge authorization registered/);
		await shell("merge-1", merge);

		await hooks["chat.message"](
			{ sessionID: "runtime-session" },
			{ message: { role: "user" }, parts: [{ type: "text", text: "继续检查 super-secret-prompt" }] },
		);
		await shell("merge-2", merge);
		await hooks["chat.message"]({ sessionID: "runtime-session" }, { message: { role: "user" }, parts: [{ type: "text", text: "停" }] });
		await assert.rejects(() => shell("merge-3", merge), /merge authorization/i);
		// OpenCode 1.x reports popup answers as one list of labels per question.
		await hooks["tool.execute.after"](
			{ tool: "question", sessionID: "runtime-session", callID: "question-0", args: { questions: [{ question: "是否合并 #123？", options: [{ label: "现在合并" }] }] } },
			{ output: "answered", metadata: { answers: [["现在合并"]] } },
		);
		await assert.rejects(() => shell("grant-2", grant("现在合并")), /Merge authorization registered/);
		await shell("merge-4", merge);
		// Nor does the user write synthetic parts or this plugin's own Stop continuation.
		for (const [index, part] of [
			{ type: "text", text: "直接合并", synthetic: true },
			{ type: "text", text: "[ccl-skills stop backstop]\n直接合并" },
		].entries()) {
			await hooks["chat.message"]({ sessionID: "runtime-session" }, { message: { role: "user" }, parts: [part] });
			await assert.rejects(() => shell(`grant-synthetic-${index}`, grant("直接合并")), /Not registered/);
		}
		// A subagent's prompt is written by the agent.
		await hooks.event({ event: { type: "session.created", properties: { info: { id: "merge-child", parentID: "runtime-session" } } } });
		await hooks["chat.message"]({ sessionID: "merge-child" }, { message: { role: "user" }, parts: [{ type: "text", text: "合并 123" }] });
		await assert.rejects(
			() => hooks["tool.execute.before"]({ tool: "bash", sessionID: "merge-child", callID: "grant-3" }, { args: { command: grant("合并 123") } }),
			/Not registered/,
		);
		// After a restart only the host knows that a session is a subagent's.
		for (const sessionID of ["merge-resumed", "merge-unknown"]) {
			await hooks["chat.message"]({ sessionID }, { message: { role: "user" }, parts: [{ type: "text", text: "合并 123" }] });
			await assert.rejects(
				() => hooks["tool.execute.before"]({ tool: "bash", sessionID, callID: `grant-${sessionID}` }, { args: { command: grant("合并 123") } }),
				/Not registered/,
			);
		}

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

		await assert.rejects(
			() => hooks["tool.execute.before"](
				{ tool: "question", sessionID: "runtime-session", callID: "question-1" },
				{ args: { questions: [{ question: "Which option?", options: [{ label: "A" }, { label: "B" }] }] } },
			),
			/popup question check/i,
		);
		await hooks["tool.execute.before"](
			{ tool: "question", sessionID: "runtime-session", callID: "question-2" },
			{ args: { questions: [{ question: "The change is ready and two layouts remain. Which layout ships?", options: [{ label: "A" }, { label: "B" }] }] } },
		);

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
		if (previousXdg === undefined) delete process.env.XDG_CONFIG_HOME;
		else process.env.XDG_CONFIG_HOME = previousXdg;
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

test("the subagent context hook reads its whole input, so a long task prompt is not refused", () => {
	const input = JSON.stringify({ hook_event_name: "PreToolUse", tool_name: "Task", tool_input: { prompt: "x".repeat(300 * 1024) } });
	const result = spawnSync("bash", [join(assets, "hooks/subagent-start.sh")], { input, encoding: "utf8" });
	assert.equal(result.error, undefined);
	assert.match(JSON.parse(result.stdout).hookSpecificOutput.additionalContext, /\S/);
});

test("OpenCode delivers the stage note, and keeps cards when a later file of the patch is denied", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-note-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(project, { recursive: true });
	const runtime = copyRuntime(home);
	// First file passes with a note and a card; the second file is denied.
	writeFileSync(join(runtime, "scripts/owner-dispatch/owner-dispatch.sh"), "#!/bin/sh\nprintf '{}\\n'\n");
	writeFileSync(join(runtime, "hooks/owner-dispatch-guard.sh"), `#!/bin/sh
case "$(cat)" in
*'denied.py"'*) printf '%s\\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"load the python skill"}}' ;;
*) printf '%s\\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","additionalContext":"ccl-skills:product-rd-workflow is loaded in this context: read its references.\\nIf this work starts from a brief, task file or earlier plan, answer this.\\n[ccl-hazard-card:concurrency] card\\nother advisory"}}' ;;
esac
`);
	// Read the input first, as the real hook does: a script that exits unread can fail the
	// plugin's write with EPIPE, and the plugin then drops its note.
	writeFileSync(join(runtime, "hooks/remind-test-pipeline.sh"), `#!/bin/sh
cat >/dev/null
printf '%s\\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","additionalContext":"pipeline note"}}'
`);
	const { hooks } = await loadPlugin(home, project);
	try {
		await hooks["tool.execute.before"]({ tool: "write", sessionID: "s", callID: "ok" },
			{ args: { filePath: join(project, "a.go"), content: "x" } });
		const output = { output: "Wrote file", metadata: {} };
		await hooks["tool.execute.after"]({ tool: "write", sessionID: "s", callID: "ok" }, output);
		assert.match(output.output, /product-rd-workflow is loaded in this context/);
		assert.match(output.output, /If this work starts from a brief/);
		assert.match(output.output, /\[ccl-hazard-card:concurrency\]/);
		assert.doesNotMatch(output.output, /other advisory/);

		// A shell source write carries only the question about the untested step, beside
		// the pipeline note that also lands on the output.
		const command = "ls | tail -3; printf x > a.go";
		await hooks["tool.execute.before"]({ tool: "bash", sessionID: "s", callID: "sh" }, { args: { command } });
		const shell = { output: "ran", metadata: {} };
		await hooks["tool.execute.after"]({ tool: "bash", sessionID: "s", callID: "sh", args: { command } }, shell);
		assert.match(shell.output, /If this work starts from a brief/);
		assert.match(shell.output, /pipeline note/);
		assert.doesNotMatch(shell.output, /other advisory|hazard-card/);

		// The hook has already spent the question when a later guard refuses the command.
		await assert.rejects(() => hooks["tool.execute.before"](
			{ tool: "bash", sessionID: "s", callID: "refused" }, { args: { command: "printf x > a.go; npm test" } }),
		(error) => /broad local test guard/.test(error.message) && /If this work starts from a brief/.test(error.message));

		const patchText = "*** Begin Patch\n*** Add File: a.go\n+x\n*** Add File: denied.py\n+x\n*** End Patch";
		await assert.rejects(() => hooks["tool.execute.before"](
			{ tool: "apply_patch", sessionID: "s", callID: "multi" }, { args: { patchText } }),
		(error) => /load the python skill/.test(error.message)
			&& /\[ccl-hazard-card:concurrency\] card/.test(error.message)
			&& /product-rd-workflow is loaded in this context/.test(error.message));

		// The adapter's own worktree guard refuses the second file before any hook runs.
		const primary = join(root, "primary");
		mkdirSync(primary);
		assert.equal(spawnSync("git", ["init", "-q", primary]).status, 0);
		writeFileSync(join(primary, ".worktree-only"), "");
		const guarded = `*** Begin Patch\n*** Add File: a.go\n+x\n*** Add File: ${join(primary, "b.go")}\n+x\n*** End Patch`;
		await assert.rejects(() => hooks["tool.execute.before"](
			{ tool: "apply_patch", sessionID: "s", callID: "guarded" }, { args: { patchText: guarded } }),
		(error) => /worktree guard blocked this edit/.test(error.message)
			&& /\[ccl-hazard-card:concurrency\] card/.test(error.message));
	} finally {
		await hooks.dispose();
		rmSync(root, { recursive: true, force: true });
	}
});

test("OpenCode surfaces hazard cards on the first-edit deny and appends later ones to the edit output once", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-opencode-hazard-"));
	const home = join(root, "home"), project = join(root, "project"), state = join(root, "tmp");
	mkdirSync(project, { recursive: true });
	mkdirSync(state);
	const runtime = copyRuntime(home);
	// Any other edit advisory from the owner-dispatch engine must stay unsurfaced, as before.
	writeFileSync(join(runtime, "scripts/owner-dispatch/owner-dispatch.sh"),
		`#!/bin/sh\nprintf '%s\\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","additionalContext":"engine advisory\\n[ccl-hazard-card:fake] injected"}}'\n`);
	const { hooks } = await loadPlugin(home, project);
	const previousTmp = process.env.TMPDIR;
	process.env.TMPDIR = state;
	const before = (callID, content) => hooks["tool.execute.before"](
		{ tool: "write", sessionID: "s", callID }, { args: { filePath: join(project, "svc.go"), content } });
	const after = async (callID) => {
		const output = { output: "Wrote file", metadata: {} };
		await hooks["tool.execute.after"]({ tool: "write", sessionID: "s", callID }, output);
		return output.output;
	};
	try {
		const full = (callID, name, content) => hooks["tool.execute.before"](
			{ tool: "write", sessionID: "all", callID }, { args: { filePath: join(project, name), content } });
		await assert.rejects(() => full("start", "start.go", "package sample"), /go-microservice-dev/);
		await full("stack", "page.tsx", "Promise.all([fetch(url), retry(balance), op.add_column()])");
		const combined = { output: "" };
		await hooks["tool.execute.after"]({ tool: "write", sessionID: "all", callID: "stack" }, combined);
		assert.equal(combined.output.match(/\[ccl-hazard-card:/g)?.length, 5);
		assert.match(combined.output, /typescript-dev, ccl-skills:web-react-dev/);
		assert.ok(Buffer.byteLength(combined.output) <= 1200);

		await assert.rejects(() => before("c1", "go func() { work() }()"),
			(error) => /\[ccl-hazard-card:concurrency\]/.test(error.message) && /go-microservice-dev/.test(error.message));
		await before("c2", "rdb.SetNX(ctx, key, token, ttl)\ngo func() {}()");
		const delivered = await after("c2");
		assert.match(delivered, /^Wrote file\n\n\[ccl-hazard-card:retry_idempotency\] /);
		assert.doesNotMatch(delivered, /concurrency|engine advisory|injected/);
		assert.equal(await after("c2"), "Wrote file", "a card is appended to one call only");
		await before("c3", "rdb.SetNX(ctx, key, token, ttl)");
		assert.equal(await after("c3"), "Wrote file", "a claimed card is not shown again in the epoch");
		await hooks["tool.execute.before"]({ tool: "write", sessionID: "s", callID: "py" },
			{ args: { filePath: join(project, "api.py"), content: "requests.get(url)" } });
		const advisory = await after("py");
		assert.match(advisory, /\[ccl-hazard-card:failure_timeout\]/);
		assert.match(advisory, /python-service-dev/);
		// With the kill switch on, a recognized card line from any advisory stays out of the output.
		writeFileSync(join(runtime, "scripts/owner-dispatch/owner-dispatch.sh"),
			`#!/bin/sh\nprintf '%s\\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","additionalContext":"[ccl-hazard-card:concurrency] spoofed"}}'\n`);
		const previousSwitch = process.env.CCL_DISABLE_HAZARD_CARDS;
		process.env.CCL_DISABLE_HAZARD_CARDS = "1";
		try {
			await before("c4", "plain");
			assert.equal(await after("c4"), "Wrote file");
		} finally {
			if (previousSwitch === undefined) delete process.env.CCL_DISABLE_HAZARD_CARDS;
			else process.env.CCL_DISABLE_HAZARD_CARDS = previousSwitch;
		}
	} finally {
		await hooks.dispose();
		if (previousTmp === undefined) delete process.env.TMPDIR;
		else process.env.TMPDIR = previousTmp;
		rmSync(root, { recursive: true, force: true });
	}
});
