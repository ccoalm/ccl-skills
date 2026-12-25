import test from "node:test";
import assert from "node:assert/strict";
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { spawnSync } from "node:child_process";
import ts from "typescript";

// The OpenCode 2 entry point (default export `setup`) driven through a fake
// 2.4 plugin context. Shapes follow OpenCode 2.4.4: see specs/opencode-2-plugin/plan.md.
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

function git(cwd, ...args) {
	const result = spawnSync("git", ["-C", cwd, ...args], { encoding: "utf8" });
	assert.equal(result.status, 0, result.stderr);
	return result.stdout.trim();
}

// A primary checkout marked shared, plus one linked worktree.
function protectedRepo(root) {
	const primary = join(root, "primary"), linked = join(root, "linked");
	mkdirSync(primary, { recursive: true });
	git(primary, "init", "-q");
	writeFileSync(join(primary, ".worktree-only"), "\n");
	writeFileSync(join(primary, "README.md"), "seed\n");
	git(primary, "add", ".");
	git(primary, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "init");
	git(primary, "worktree", "add", "-q", "-b", "feat/v2", linked);
	return { primary, linked };
}

async function importPlugin(home) {
	const source = readFileSync(join(assets, "packages/opencode-plugin/ccl-skills.ts"), "utf8");
	const output = ts.transpileModule(source, {
		compilerOptions: { module: ts.ModuleKind.ES2022, target: ts.ScriptTarget.ES2022 },
	}).outputText;
	const moduleDir = mkdtempSync(join(tmpdir(), "ccl-opencode-v2-plugin-"));
	const modulePath = join(moduleDir, "ccl-skills.mjs");
	writeFileSync(modulePath, output);
	const previousHome = process.env.HOME;
	process.env.HOME = home;
	try {
		return await import(`${pathToFileURL(modulePath).href}?v=${Date.now()}-${Math.random()}`);
	} finally {
		rmSync(moduleDir, { recursive: true, force: true });
		if (previousHome === undefined) delete process.env.HOME;
		else process.env.HOME = previousHome;
	}
}

// Fake OpenCode 2.4 plugin context: records hook registrations, serves
// session.get from a table and records session.synthetic admissions.
function fakeContext(directory, sessions) {
	const hooks = { session: new Map(), tool: new Map() };
	const synthetic = [];
	const waiting = [];
	const queued = [];
	let closed = false;
	const events = {
		[Symbol.asyncIterator]() {
			return {
				next: () => queued.length
					? Promise.resolve({ value: queued.shift(), done: false })
					: closed ? Promise.resolve({ value: undefined, done: true }) : new Promise((resolveNext) => waiting.push(resolveNext)),
				return: () => { closed = true; while (waiting.length) waiting.shift()({ value: undefined, done: true }); return Promise.resolve({ value: undefined, done: true }); },
			};
		},
	};
	const registration = { dispose: async () => {} };
	const context = {
		app: { name: "cli", version: "2.4.4" },
		location: { directory },
		options: {},
		session: {
			hook: async (name, callback) => { hooks.session.set(name, callback); return registration; },
			get: async ({ sessionID }) => {
				const info = sessions[sessionID];
				if (!info) throw new Error(`Session not found: ${sessionID}`);
				return info;
			},
			synthetic: async (input) => { synthetic.push(input); return { id: `msg_${synthetic.length}`, type: "synthetic" }; },
		},
		tool: { hook: async (name, callback) => { hooks.tool.set(name, callback); return registration; } },
		event: { subscribe: () => events },
	};
	return {
		context,
		hooks,
		synthetic,
		emit: async (event) => {
			if (waiting.length) waiting.shift()({ value: event, done: false });
			else queued.push(event);
			await new Promise((resolveTick) => setTimeout(resolveTick, 20));
		},
	};
}

function session(id, directory, parentID, subpath) {
	return { id, projectID: "p", location: { directory }, ...(parentID ? { parentID } : {}), ...(subpath ? { subpath } : {}) };
}

async function startV2(home, directory, sessions, env = {}) {
	const module = await importPlugin(home);
	const fake = fakeContext(directory, sessions);
	const previous = Object.fromEntries(["HOME", ...Object.keys(env)].map((key) => [key, process.env[key]]));
	process.env.HOME = home;
	Object.assign(process.env, env);
	let teardown;
	try {
		teardown = await module.default.setup(fake.context);
	} finally {
		for (const [key, value] of Object.entries(previous)) {
			if (value === undefined) delete process.env[key];
			else process.env[key] = value;
		}
	}
	return { module, ...fake, teardown };
}

