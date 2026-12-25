import assert from "node:assert/strict";
import test from "node:test";
import { execFileSync, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

// A bare local remote exercises the shared fast-forward and retry identity.
// Neither the child nor its registry and gh fixtures inherit any CI or user configuration.
test("release writer verifies both jobs' bytes and promotes exactly once", async t => {
  const home = mkdtempSync(join(tmpdir(), "distribution-"));
  t.after(() => rmSync(home, { recursive: true, force: true }));
  const repo = join(home, "source"), pkg = join(repo, "packages/ccl-skills-npm");
  const output = join(pkg, "artifacts/plugins");
  mkdirSync(output, { recursive: true });
  const env = { PATH: home + ":" + process.env.PATH, HOME: home, GIT_CONFIG_NOSYSTEM: "1",
    DEFAULT_BRANCH: "main", GH_REPO: "ccoalm/ccl-skills", RELEASE_TAG: "v0.29.0",
    GIT_AUTHOR_NAME: "test", GIT_AUTHOR_EMAIL: "test@example.invalid",
    GIT_COMMITTER_NAME: "test", GIT_COMMITTER_EMAIL: "test@example.invalid",
    // The last second in which a release still needs the old name too.
    GIT_COMMITTER_DATE: "2027-03-31T23:59:59Z" };
  const run = (command, args, cwd = repo) => execFileSync(command, args, { cwd, env, encoding: "utf8", stdio: "pipe" }).trim();
  const git = (...args) => run("git", args);
  const write = (path, data) => writeFileSync(path, JSON.stringify(data));
  const hash = file => createHash("sha256").update(readFileSync(join(output, file))).digest("hex");
  git("init", "-q");
  git("init", "--bare", "-q", join(home, "origin"));
  git("remote", "add", "origin", join(home, "origin"));
  write(join(pkg, "package.json"), { version: "0.28.0" });
  git("add", ".");
  git("commit", "-qm", "baseline");
  env.BASELINE = git("rev-parse", "HEAD");
  git("push", "origin", "HEAD:refs/heads/stable");
  for (const dir of [".agents/plugins", ".claude-plugin", "scripts", "docs/release-notes"]) mkdirSync(join(repo, dir), { recursive: true });
  for (const dir of [".agents/plugins", ".claude-plugin"]) write(join(repo, dir, "marketplace.json"), { plugins: [{ source: { ref: "stable" } }] });
  cpSync("../../scripts/create-github-release.sh", join(repo, "scripts/create-github-release.sh"));
  writeFileSync(join(repo, "docs/release-notes/0.29.0.md"), "notes\n");
  const version = "0.29.0";
  write(join(pkg, "package.json"), { version });
  write(join(pkg, "package-lock.json"), { version, packages: { "": { version } } });
  const workflow = join(repo, ".github/workflows");
  mkdirSync(workflow, { recursive: true });
  writeFileSync(join(workflow, "distribution.yml"), "name: tagged");
  write(join(repo, "orca-plugin.json"), { version });
  git("add", ".");
  writeFileSync(join(workflow, "distribution-audit.yml"), "name: audit");
  git("add", ".github");
  git("commit", "-qm", "release");
  git("tag", env.RELEASE_TAG);
  git("tag", "ccl-skills-v0.29.0");
  // Orca's plugin of 0.28.0 is on a commit of its own.
  git("tag", "ccl-skills-v0.28.0", env.BASELINE);
  git("tag", "v0.28.0");
  git("update-ref", "refs/remotes/origin/main", "HEAD");
  const sourceCommit = env.GITHUB_SHA = git("rev-parse", "HEAD");
  write(join(output, "package.json"), { version, sourceCommit });
  run("zip", ["-q", "opencode.zip", "package.json"], output);
  writeFileSync(join(output, "antigravity.zip"), "archive");
  const assets = { "antigravity.zip": hash("antigravity.zip"), "opencode.zip": hash("opencode.zip") };
  const catalogPath = join(output, "marketplace.json");
  const { marketplace } = await import("../scripts/antigravity-marketplace.mjs");
  const catalog = marketplace(version, assets["antigravity.zip"]);
  const writeCatalog = value => writeFileSync(catalogPath, JSON.stringify(value, null, 2) + "\n");
  writeCatalog(catalog);
  assets["marketplace.json"] = hash("marketplace.json");
  env.GITHUB_STEP_SUMMARY = join(home, "summary");
  write(join(output, "distribution.json"), { version, tag: env.RELEASE_TAG, sourceCommit, integrity: "expected", assets });
  const page = { name: "@ccoalm/ccl-skills " + version, tag_name: env.RELEASE_TAG, body: "notes",
    draft: false, prerelease: false, assets: Object.keys({ ...assets, "distribution.json": "" }).map(name =>
      ({ name, state: "uploaded", digest: "sha256:" + hash(name) })) };
  write(join(home, "page"), page);
  writeFileSync(join(home, "gh"), `#!/bin/bash
case "$2" in
  */commits/refs/tags/ccl-skills-v0.28.0) sha=$BASELINE ;;
  */commits/refs/tags/ccl-skills-v0.29.0) sha=\${OLD_NAME_SHA-$GITHUB_SHA}; [[ $sha ]] || { echo "(HTTP 422)" >&2; exit 1; } ;;
  */commits/refs/tags/v0.29.0) sha=$GITHUB_SHA ;;
  --paginate) exit 0 ;;
  create) mv "$HOME/pending" "$HOME/page"; exit ;;
  */releases/latest)
    if [[ -f $HOME/pending ]]; then echo '{"tag_name":"ccl-skills-v0.28.0"}'; else cat "$HOME/page"; fi
    exit ;;
  */releases/tags/*)
    if [[ -f $HOME/pending ]]; then echo "(HTTP 404)" >&2; exit 1; fi
    cat "$HOME/page"; exit ;;
  */releases\?*) cat "$HOME/releases"; exit ;;
  *) exit 42 ;;
esac
if [[ $3 == --jq ]]; then echo "$sha"; else printf '{"sha":"%s"}' "$sha"; fi
`, { mode: 0o755 });
  const stub = join(home, "registry.mjs");
  writeFileSync(stub, `globalThis.fetch = async url =>
    url.startsWith("https://github.com/") && process.env.OUTAGE === "offline"
      ? Promise.reject(new Error("private network detail")) :
    url.startsWith("https://github.com/") && process.env.OUTAGE === "http" ? new Response("private response body", {status: 503}) :
    url.startsWith("https://www.gstatic.com/")
    ? Response.json({ name: "antigravity-plugins-partners", plugins: [] }) : Response.json({
    name:"@ccoalm/ccl-skills","dist-tags":{latest:"0.29.0"},versions:{"0.29.0":{dist:{integrity:"expected"}}}
  })`);
  // A bad catalogue must not hide a separate stale stable branch or the partner result.
  write(join(home, "releases"), [page]);
  for (const [outage, cause] of [["", "digest mismatch"], ["http", "HTTP 503"], ["offline", "Marketplace download failed"]]) {
    env.OUTAGE = outage;
    assert.throws(() => run(process.execPath, ["--import", stub, resolve("scripts/distribution-audit.mjs")], pkg), error => {
      const result = JSON.parse(error.stdout);
      assert.equal(error.status, 1);
      assert.equal(result.partner, "not listed");
      assert.ok(result.issues.includes("stable differs from latest tag"));
      assert.ok(result.issues.some(message => message.includes(cause)));
      assert.doesNotMatch(error.stdout + error.stderr, /private response body|private network detail/);
      return true;
    });
  }
  delete env.OUTAGE;
  // The baseline has no audit, so 0.29.0 is the first version that the audit covers.
  const audit = () => {
    const result = spawnSync(process.execPath, ["--import", stub, resolve("scripts/distribution-audit.mjs")],
      { cwd: pkg, env, encoding: "utf8" });
    return JSON.parse(result.stdout);
  };
  const oldName = () => audit().issues.filter(issue => issue.includes("ccl-skills-v"));
  assert.deepEqual(audit().tags, [version]);
  assert.deepEqual(oldName(), []);
  git("tag", "-f", "ccl-skills-v0.29.0", env.BASELINE);
  assert.deepEqual(oldName(), ["0.29.0 tag ccl-skills-v0.29.0 missing or on another commit"]);
  git("tag", "-d", "ccl-skills-v0.29.0");
  assert.deepEqual(oldName(), ["0.29.0 tag ccl-skills-v0.29.0 missing or on another commit"]);
  git("tag", "ccl-skills-v0.29.0");
  // A release that was given up has no version on npm. Its second name does not matter.
  git("tag", "v0.28.1");
  assert.deepEqual(oldName(), []);
  git("tag", "-d", "v0.28.1");
  assert.equal(run(process.execPath, [resolve("scripts/print-release-tags.mjs")], pkg), "v0.29.0\nccl-skills-v0.29.0");
  const finish = () => run(process.execPath, ["--import", stub, resolve("scripts/finish-release.mjs")], pkg);
  const remote = branch => git("ls-remote", "origin", "refs/heads/" + branch).split("\t")[0];
  assert.throws(finish, /Unexpected distribution manifest/);
  env.EXPECTED_MANIFEST = hash("distribution.json");
  for (const value of ["https://example.invalid/other.zip", "0".repeat(64), "0.28.0"]) {
    const invalid = structuredClone(catalog);
    const entry = invalid.plugins[0];
    if (value.startsWith("https")) entry.source.url = value;
    else if (value.includes(".")) entry.version = value;
    else entry.source.sha256 = value;
    writeCatalog(invalid);
    assert.throws(finish, /Invalid Antigravity marketplace/);
  }
  writeCatalog(catalog);
  write(join(home, "releases"), []);
  write(join(repo, "orca-plugin.json"), { version: "0.28.0" });
  assert.throws(finish, /package version mismatch/);
  write(join(repo, "orca-plugin.json"), { version });
  // Updaters up to 0.28.0 would stay behind without the old name on this commit.
  for (const [sha, message] of [["", /Cannot read the remote tag ccl-skills-v0\.29\.0/],
    [env.BASELINE, /does not match commit for ccl-skills-v0\.29\.0/]]) {
    env.OLD_NAME_SHA = sha;
    assert.throws(finish, message);
    assert.equal(remote("stable"), env.BASELINE);
  }
  // A commit one second later needs only the new name. Its author date is still on the last day.
  env.OLD_NAME_SHA = "";
  env.GIT_COMMITTER_DATE = "2027-04-01T00:00:00Z";
  git("commit", "--amend", "-q", "--no-edit", "--date=2027-03-31T23:59:59Z");
  env.GITHUB_SHA = git("rev-parse", "HEAD");
  git("tag", "-f", "v0.29.0");
  git("tag", "-d", "ccl-skills-v0.29.0");
  git("update-ref", "refs/remotes/origin/main", "HEAD");
  assert.equal(run(process.execPath, [resolve("scripts/print-release-tags.mjs")], pkg), "v0.29.0");
  assert.deepEqual(oldName(), []);
  assert.match(run(process.execPath, ["--import", stub, "--input-type=module", "--eval",
    `import { candidate, inspect } from ${JSON.stringify(import.meta.resolve("../scripts/distribution.mjs"))};
    await inspect({ ...candidate(), integrity: "expected" });`], pkg), /"action":"resume"/);
  env.GITHUB_SHA = sourceCommit;
  env.GIT_COMMITTER_DATE = "2027-03-31T23:59:59Z";
  git("reset", "-q", "--soft", sourceCommit);
  git("tag", "-f", "v0.29.0");
  git("tag", "ccl-skills-v0.29.0");
  git("update-ref", "refs/remotes/origin/main", "HEAD");
  delete env.OLD_NAME_SHA;
  write(join(home, "releases"), [{ ...page, draft: true, assets: [] }]);
  assert.throws(finish, /draft.*docs\/npm-release/);
  assert.equal(remote("stable"), env.BASELINE);
  write(join(home, "releases"), []);
  write(join(home, "page"), { ...page, body: "changed" });
  assert.throws(finish, /differs from committed/);
  assert.equal(remote("stable"), env.BASELINE);
  write(join(home, "pending"), page);
  const published = readFileSync(stub);
  writeFileSync(stub, `globalThis.fetch = async () => Response.json({
    name:"@ccoalm/ccl-skills","dist-tags":{latest:"0.28.0"},versions:{"0.28.0":{dist:{integrity:"old"}}}
  })`);
  // A workflow absent at the default branch tip can require permissions the job lacks.
  writeFileSync(join(workflow, "distribution.yml"), "name: changed");
  git("add", ".github");
  git("commit", "-qm", "later workflow");
  git("update-ref", "refs/remotes/origin/main", "HEAD");
  git("checkout", "--detach", "-q", sourceCommit);
  assert.throws(finish, /workflow files differ/);
  assert.equal(remote("stable"), env.BASELINE);
  // After npm publication a later workflow edit must not strand the page or retries.
  writeFileSync(stub, published);
  assert.throws(finish, /workflow files differ/);
  assert.deepEqual(JSON.parse(readFileSync(join(home, "page"))), page);
  assert.equal(remote("stable"), env.BASELINE);

  // An unrelated workflow on main does not conflict with the file being promoted.
  writeFileSync(join(workflow, "other.yml"), "name: unrelated");
  git("add", ".github");
  git("commit", "-qm", "unrelated workflow");
  git("update-ref", "refs/remotes/origin/main", "HEAD");
  git("checkout", "--detach", "-q", sourceCommit);
  const expected = sourceCommit + "\trefs/heads/stable";
  for (let attempt = 0; attempt < 2; attempt++) {
    const output = finish();
    assert.match(output, /already exists/);
    const summary = readFileSync(env.GITHUB_STEP_SUMMARY, "utf8");
    assert.match(summary, /\/v0\.29\.0\/marketplace\.json/);
    assert.ok(summary.includes(assets["antigravity.zip"]));
    assert.match(summary, /partner intake/i);
    if (!attempt) assert.match(output, /stable promotion changes workflow files/);
    assert.equal(git("ls-remote", "--heads", "origin"), expected);
  }
  assert.equal(git("ls-remote", "--tags", "origin"), "", "the workflow creates no tag");
});
