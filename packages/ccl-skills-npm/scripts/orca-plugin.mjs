// Orca installs a plugin from the newest vX.Y.Z tag. The whole repository exceeds
// Orca's limits, so that tag points to a commit that holds only the plugin.
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { root, run } from "./distribution.mjs";
import { REPO_TEST_ASSET_RE } from "./repo-test-assets.mjs";

const SHIPPED = /^(?:skills|hooks|agent-context|scripts\/owner-dispatch)\//;
const PLACED = new Map([
  [".claude-plugin/plugin.json", ".claude-plugin/plugin.json"],
  ["LICENSE", "LICENSE"],
  ["packages/orca-plugin/README.md", "README.md"],
  ["packages/orca-plugin/orca-plugin.json", "orca-plugin.json"],
  ["packages/orca-plugin/worker.mjs", "orca/worker.mjs"],
]);
const MAX_FILES = 2000;
const MAX_MIB = 50;

function sourceFiles(git, source) {
  return git(["ls-tree", "-r", "-z", "--long", "--full-tree", source]).split("\0").filter(Boolean).map(line => {
    const [, mode, blob, size, path] = line.match(/^(\d+) \w+ (\w+) +(\S+)\t(.*)$/s);
    return { mode, blob, size: Number(size), path };
  });
}

// Every input comes from the source commit, so a rerun builds the same commit.
export function buildCommit(source, version, cwd = root) {
  const git = (args, options = {}) => run("git", args, { cwd, ...options });
  const files = [];
  const missing = new Set(PLACED.keys());
  for (const file of sourceFiles(git, source)) {
    const target = PLACED.get(file.path) ?? (SHIPPED.test(file.path) && !REPO_TEST_ASSET_RE.test(file.path) && file.path);
    if (!target) continue;
    if (!["100644", "100755"].includes(file.mode)) throw Error("Orca plugin needs a regular file: " + file.path);
    missing.delete(file.path);
    files.push({ ...file, path: target });
  }
  if (missing.size) throw Error("Orca plugin source is missing " + [...missing].join(", "));
  if (files.length > MAX_FILES) throw Error(`Orca accepts at most ${MAX_FILES} files, found ${files.length}`);
  const bytes = files.reduce((sum, { size }) => sum + size, 0);
  if (bytes > MAX_MIB * 2 ** 20) throw Error(`Orca accepts at most ${MAX_MIB} MiB, found ${bytes} bytes`);

  const manifest = files.find(({ path }) => path === "orca-plugin.json");
  const content = { ...JSON.parse(git(["cat-file", "blob", manifest.blob])), version };
  manifest.blob = git(["hash-object", "-w", "--stdin"], { input: JSON.stringify(content, null, 2) + "\n" });

  const [sha, name, email, date] = git(["show", "-s", "--format=%H%n%an%n%ae%n%at", source]).split("\n");
  const scratch = mkdtempSync(join(tmpdir(), "orca-plugin-"));
  try {
    const env = {
      ...process.env, GIT_INDEX_FILE: join(scratch, "index"),
      GIT_AUTHOR_NAME: name, GIT_AUTHOR_EMAIL: email, GIT_AUTHOR_DATE: `@${date} +0000`,
      GIT_COMMITTER_NAME: name, GIT_COMMITTER_EMAIL: email, GIT_COMMITTER_DATE: `@${date} +0000`,
    };
    git(["update-index", "-z", "--index-info"], {
      env, input: files.map(({ mode, blob, path }) => `${mode} ${blob}\t${path}\0`).join(""),
    });
    // No parent: GitHub can refuse a workflow token whose commit drops its parent's workflow files.
    return git(["commit-tree", git(["write-tree"], { env }), "-m", `CCL Skills ${version} for Orca\n\nBuilt from ${sha}.`], { env });
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
}

// Orca records the first commit it sees for a version and refuses a moved tag.
export function publishTag(source, version, cwd = root) {
  const git = (...args) => run("git", args, { cwd });
  const commit = buildCommit(source, version, cwd);
  const tag = "v" + version, ref = "refs/tags/" + tag;
  const published = () => git("ls-remote", "origin", ref).split("\t")[0];
  const existing = published();
  if (existing && existing !== commit) throw Error(`${tag} already points to ${existing}, expected ${commit}`);
  if (!existing) {
    git("-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential", "push", "origin", `${commit}:${ref}`);
    if (published() !== commit) throw Error(`Remote ${tag} mismatch`);
  }
  console.log("orca plugin", tag, commit);
  return commit;
}