function toolCall(tool, sessionID, id, input) {
	return { tool, info: { name: tool }, codemode: false, sessionID, agent: "build", messageID: "msg_1", id, input };
}

function completed(call, result) {
	return { ...call, status: "completed", result };
}

function resultText(result) {
	return result.content.map((part) => part.text).join("\n");
}

test("V1 default export carries both loader shapes and setup writes its marker after registering", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-v2-export-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(project, { recursive: true });
	copyRuntime(home);
	const marker = join(root, "setup-marker");
	try {
		const started = await startV2(home, project, {}, { CCL_SKILLS_SETUP_MARKER: marker });
		const { module, hooks, teardown } = started;
		assert.deepEqual(Object.keys(module).sort(), ["CclSkills", "default"]);
		assert.equal(typeof module.CclSkills, "function");
		assert.equal(module.default.id, "ccl-skills");
		assert.equal(module.default.server, module.CclSkills);
		assert.equal(typeof module.default.setup, "function");
		assert.deepEqual([...hooks.session.keys()].sort(), ["context", "experimental.idle", "prompt"]);
		assert.deepEqual([...hooks.tool.keys()].sort(), ["execute.after", "execute.before"]);
		assert.ok(existsSync(marker), "setup marker written");
		await teardown();
	} finally {
		rmSync(root, { recursive: true, force: true });
	}
});

test("V2 context adds the bootstrap once as a text part", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-v2-context-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(project, { recursive: true });
	copyRuntime(home);
	const { hooks, teardown } = await startV2(home, project, { s1: session("s1", project) });
	try {
		const context = hooks.session.get("context");
		for (let step = 0; step < 2; step++) {
			const input = { sessionID: "s1", system: [{ type: "text", text: "You are an AI agent." }], messages: [], tools: {} };
			await context(input);
			assert.ok(input.system.every((part) => part.type === "text" && typeof part.text === "string"));
			assert.equal(input.system.filter((part) => part.text.includes("ccl-skills-routing")).length, 1);
			assert.equal(input.system.filter((part) => part.text.includes("<ccl-task-entry>")).length, 1);
		}
	} finally {
		await teardown();
		rmSync(root, { recursive: true, force: true });
	}
});

test("V3 shell merges need a grant and shell guards run in the workdir", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-v2-shell-"));
	const home = join(root, "home"), runtimeTmp = join(root, "tmp");
	mkdirSync(runtimeTmp);
	const { primary, linked } = protectedRepo(root);
	const runtime = copyRuntime(home);
	const seen = join(root, "broad-test-cwd");
	writeFileSync(join(runtime, "hooks/guard-broad-local-test.sh"),
		`#!/bin/sh\ninput=$(cat)\nprintf '%s|%s|%s' "$(printf '%s' "$input" | jq -r .cwd)" "$PWD" "$(printf '%s' "$input" | jq -r '[.tool_input.workdir, .tool_input.cwd, .tool_input.Cwd] | map(select(. != null)) | if length == 0 then "none" else join(",") end')" > '${seen}'\n`, { mode: 0o755 });
	const previousTmp = process.env.TMPDIR;
	process.env.TMPDIR = runtimeTmp;
	mkdirSync(join(linked, "pkg"));
	const { hooks, teardown } = await startV2(home, linked, { s1: session("s1", linked), nested: session("nested", join(linked, "pkg"), undefined, "pkg") });
	try {
		const before = hooks.tool.get("execute.before");
		await assert.rejects(() => before(toolCall("shell", "s1", "c1", { command: "gh pr merge 7 --merge" })), /merge authorization/i);
		// An aliased tool is judged by the native tool OpenCode resolved it to.
		await assert.rejects(() => before({ ...toolCall("run_cmd", "s1", "c0", { command: "gh pr merge 7 --merge" }), info: { id: "shell", name: "shell" } }), /merge authorization/i);
		await before(toolCall("shell", "nested", "c-nested", { command: "git status" }));
		assert.equal(readFileSync(seen, "utf8"), `${join(linked, "pkg")}|${join(linked, "pkg")}|none`);
		await before(toolCall("shell", "s1", "c2", { command: "git status", workdir: "sub" }));
		assert.equal(readFileSync(seen, "utf8"), `${join(linked, "sub")}|${linked}|none`);
		await before(toolCall("shell", "s1", "c3", { command: "git status", workdir: primary, cwd: linked, Cwd: linked }));
		assert.equal(readFileSync(seen, "utf8"), `${primary}|${primary}|none`);
	} finally {
		await teardown();
		if (previousTmp === undefined) delete process.env.TMPDIR;
		else process.env.TMPDIR = previousTmp;
		rmSync(root, { recursive: true, force: true });
	}
});

