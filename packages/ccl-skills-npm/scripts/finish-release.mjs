import { appendFileSync } from "node:fs";
import { catalogName, partnerStatus } from "./antigravity-marketplace.mjs";
import { resolve } from "node:path";
import {
  api, assetHashes, candidate, checkTag, digest, directory, git, stableHead, inspect,
  json, manifest, missingAssets, root, run, verifyPage,
} from "./distribution.mjs";
import { publishTag } from "./orca-plugin.mjs";

function promote(release, { stableSha }) {
  if (!stableSha) {
    console.log("stable not initialized. Catalogue activation is pending.");
    return;
  }
  const ref = "refs/heads/stable";
  checkTag(release.tag, release.sourceCommit);
  if (stableSha !== release.sourceCommit) {
    // inspect already verified fast-forward ancestry. Refuse any intervening change.
    git("-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential",
      "push", "--force-with-lease=" + ref + ":" + stableSha, "origin", release.sourceCommit + ":" + ref);
  }
  if (stableHead() !== release.sourceCommit) throw Error("Remote stable branch mismatch");
  console.log("stable", release.sourceCommit);
}

async function finish() {
  const identity = candidate();
  const hash = digest(manifest);
  if (hash !== process.env.EXPECTED_MANIFEST) throw Error("Unexpected distribution manifest");
  const release = json(directory + "/" + manifest);
  const hashes = assetHashes(identity.version);
  for (const [key, value] of Object.entries(identity))
    if (release[key] !== value) throw Error("Manifest identity mismatch");
  for (const [name, value] of Object.entries(hashes))
    if (release.assets[name] !== value) throw Error("Archive mismatch for " + name);

  const { tag, version } = identity;
  const { action } = await inspect(release);
  if (action === "superseded") return;
  if (action === "publish") throw Error("npm version not yet confirmed");
  const command = mode => ["scripts/create-github-release.sh", mode, tag];
  const notesPath = run("bash", command("notes"), { cwd: root });
  const notes = git("show", "HEAD:" + notesPath);
  console.log(run("bash", command("publish"), { cwd: root, env: {
    ...process.env, RELEASE_HISTORICAL: action === "historical" ? "1" : "0", RELEASE_ASSETS: "1",
  } }));
  const verify = () => {
    const page = api("releases/tags/" + tag);
    verifyPage(page, version, notes);
    return missingAssets(page.assets, { ...hashes, [manifest]: hash });
  };
  const missing = verify();
  if (missing.length) {
    run("gh", ["release", "upload", tag, ...missing.map(name => resolve(directory, name))]);
    if (verify().length) throw Error("Release assets incomplete");
  }
  const after = await inspect(release, { promoting: true });
  if (after.action === "historical") return;
  if (action !== "resume" || after.action !== "resume" || after.github !== version)
    throw Error("Latest release not confirmed");
  promote(release, after);

  const base = `https://github.com/ccoalm/ccl-skills/releases/download/${tag}`;
  const status = await partnerStatus(version);
  console.log("Google Antigravity partner catalogue:", status);
  if (process.env.GITHUB_STEP_SUMMARY) {
    appendFileSync(process.env.GITHUB_STEP_SUMMARY, [
      "### Antigravity Marketplace " + version, "",
      `[Catalogue](${base}/${catalogName}) · [Plugin](${base}/antigravity.zip)`,
      "", "ZIP SHA-256 `" + hashes["antigravity.zip"] + "`", "",
      "Google partner catalogue — " + status + ".",
      "Check validation warnings and [partner intake](https://antigravity.google/docs/build-plugins/) for this version.",
      "Google controls listing and updates.", "",
    ].join("\n"));
  }
  // Last, so a failure here cannot hold back the other channels. A rerun repeats it.
  publishTag(release.sourceCommit, version);
}

await finish();
