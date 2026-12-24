// Orca cannot load agent skills from a plugin manifest yet. This worker points
// each local Claude Code terminal at the plugin folder instead.
import { readFile, realpath } from "node:fs/promises";
import { homedir } from "node:os";
import { dirname, join, relative, isAbsolute } from "node:path";
import { fileURLToPath } from "node:url";

// The release puts this file at orca/worker.mjs, one level below the plugin folder.
const pluginFolder = dirname(dirname(fileURLToPath(import.meta.url)));

// "claude" alone, or followed by an option or a quoted prompt. A bare word is a
// subcommand such as `claude mcp`, which does not start a session.
const SESSION = /^claude(?=$|\s+(?:$|['"-]))/;

const quote = text => "'" + text.replaceAll("'", "'\\''") + "'";

function contains(folder, path) {
  const rest = relative(folder, path);
  return rest === "" || (!isAbsolute(rest) && rest !== ".." && !rest.startsWith("../"));
}

// An installed copy has its own updates, and a disabled one was turned off on purpose.
async function installed(workspacePath, configDir) {
  let record;
  try {
    record = await readFile(join(configDir, "plugins/installed_plugins.json"), "utf8");
  } catch (error) {
    if (error.code === "ENOENT") return false;
    throw error;
  }
  // Claude Code records resolved paths. Orca may know the workspace by a symlink.
  const path = await realpath(workspacePath);
  return Object.entries(JSON.parse(record).plugins).some(([name, entries]) =>
    name.startsWith("ccl-skills@") &&
    entries.some(({ projectPath }) => !projectPath || contains(projectPath, path)));
}

export default function activate(orca) {
  orca.hooks.on("agent.launch.before", async (event, next) => {
    // Returning nothing starts the agent unchanged.
    if (process.platform === "win32" || !SESSION.test(event.command)) return;
    try {
      const { workspaces, truncated } = await orca.host.call("workspace.list");
      const workspace = workspaces.find(({ id }) => id === event.workspaceId);
      if (!workspace && truncated) throw Error("Orca's workspace list is incomplete");
      // An agent on another machine cannot read this folder.
      if (!workspace || (workspace.hostId !== "local" && workspace.hostId !== null)) return;
      const configDir = event.env.CLAUDE_CONFIG_DIR || process.env.CLAUDE_CONFIG_DIR || join(homedir(), ".claude");
      if (await installed(workspace.path, configDir)) return;
    } catch (error) {
      orca.log("CCL Skills not added to this launch: " + error.message);
      return;
    }
    return next({
      ...event,
      // "=" matters: older Claude Code versions read every word after a space as another folder.
      command: event.command.replace(SESSION, () => "claude --plugin-dir=" + quote(pluginFolder)),
    });
  });
}