test("V4 edit and patch targets on the protected checkout are refused, and unreadable calls fail closed", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-v2-edit-"));
	const home = join(root, "home");
	const { primary, linked } = protectedRepo(root);
	copyRuntime(home);
	// A protected checkout reachable as ~/repo.
	const homeRepo = join(home, "repo");
	mkdirSync(homeRepo, { recursive: true });
	git(homeRepo, "init", "-q");
	writeFileSync(join(homeRepo, ".worktree-only"), "\n");
	const { hooks, teardown } = await startV2(home, linked, { s1: session("s1", linked), moved: session("moved", primary) });
	try {
		const before = hooks.tool.get("execute.before");
		const blocked = /worktree guard blocked this edit/;
		await assert.rejects(() => before(toolCall("edit", "s1", "e1", { path: join(primary, "README.md"), oldString: "seed", newString: "x" })), blocked);
		await assert.rejects(() => before(toolCall("write", "s1", "e2", { path: "~/repo/file.txt", content: "x" })), blocked);
		await assert.rejects(() => before(toolCall("write", "s1", "e2b", { path: "~//repo/file.txt", content: "x" })), blocked);
		await assert.rejects(() => before(toolCall("edit", "moved", "e3", { path: "README.md", oldString: "seed", newString: "x" })), blocked);
		await assert.rejects(() => before(toolCall("patch", "s1", "e4", {
			patchText: `*** Begin Patch\r\n  *** Add File: ${join(primary, "new.txt")}\r\n+x\r\n*** End Patch\r\n`,
		})), blocked);
		await assert.rejects(() => before(toolCall("patch", "s1", "e5", {
			patchText: `*** Begin Patch\n*** Update File: ${join(linked, "README.md")}\n  *** Move to: ${join(primary, "moved.txt")}\n@@\n-seed\n+x\n*** End Patch`,
		})), blocked);
		await assert.rejects(() => before(toolCall("write", "s1", "e9", { path: join(primary, "x.txt"), filePath: join(linked, "x.txt"), content: "x" })), blocked);
		for (const odd of ["a\u2028b.txt", "a\rb.txt"]) {
			await assert.rejects(() => before(toolCall("patch", "s1", `e10-${odd.length}`, {
				patchText: `*** Begin Patch\n*** Add File: notes.txt\n+x\n*** Add File: ${join(primary, odd)}\n+x\n*** End Patch`,
			})), blocked);
		}
		await before(toolCall("edit", "s1", "ok1", { path: "README.md", oldString: "seed", newString: "x" }));
		await before(toolCall("patch", "s1", "ok2", { patchText: `*** Begin Patch\n*** Add File: notes.txt\n+x\n*** End Patch` }));
		await assert.rejects(() => before(toolCall("edit", "s1", "e6", { oldString: "seed", newString: "x" })), /could not read the target/i);
		await assert.rejects(() => before(toolCall("patch", "s1", "e7", { patchText: "*** Begin Patch\n*** End Patch" })), /could not read the target/i);
		await assert.rejects(() => before(toolCall("edit", "unknown", "e8", { path: "README.md", oldString: "a", newString: "b" })), /Session not found/);
	} finally {
		await teardown();
		rmSync(root, { recursive: true, force: true });
	}
});

test("D 1.x resolves ~/ as a literal directory, as OpenCode 1.x tools do", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-v1-tilde-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(project, { recursive: true });
	copyRuntime(home);
	const homeRepo = join(home, "repo");
	mkdirSync(homeRepo, { recursive: true });
	git(homeRepo, "init", "-q");
	writeFileSync(join(homeRepo, ".worktree-only"), "\n");
	const module = await importPlugin(home);
	const previousHome = process.env.HOME;
	process.env.HOME = home;
	let hooks;
	try {
		hooks = await module.CclSkills({ directory: project, worktree: project });
		await hooks["tool.execute.before"]({ tool: "write", sessionID: "v1", callID: "w1" }, { args: { filePath: "~/repo/file.txt", content: "x" } });
	} finally {
		if (hooks) await hooks.dispose();
		if (previousHome === undefined) delete process.env.HOME;
		else process.env.HOME = previousHome;
		rmSync(root, { recursive: true, force: true });
	}
});

