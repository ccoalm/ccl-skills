#!/usr/bin/env bash
# Install only the tracked skill bundles. Git and npm share the dsh transaction.
set -euo pipefail
if ! [[ ( $# == 1 && ( $1 == install || $1 == update || $1 == uninstall ) ) ||
        ( $# == 2 && $1 == update && $2 == --test-branch ) ||
        ( $# == 2 && $1 == uninstall && $2 == --yes ) ]]; then
  echo "usage: bash scripts/install-dsh.sh install | update [--test-branch] | uninstall [--yes]" >&2
  exit 2
fi
base=${DSH_HOME:-${HOME:?HOME or DSH_HOME is required}/.dsh}
state=$base/ccl-skills-git
if [[ $1 == update && ! -L "$state" && ! -e "$state/install-receipt.json" &&
      ! -L "$state/install-receipt.json" && ! -e "$state/pending" && ! -L "$state/pending" ]]; then
  exit 0
fi
root=$(cd "$(dirname "$0")/.." && pwd -P)
exec node --input-type=module - "$root" "$@" <<'JS'
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const [, , repo, command, flag] = process.argv;
const pkg = join(repo, "packages/ccl-skills-npm");
const { runDsh } = await import(pathToFileURL(join(pkg, "src/dsh-skills.mjs")));
const git = (...args) => execFileSync("git", ["-C", repo, ...args], { encoding: "utf8" });
const result = runDsh(command, { yes: command !== "uninstall" || flag === "--yes" }, "git", () => {
  const version = JSON.parse(readFileSync(join(pkg, "package.json"), "utf8")).version;
  const sourceCommit = git("rev-parse", "HEAD").trim();
  const files = git("ls-files", "--stage", "-z", "--", "skills").split("\0").filter(Boolean).map(line => {
    const record = /^(100644|100755) [0-9a-f]+ 0\tskills\/(.+)$/.exec(line);
    if (!record) throw Error("invalid tracked dsh skill");
    return { path: record[2], mode: record[1] === "100755" ? 0o755 : 0o644 };
  }).filter(({ path }) => !/(^|\/)\.gitignore$|^[^/]+\/scripts\/(test_[^/]+|[^/]+\.test\.sh)$/.test(path));
  return { root: join(repo, "skills"), version, sourceCommit, files, testBranch: flag === "--test-branch" };
});
console.log(result.status + ": " + result.message);
process.exitCode = result.code;
JS
