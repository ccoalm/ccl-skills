// Read-only. Include the first tag containing this workflow and subsequent versions.
import {
  releaseAssets, auditVersions, commitTime, git, stableHead, json, latest, manifest, pages, registry, root,
} from "./distribution.mjs";
import { newer, releaseTag, releaseTags, releaseVersion } from "./release-tags.mjs";

import { auditMarketplace, MarketplaceAuditError, partnerStatus } from "./antigravity-marketplace.mjs";

const tags = git("tag", "--no-column", "--list", "ccl-skills-v*", "v*").split("\n")
  .filter(releaseVersion)
  .filter(tag => git("ls-tree", "--full-tree", tag, ".github/workflows/distribution-audit.yml"))
  .map(releaseVersion);
const { npm, versions } = await registry();
const github = latest();
const stable = stableHead();
const releases = pages();
const complete = releases.filter(page => !page.draft && !page.prerelease && releaseVersion(page.tag_name)
  && [...releaseAssets, manifest].every(name => page.assets.some(a => a.name === name && a.state === "uploaded" && a.digest)))
  .map(page => releaseVersion(page.tag_name));
const published = Object.keys(versions).filter(v => /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/.test(v));
const issues = auditVersions(tags, published, complete);
const tagged = tag => git("for-each-ref", "--format=%(objectname) %(*objectname)", "refs/tags/" + tag).trim().split(" ").at(-1);
for (const version of tags.filter(v => published.includes(v))) {
  const commit = tagged(releaseTag(version));
  for (const name of releaseTags(version, commitTime(commit)).slice(1))
    if (tagged(name) !== commit) issues.push(`${version} tag ${name} missing or on another commit`);
}
const partner = await partnerStatus(npm);
if (partner !== "version matches") console.warn("::warning::Google Antigravity partner catalogue — " + partner);
if (tags.includes(github) && complete.includes(github)) {
  try {
    await auditMarketplace(github, releases.find(p => p.tag_name === releaseTag(github) && !p.draft && !p.prerelease).assets);
  } catch (error) {
    const cause = error instanceof MarketplaceAuditError ? error.message : "Marketplace download failed";
    issues.push(github + " Antigravity " + cause);
  }
}
if (npm !== github || published.some(v => newer(v, npm))) issues.push("Latest pointers diverged");
const sha = git("rev-parse", "refs/tags/" + releaseTag(npm) + "^{commit}");
if ((stable || json(root + "/.claude-plugin/marketplace.json").plugins[0].source.ref === "stable") &&
    stable !== sha) issues.push("stable differs from latest tag");
console.log(JSON.stringify({ tags, npm, github, stable, partner, issues }));
for (const issue of issues) {
  if (issue.endsWith(" superseded")) console.warn("::warning::" + issue);
  else {
    console.error("::error::" + issue);
    process.exitCode = 1;
  }
}