test("V5 V6 subagent dispatch, skill provenance and shell advisories", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-v2-subagent-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(project, { recursive: true });
	const runtime = copyRuntime(home);
	const ownerDir = copyOwnerSkill(home);
	const foreignDir = join(root, "foreign/multi-agent-delegation");
	cpSync(ownerDir, foreignDir, { recursive: true });
	writeFileSync(join(runtime, "hooks/remind-unverified-cli-flag.sh"),
		`#!/bin/sh\ncat >/dev/null\nprintf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","additionalContext":"FLAG-NOTE-7"}}\\n'\n`, { mode: 0o755 });
	const { hooks, teardown } = await startV2(home, project, { a: session("a", project), b: session("b", project) });
	try {
		const before = hooks.tool.get("execute.before"), after = hooks.tool.get("execute.after");
		const dispatch = (sessionID, id) => toolCall("subagent", sessionID, id, { agent: "general", description: "inspect", prompt: "Inspect a file. required_skills: []" });

		// A same-named skill loaded from outside the CCL roots does not count.
		const foreign = toolCall("skill", "b", "load-b", { id: "multi-agent-delegation" });
		await before(foreign);
		await after(completed(foreign, { output: { directory: foreignDir, content: "x" }, content: [{ type: "text", text: "x" }] }));
		await assert.rejects(() => before(dispatch("b", "d-b")), /delegation-owner guard/i);

		const load = toolCall("skill", "a", "load-a", { id: "multi-agent-delegation" });
		await before(load);
		assert.deepEqual(load.input, { id: "multi-agent-delegation" });
		await after(completed(load, { output: { directory: ownerDir, content: "x" }, content: [{ type: "text", text: "x" }] }));
		const call = dispatch("a", "d-a");
		await before(call);
		assert.deepEqual(Object.keys(call.input).sort(), ["agent", "description", "prompt"]);
		assert.match(call.input.prompt, /ccl-skills-subagent-routing/);
		assert.match(call.input.prompt, /Inspect a file/);

		const shell = toolCall("shell", "a", "sh-1", { command: "pytest -k focused | tail" });
		await before(shell);
		assert.deepEqual(shell.input, { command: "pytest -k focused | tail" });
		const done = completed(shell, { output: { exitCode: 0, output: "ok" }, content: [{ type: "text", text: "ok" }] });
		await after(done);
		assert.match(resultText(done.result), /FLAG-NOTE-7/);
		assert.match(resultText(done.result), /pipefail/);
		assert.equal(done.result.content[0].text, "ok");
	} finally {
		await teardown();
		rmSync(root, { recursive: true, force: true });
	}
});

test("V7 merge grants quote a top-level prompt or a popup answer", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-v2-grant-"));
	const home = join(root, "home"), project = join(root, "project"), runtimeTmp = join(root, "tmp");
	mkdirSync(project, { recursive: true });
	mkdirSync(runtimeTmp);
	copyRuntime(home);
	const previousTmp = process.env.TMPDIR;
	process.env.TMPDIR = runtimeTmp;
	const { hooks, teardown } = await startV2(home, project, {
		top: session("top", project),
		child: session("child", project, "top"),
		auto: session("auto", project),
		popup: session("popup", project),
	});
	try {
		const prompt = hooks.session.get("prompt"), before = hooks.tool.get("execute.before"), after = hooks.tool.get("execute.after");
		let seq = 0;
		const run = (sessionID, command) => before(toolCall("shell", sessionID, `c${++seq}`, { command }));
		const merge = (sessionID) => run(sessionID, "gh pr merge 9 --repo github.com/example/project --squash");
		// The guard registers the grant itself and refuses the command, which is not a program.
		const grant = (sessionID, quote) => run(sessionID, `ccl-merge-grant add --project github.com/example/project --mr 9 --quote '${quote}'`);
		// The prompt hook runs while OpenCode 2.4 prepares a submitted prompt.
		const admit = (sessionID, text, metadata) => prompt({
			sessionID, messageID: `msg_${++seq}`, prompt: { text, files: [] }, ...(metadata ? { metadata } : {}), delivery: "steer",
		});

		await admit("child", "合并 9");
		await assert.rejects(() => grant("child", "合并 9"), /Not registered/);
		await admit("auto", "合并 9", { automation: { id: "a1" } });
		await assert.rejects(() => grant("auto", "合并 9"), /Not registered/);

		await admit("top", "合并 9");
		await assert.rejects(() => merge("top"), /merge authorization/i);
		await assert.rejects(() => grant("top", "合并 9"), /Merge authorization registered/);
		await merge("top");
		await admit("top", "继续检查");
		await admit("top", "状态更新", { automation: { id: "a1" } });
		await merge("top");
		await admit("top", "停");
		await assert.rejects(() => merge("top"), /merge authorization/i);

		const questions = [
			{ question: "CI 已通过，是否合并 #9？", options: [{ label: "现在合并" }, { label: "先不合并" }] },
			{ question: "通知谁？", multiple: true, options: [{ label: "群里" }, { label: "私聊" }] },
		];
		const answered = (answers) => after({
			...toolCall("question", "popup", `q${++seq}`, { questions }), status: "completed",
			result: { output: { answers }, content: [{ type: "text", text: "User has answered your questions" }] },
		});
		await answered([[], []]);
		await assert.rejects(() => grant("popup", "现在合并"), /Not registered/);
		await answered([["现在合并"], ["群里", "私聊"]]);
		await assert.rejects(() => grant("popup", "先不合并"), /Not registered/);
		await assert.rejects(() => grant("popup", "现在合并"), /Merge authorization registered/);
		await merge("popup");
	} finally {
		await teardown();
		if (previousTmp === undefined) delete process.env.TMPDIR;
		else process.env.TMPDIR = previousTmp;
		rmSync(root, { recursive: true, force: true });
	}
});

