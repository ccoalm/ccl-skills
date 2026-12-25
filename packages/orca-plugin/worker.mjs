// Orca cannot load agent skills from a plugin manifest yet. This worker points
// each local Claude Code terminal at the plugin folder instead.
import { readFile, realpath } from "node:fs/promises";
import { homedir } from "node:os";
import { dirname, join, relative, isAbsolute } from "node:path";
import { fileURLToPath } from "node:url";

// The plugin folder is the whole repository, and this file is in packages/orca-plugin/.
const pluginFolder = dirname(dirname(dirname(fileURLToPath(import.meta.url))));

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
    if (process.platform === "win32" || !SESSION.test(event.command) || !event.workspaceId) return;
    try {
      const { workspaces, truncated } = await orca.host.call("workspace.list");
      // The missing part may hold the same project and path on another machine.
      if (truncated) throw Error("Orca's workspace list is incomplete");
      // A launch names a worktree by project and path. The list may give it another ID.
      const found = workspaces.filter(({ id, projectId, path }) =>
        event.workspaceId === id || event.workspaceId === projectId + "::" + path);
      if (!found.length) throw Error("Orca does not list this workspace");
      // An agent on another machine cannot read this folder.
      if (found.some(({ hostId }) => hostId !== "local" && hostId !== null)) return;
      const configDir = event.env.CLAUDE_CONFIG_DIR || process.env.CLAUDE_CONFIG_DIR || join(homedir(), ".claude");
      if (await installed(found[0].path, configDir)) return;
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
