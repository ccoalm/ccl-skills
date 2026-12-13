import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { setTimeout as delay } from "node:timers/promises";
import { catalogName, verifyMarketplace } from "./antigravity-marketplace.mjs";

export const prefix = "ccl-skills-v";
export const directory = "artifacts/plugins";
export const releaseAssets = ["antigravity.zip", "opencode.zip", catalogName];
export const manifest = "distribution.json";
export const root = "../..";
export const json = path => JSON.parse(readFileSync(path, "utf8"));
export const digest = name => createHash("sha256").update(readFileSync(directory + "/" + name)).digest("hex");
export function assetHashes(version) {
  const hashes = Object.fromEntries(releaseAssets.map(name => [name, digest(name)]));
  verifyMarketplace(json(directory + "/" + catalogName), version, hashes["antigravity.zip"]);
  return hashes;
}

export function run(command, args, options = {}) {
  return execFileSync(command, args, {
    encoding: "utf8", timeout: 90_000, maxBuffer: 16 * 1024 * 1024, ...options,
  }).trimEnd();
}
export const git = (...args) => run("git", args);
export const api = (path, ...args) => JSON.parse(run("gh", ["api", "repos/ccoalm/ccl-skills/" + path, ...args]));
export const pages = () => api("releases?per_page=100", "--paginate", "--slurp").flat();
export const latest = () => parseTag(api("releases/latest").tag_name);

function parts(version) {
  if (typeof version !== "string" || !/^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/.test(version))
    throw Error("Invalid stable version " + version);
  return version.split(".").map(BigInt);
}
export function parseTag(tag) {
  if (!tag.startsWith(prefix)) throw Error("Unexpected release tag");
  const version = tag.slice(prefix.length);
  parts(version);
  return version;
}
export function newer(a, b) {
  const x = parts(a), y = parts(b);
  const i = x.findIndex((v, j) => v !== y[j]);
  return i >= 0 && x[i] > y[i];
}

// A matching sha512 covers release.json (including the checked source SHA) inside the tarball.
export function decision({ version, npm, github, stable, page, existing, integrity }) {
  const floors = [npm, github];
  if (stable !== undefined) floors.push(stable);
  const stale = floors.map(v => newer(v, version)).includes(true);
  if (existing !== null) {
    if (!integrity || existing !== integrity) throw Error("npm integrity mismatch");
    if (stale) return "historical";
    if (npm !== version) throw Error("Published version does not match npm latest");
    return "resume";
  }
  if (page || floors.includes(version)) throw Error("npm version missing for an existing release");
  return stale ? "superseded" : "publish";
}

export function verifyPage(page, version, notes) {
  const normalize = text => text.replaceAll("\r\n", "\n").replace(/\n$/, "");
  if (page.draft !== false || page.prerelease !== false || page.tag_name !== prefix + version ||
      page.name !== "@ccoalm/ccl-skills " + version || normalize(page.body) !== normalize(notes))
    throw Error("GitHub Release differs from committed notes or identity");
}

export function missingAssets(assets, expected) {
  return Object.keys(expected).filter(name => {
    const matches = assets.filter(asset => asset.name === name);
    if (!matches.length) return true;
    if (matches.length !== 1 || matches[0].state !== "uploaded" || matches[0].digest !== "sha256:" + expected[name])
      throw Error("Unexpected release asset " + name);
    return false;
  });
}

export function auditVersions(tags, published, complete) {
  const issues = [];
  for (const v of tags) {
    if (!published.includes(v)) issues.push(v + (published.some(other => newer(other, v)) ? " superseded" : " missing npm"));
    else if (!complete.includes(v)) issues.push(v + " missing page or assets");
  }
  return issues;
}

// Network failures, rate limits (429) and server errors (500-599) carry `unavailable` so
// callers can retry them. Any other status, a redirect included, or a body that is not
// valid registry JSON is never retried. A retried read never confirms anything by itself.
const unavailable = (message, cause) => Object.assign(Error(message, { cause }), { unavailable: true });

export async function registry() {
  let response, data;
  try {
    // "manual" hands a redirect to the status check below instead of a network error.
    response = await fetch("https://registry.npmjs.org/@ccoalm%2fccl-skills", {
      redirect: "manual", signal: AbortSignal.timeout(20_000), cache: "no-store",
    });
  } catch (error) {
    throw unavailable("Registry request failed", error);
  }
  if (response.status !== 200) {
    const message = "Registry HTTP " + response.status;
    const retry = response.status === 429 || (response.status >= 500 && response.status <= 599);
    throw retry ? unavailable(message) : Error(message);
  }
  try {
    data = await response.json();
  } catch (error) {
    // Node's fetch cannot tell a connection lost mid-body from a corrupt transfer encoding,
    // so both are retried. A complete body that is not JSON is invalid.
    if (error instanceof SyntaxError) throw Error("Invalid npm registry response", { cause: error });
    throw unavailable("Registry response interrupted", error);
  }
  const npm = data["dist-tags"]?.latest;
  parts(npm);
  if (data.name !== "@ccoalm/ccl-skills" || !data.versions?.[npm]?.dist?.integrity)
    throw Error("Incomplete npm registry response");
  return { npm, versions: data.versions };
}