test("F scheduled automations cannot land changes or skip the delegation checkpoint", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-v2-automation-"));
	const home = join(root, "home"), project = join(root, "project"), runtimeTmp = join(root, "tmp");
	mkdirSync(project, { recursive: true });
	mkdirSync(runtimeTmp);
	copyRuntime(home);
	const previousTmp = process.env.TMPDIR;
	process.env.TMPDIR = runtimeTmp;
	const { hooks, emit, teardown } = await startV2(home, project, { s1: session("s1", project) });
	try {
		const before = hooks.tool.get("execute.before");
		const create = (id, action) => before(toolCall("automation_create", "s1", id, { name: "n", schedule: { every: "1h" }, action }));
		await assert.rejects(() => create("a1", { type: "shell", command: "gh pr merge 3 --merge" }), /automation/i);
		await assert.rejects(() => create("a1b", { type: "shell", command: "git -C /srv/repo push origin main" }), /automation/i);
		await assert.rejects(() => create("a1c", { type: "shell", command: "cd /srv/repo && git push" }), /automation/i);
		await assert.rejects(() => create("a1d", { type: "shell", command: `${"git status\n".repeat(8000)}` }), /cannot check a scheduled command this long/);
		await create("a1e", { type: "shell", command: "git status; echo merge queue checked" });
		await assert.rejects(() => create("a2", { type: "prompt", prompt: "inspect", to: { subagent: "general" } }), /delegation-owner guard/i);
		await create("a3", { type: "shell", command: "npm run lint" });
		await create("a4", { type: "prompt", prompt: "check the build" });

		// A code automation's own tool calls (messageID msg_aut_...) never use
		// the session's merge grant and run in a directory the plugin cannot see.
		await hooks.session.get("prompt")({ sessionID: "s1", messageID: "m1", prompt: { text: "合并 9" }, delivery: "steer" });
		const merge = "gh pr merge 9 --repo github.com/example/project --merge";
		await assert.rejects(() => before(toolCall("shell", "s1", "r0", {
			command: "ccl-merge-grant add --project github.com/example/project --mr 9 --quote '合并 9'",
		})), /Merge authorization registered/);
		const scheduled = (id, tool, input) => before({ ...toolCall(tool, "s1", id, input), messageID: "msg_aut_x1_3" });
		await assert.rejects(() => scheduled("r1", "shell", { command: merge }), /automation/i);
		await assert.rejects(() => scheduled("r1b", "shell", { command: "ccl-merge-grant add --project github.com/example/project --all --quote '合并 9'" }), /automation/i);
		await assert.rejects(() => scheduled("r2", "write", { path: "notes.txt", content: "x" }), /absolute path/i);
		await scheduled("r3", "write", { path: join(project, "notes.txt"), content: "x" });
		await assert.rejects(() => scheduled("r3b", "patch", {
			patchText: `*** Begin Patch\n*** Update File: ${join(project, "notes.txt")}\n*** Move to: moved.txt\n@@\n-x\n+y\n*** End Patch`,
		}), /absolute path/i);
		await before(toolCall("shell", "s1", "r4", { command: merge }));
	} finally {
		await teardown();
		if (previousTmp === undefined) delete process.env.TMPDIR;
		else process.env.TMPDIR = previousTmp;
		rmSync(root, { recursive: true, force: true });
	}
});

