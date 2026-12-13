// Read-only. Include the first tag containing this workflow and subsequent versions.
import {
  releaseAssets, auditVersions, git, stableHead, json, latest, manifest, newer, pages, parseTag, prefix, registry, root,
} from "./distribution.mjs";

import { auditMarketplace, MarketplaceAuditError, partnerStatus } from "./antigravity-marketplace.mjs";

const tags = git("tag", "--list", prefix + "*").split("\n")
  .filter(tag => /^ccl-skills-v\d+\.\d+\.\d+$/.test(tag))
  .filter(tag => git("ls-tree", "--full-tree", tag, ".github/workflows/distribution-audit.yml"))
  .map(parseTag);
const { npm, versions } = await registry();
const github = latest();
const stable = stableHead();
const releases = pages();
const complete = releases.filter(page => !page.draft && !page.prerelease && page.tag_name.startsWith(prefix)
  && [...releaseAssets, manifest].every(name => page.assets.some(a => a.name === name && a.state === "uploaded" && a.digest)))
  .map(page => parseTag(page.tag_name));
const published = Object.keys(versions).filter(v => /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/.test(v));
const issues = auditVersions(tags, published, complete);
const partner = await partnerStatus(npm);
if (partner !== "version matches") console.warn("::warning::Google Antigravity partner catalogue — " + partner);
if (tags.includes(github) && complete.includes(github)) {
  try {
    await auditMarketplace(github, releases.find(p => p.tag_name === prefix + github && !p.draft && !p.prerelease).assets);
  } catch (error) {
    const cause = error instanceof MarketplaceAuditError ? error.message : "Marketplace download failed";
    issues.push(github + " Antigravity " + cause);
  }
}
if (npm !== github || published.some(v => newer(v, npm))) issues.push("Latest pointers diverged");
const sha = git("rev-parse", "refs/tags/" + prefix + npm + "^{commit}");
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