const recovery = "Follow \"Recover partial releases\" in docs/npm-release.md: once npm view shows the version " +
  "with the expected integrity and the latest tag points to it, rerun the failed job. " +
  "The rerun reconciles instead of publishing again.";

// The registry has taken 5-10 minutes to expose a new version after the upload is accepted,
// and its caches can show the version and the latest tag at different times. Poll read-only
// until both appear, then run the full release decision on that same snapshot.
export async function confirmPublication(release, {
  read = registry, check = inspect, sleep = ms => delay(ms), now = () => performance.now(),
  log = console.log, timeout = 25 * 60_000, interval = 30_000,
} = {}) {
  const start = now();
  for (;;) {
    let observed, snapshot;
    // The window is measured to the start of a read, so slow reads cannot shorten it:
    // the last read starts at the deadline.
    const started = now() - start;
    // Only an unavailable registry is retried; every other failure stops at once.
    try {
      snapshot = await read();
    } catch (error) {
      if (!error.unavailable) throw error;
      observed = "registry read failed: " + error.message;
    }
    if (snapshot) {
      const current = snapshot.versions[release.version];
      if (current && current.dist?.integrity !== release.integrity) throw Error("npm integrity mismatch");
      if (current && snapshot.npm === release.version) {
        const { action } = await check(release, { snapshot });
        if (action === "resume") return;
        throw Error("npm publication not confirmed: release decision is " + action + ". " + recovery);
      }
      observed = (current ? "version present" : "version missing") + ", latest is " + snapshot.npm;
    }
    const elapsed = now() - start;
    log(JSON.stringify({ status: "awaiting-npm-registry", version: release.version,
      elapsedSeconds: Math.round(elapsed / 1000), observed }));
    if (started >= timeout)
      throw Error("npm publication not confirmed after " + timeout / 60_000 + " minutes (" + observed + "). " + recovery);
    await sleep(Math.max(0, Math.min(interval, timeout - elapsed)));
  }
}

export function checkTag(tag, commit) {
  if (!/^[a-f0-9]{40}$/.test(commit) || api("commits/refs/tags/" + tag).sha !== commit)
    throw Error("Remote tag does not match commit for " + tag);
}

export function stableHead() {
  const entry = git("ls-remote", "--heads", "origin", "refs/heads/stable");
  if (!entry) return undefined;
  const match = /^([0-9a-f]{40})\trefs\/heads\/stable$/.exec(entry);
  if (!match) throw Error("Invalid stable branch response");
  return match[1];
}

export function candidate() {
  const { RELEASE_TAG: tag, GITHUB_SHA: sourceCommit, GH_REPO } = process.env;
  const version = parseTag(tag);
  const lock = json("package-lock.json");
  if (GH_REPO !== "ccoalm/ccl-skills" || git("rev-parse", "HEAD") !== sourceCommit ||
      [json("package.json").version, lock.version, lock.packages[""].version].some(v => v !== version))
    throw Error("Release repository, checkout or package version mismatch");
  return { tag, sourceCommit, version };
}

export async function inspect({ tag, sourceCommit, version, integrity }, { promoting = false, snapshot } = {}) {
  const { npm, versions } = snapshot ?? await registry();
  const github = latest();
  const stableSha = stableHead();
  const current = pages().filter(page => page.tag_name === tag);
  if (current.length > 1 || current.some(page => page.draft || page.prerelease))
    throw Error("Conflicting draft or existing release. Inspect the release and follow docs/npm-release.md before retrying.");
  const stableRequired = [".agents/plugins", ".claude-plugin"].some(path =>
    json(root + "/" + path + "/marketplace.json").plugins[0].source.ref === "stable");
  if (!stableSha && stableRequired)
    throw Error("Initialize protected stable before activating distribution");
  const stable = stableSha && JSON.parse(git("show", stableSha + ":packages/ccl-skills-npm/package.json")).version;
  const action = decision({
    version, npm, github, stable, integrity, page: current.length > 0,
    existing: Object.hasOwn(versions, version) ? versions[version].dist.integrity : null,
  });
  if (stableSha) {
    checkTag(prefix + stable, stableSha);
    if ((action === "publish" || action === "resume") && stableSha !== sourceCommit) {
      git("merge-base", "--is-ancestor", stableSha, sourceCommit);
      const workflows = ref => git("diff", "--no-renames", "--name-only", "-z", ref, sourceCommit,
        "--", ":(top).github/workflows/").split("\0").filter(Boolean);
      const changed = workflows(stableSha);
      if (changed.length)
        console.log("::warning::stable promotion changes workflow files. Verify the release writer permissions as described in docs/npm-release.md.");
      // Matching the default branch checks source identity, not branch write permission.
      const branch = "refs/remotes/origin/" + process.env.DEFAULT_BRANCH;
      git("merge-base", "--is-ancestor", sourceCommit, branch);
      // Complete the page first on retry. Only block promotion for files it would change.
      if (action === "publish" || promoting) {
        const different = workflows(branch);
        if (action === "publish" ? different.length : different.some(path => changed.includes(path)))
          throw Error("Default branch workflow files differ from the release. Check the tagged commit before promotion.");
      }
    }
  }
  checkTag(tag, sourceCommit);
  console.log(JSON.stringify({ tag, sourceCommit, npm, github, stable, action }));
  return { action, stableSha, github };
}