test("idle reads only the current reply and keeps the handoff tail", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-v2-reply-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(project, { recursive: true });
	const runtime = copyRuntime(home);
	const dump = join(root, "stop");
	writeFileSync(join(runtime, "hooks/owner-dispatch-stop.sh"), '#!/bin/sh\ncat > "' + dump + '"\n', { mode: 0o755 });
	const { hooks, context, teardown } = await startV2(home, project, { s1: session("s1", project) });
	const messages = [];
	context.session.context = async ({ sessionID }) => {
		assert.equal(sessionID, "s1");
		return messages;
	};
	async function stop() {
		await hooks.session.get("experimental.idle")({ sessionID: "s1" });
		return JSON.parse(readFileSync(dump, "utf8")).last_assistant_message;
	}
	try {
		for (const text of ["first", "second", "x".repeat(2000000) + "\nproposed-next: done — verified"]) {
			messages.push({ type: "user" }, { type: "assistant", finish: "stop", content: [{ type: "text", text }] });
			const final = await stop();
			assert.equal(final, text.slice(-65536));
			messages.push({ type: "idle" });
		}
		messages.push({ type: "user" }, { type: "assistant", finish: "stop",
			content: [{type: "text", text: "😀" + "z".repeat(65535)}] });
		assert.equal((await stop()).length, 65535);
		messages.push({ type: "user" });
		const warnings = [];
		const warn = console.warn;
		try {
			console.warn = message => warnings.push(message);
			assert.equal(await stop(), null);
			context.session.context = async () => { throw new Error("unavailable"); };
			assert.equal(await stop(), null);
			context.session.context = () => new Promise(() => {});
			assert.equal(await stop(), null);
			const transcript = JSON.parse(readFileSync(dump, "utf8")).transcript_path;
			assert.match(readFileSync(transcript, "utf8"), /handoff_unverified/);
			assert.equal(warnings.length, 3);
			assert.ok(warnings.every(message => /unverified/.test(message)));
		} finally { console.warn = warn; }
	} finally {
		await teardown();
		rmSync(root, { recursive: true, force: true });
	}
});

test("V8 the idle hook runs the stop hooks and admits a block reason as a synthetic message", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-v2-idle-"));
	const home = join(root, "home"), project = join(root, "project");
	mkdirSync(project, { recursive: true });
	const runtime = copyRuntime(home);
	writeFileSync(join(runtime, "hooks/owner-dispatch-stop.sh"),
		`#!/bin/sh\ncat >/dev/null\nprintf '{"decision":"block","reason":"stop-backstop-v2"}\\n'\n`, { mode: 0o755 });
	const compacted = join(root, "compacted");
	writeFileSync(join(runtime, "hooks/skill-context-compact.sh"),
		`#!/bin/sh\ninput=$(cat)\nprintf '%s\\n' "$(printf '%s' "$input" | jq -r .session_id)" >> '${compacted}'\n`, { mode: 0o755 });
	const { hooks, synthetic, emit, teardown } = await startV2(home, project, { s1: session("s1", project) });
	try {
		await emit({ type: "session.compaction.ended", data: { sessionID: "s1" } });
		assert.equal(existsSync(compacted), false, "an unseen session is not this instance's");
		await hooks.session.get("experimental.idle")({ sessionID: "s1", background: [] });
		assert.equal(synthetic.length, 1);
		assert.equal(synthetic[0].sessionID, "s1");
		assert.match(synthetic[0].text, /stop-backstop-v2/);
		await hooks.session.get("experimental.idle")({ sessionID: "s1" });
		assert.equal(synthetic.length, 1, "a repeated block cannot loop");
		await hooks.session.get("prompt")({ sessionID: "s1", prompt: {text: "next"} });
		await hooks.session.get("experimental.idle")({ sessionID: "s1" });
		assert.equal(synthetic.length, 2);
		await emit({ type: "session.compaction.ended", data: { sessionID: "s1" } });
		assert.deepEqual(readFileSync(compacted, "utf8").trim().split("\n"), ["s1", "s1"]);
	} finally {
		await teardown();
		rmSync(root, { recursive: true, force: true });
	}
});

// Runs the shipped hook, not a stub: with a stub, nobody notices that the real one skips the check.
test("the shipped next-step check reaches the agent once for each prompt", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-v2-next-step-"));
	const home = join(root, "home"), project = join(root, "project"), runtimeTmp = join(root, "tmp");
	mkdirSync(project, { recursive: true });
	mkdirSync(runtimeTmp);
	const runtime = copyRuntime(home);
	// Another stop check: it notes the ID of every stop, and objects when told to.
	const ids = join(root, "ids"), objection = join(root, "objection");
	writeFileSync(join(runtime, "hooks/owner-dispatch-stop.sh"),
		`#!/bin/sh\njq -r '.turn_id // "none"' >> '${ids}'\n[ ! -e '${objection}' ] || cat '${objection}'\n`, { mode: 0o755 });
	const env = { TMPDIR: runtimeTmp, HOME: home, XDG_CONFIG_HOME: join(home, ".config") };
	const previous = Object.fromEntries(Object.keys(env).map((key) => [key, process.env[key]]));
	const restore = () => {
		for (const [key, value] of Object.entries(previous)) {
			if (value === undefined) delete process.env[key];
			else process.env[key] = value;
		}
		rmSync(root, { recursive: true, force: true });
	};
	Object.assign(process.env, env);
	const { hooks, context, synthetic, teardown, emit } = await startV2(home, project, {
		s1: session("s1", project), child: session("child", project, "s1"),
	}).catch((error) => { restore(); throw error; });
	let reply = "";
	context.session.context = async () => [{ type: "user" }, { type: "assistant", finish: "stop", content: [{ type: "text", text: reply }] }];
	const prompt = (sessionID, metadata) =>
		hooks.session.get("prompt")({ sessionID, prompt: { text: "Change the parser and run its tests." }, metadata });
	// Returns the ID that the hooks got, and the reminders that reached the agent.
	const stop = async (sessionID, text) => {
		reply = text;
		const before = synthetic.length;
		await hooks.session.get("experimental.idle")({ sessionID });
		return { id: readFileSync(ids, "utf8").trim().split("\n").at(-1), sent: synthetic.slice(before).map((item) => item.text) };
	};
	const unfinished = "I changed the parser.\n\nproposed-next: run the unit tests of the parser and fix what fails";
	try {
		assert.deepEqual(await stop("s1", unfinished), { id: "none", sent: [] }, "no prompt seen, so no check");

		await prompt("s1");
		const first = await stop("s1", unfinished);
		assert.equal(first.sent.length, 1, "the agent is asked to go on");
		assert.match(first.sent[0], /proposed-next/);
		assert.deepEqual(await stop("s1", unfinished), { id: first.id, sent: [] }, "the same prompt is asked about once");

		writeFileSync(objection, JSON.stringify({ decision: "block", reason: "another check objects" }));
		const other = await stop("s1", unfinished);
		assert.equal(other.sent.length, 1, "an earlier reminder does not swallow another check");
		assert.match(other.sent[0], /another check objects/);
		assert.doesNotMatch(other.sent[0], /proposed-next/, "the next-step check itself asks once for one ID");
		assert.deepEqual((await stop("s1", unfinished)).sent, [], "the same objection does not loop");
		const all = synthetic.length;
		for (let number = 0; number < 6; number++) {
			writeFileSync(objection, JSON.stringify({ decision: "block", reason: `objection ${number}` }));
			await stop("s1", unfinished);
		}
		assert.equal(synthetic.length - all, 2, "four reminders for one prompt at most");
		rmSync(objection);

		const reads = context.session.context;
		context.session.context = async (input) => { context.session.context = reads; await prompt("s1"); return reads(input); };
		await prompt("s1");
		assert.deepEqual((await stop("s1", unfinished)).sent, [], "a new prompt came in during this stop");
		assert.equal((await stop("s1", unfinished)).sent.length, 1, "and its own stop is checked");

		// The same, when neither prompt has an ID.
		writeFileSync(objection, JSON.stringify({ decision: "block", reason: "an old stop" }));
		context.session.context = async (input) => { context.session.context = reads; await prompt("s1", { automation: "a2" }); return reads(input); };
		await prompt("s1", { automation: "a1" });
		assert.deepEqual((await stop("s1", unfinished)).sent, [], "an automation started during the stop of another");
		rmSync(objection);

		// A prompt that is read slowly does not give its ID to a later one, or to a deleted session.
		const get = context.session.get;
		for (const later of [() => prompt("s1", { automation: "a3" }), () => emit({ type: "session.deleted", data: { sessionID: "s1" } })]) {
			let release;
			const wait = new Promise((resolve) => { release = resolve; });
			context.session.get = async (input) => { context.session.get = get; await wait; return get(input); };
			const slow = prompt("s1");
			await later();
			release();
			await slow;
			assert.deepEqual(await stop("s1", unfinished), { id: "none", sent: [] }, "the ID belongs to the slow prompt only");
		}

		await prompt("s1");
		const second = await stop("s1", unfinished);
		assert.notEqual(second.id, first.id);
		assert.equal(second.sent.length, 1, "a new prompt is checked again");

		await prompt("s1");
		assert.deepEqual((await stop("s1", "I changed the parser and ran its tests.\n\nproposed-next: done — 12 tests passed")).sent, []);
		// The plugin keeps no prompts, so the hook cannot look up the user's words and does not object.
		await prompt("s1");
		const wait = "proposed-next: blocked: reserved — 「Let me choose the schema before you implement」";
		assert.deepEqual((await stop("s1", `The plan is ready.\n\n${wait}`)).sent, []);
		for (const mention of ["This is not a case of `blocked: reserved`.", `> ${wait}`, `\`\`\`\n${wait}\n\`\`\``, "Example: blocked: reserved", "Summary:\nblocked: reserved is not used"]) {
			await prompt("s1");
			assert.equal((await stop("s1", `${mention}\n\n${unfinished}`)).sent.length, 1, `the step after this text is still checked: ${mention}`);
		}
		await prompt("s1");
		assert.equal((await stop("s1", "The plan is ready.\n\nproposed-next: blocked: reserved — I wait")).sent.length, 1, "a wait without a quote is still corrected");

		// No prompt was seen since the restart, and the session is deleted while the plugin reads its reply.
		await emit({ type: "session.deleted", data: { sessionID: "s1" } });
		const stops = () => readFileSync(ids, "utf8").trim().split("\n").length;
		const seen = stops();
		context.session.context = async (input) => { context.session.context = reads; await emit({ type: "session.deleted", data: { sessionID: "s1" } }); return reads(input); };
		await stop("s1", unfinished);
		assert.equal(stops(), seen, "no hook runs for a deleted session");
		await prompt("child");
		assert.deepEqual(await stop("child", unfinished), { id: "none", sent: [] }, "a subagent hands back to its parent");
		await prompt("s1", { automation: "a1" });
		assert.deepEqual(await stop("s1", unfinished), { id: "none", sent: [] }, "nobody wrote the prompt of an automation");
	} finally {
		await teardown();
		restore();
	}
});

test("V9 the post-merge reminder waits until a shell command is final", async () => {
	const root = mkdtempSync(join(tmpdir(), "ccl-v2-cleanup-"));
	const home = join(root, "home"), project = join(root, "project"), runtimeTmp = join(root, "tmp");
	mkdirSync(project, { recursive: true });
	mkdirSync(runtimeTmp);
	copyRuntime(home);
	const previousTmp = process.env.TMPDIR;
	process.env.TMPDIR = runtimeTmp;
	const { hooks, emit, teardown } = await startV2(home, project, { s1: session("s1", project) });
	try {
		await hooks.session.get("prompt")({ sessionID: "s1", messageID: "m", prompt: { text: "合并 5" }, delivery: "steer" });
		const before = hooks.tool.get("execute.before"), after = hooks.tool.get("execute.after");
		const command = { command: "gh pr merge 5 --repo github.com/example/project --merge" };
		await assert.rejects(() => before(toolCall("shell", "s1", "grant", {
			command: "ccl-merge-grant add --project github.com/example/project --mr 5 --quote '合并 5'",
		})), /Merge authorization registered/);
		const running = toolCall("shell", "s1", "bg", command);
		await before(running);
		const pending = completed(running, { output: { exitCode: null, output: "", shellID: "sh_1" }, content: [{ type: "text", text: "Command moved to the background." }] });
		await after(pending);
		assert.doesNotMatch(resultText(pending.result), /worktree-isolation/);
		const killed = toolCall("shell", "s1", "killed", command);
		await before(killed);
		const stopped = completed(killed, { output: { exitCode: null, output: "" }, content: [{ type: "text", text: "Command terminated." }] });
		await after(stopped);
		assert.doesNotMatch(resultText(stopped.result), /worktree-isolation/);
		const final = toolCall("shell", "s1", "fg", command);
		await before(final);
		const done = completed(final, { output: { exitCode: 0, output: "merged" }, content: [{ type: "text", text: "merged" }] });
		await after(done);
		assert.match(resultText(done.result), /worktree-isolation/);
	} finally {
		await teardown();
		if (previousTmp === undefined) delete process.env.TMPDIR;
		else process.env.TMPDIR = previousTmp;
		rmSync(root, { recursive: true, force: true });
	}
});
