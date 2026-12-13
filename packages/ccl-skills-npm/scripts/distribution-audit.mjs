// Read-only. Include the first tag containing this workflow and subsequent versions.
import {
  archives, auditVersions, git, stableHead, json, latest, manifest, newer, pages, parseTag, prefix, registry, root,
} from "./distribution.mjs";

const tags = git("tag", "--list", prefix + "*").split("\n")
  .filter(tag => /^ccl-skills-v\d+\.\d+\.\d+$/.test(tag))
  .filter(tag => git("ls-tree", "--full-tree", tag, ".github/workflows/distribution-audit.yml"))
  .map(parseTag);
const { npm, versions } = await registry();
const github = latest();
const stable = stableHead();
const complete = pages().filter(page => !page.draft && !page.prerelease && page.tag_name.startsWith(prefix)
  && [...archives, manifest].every(name => page.assets.some(a => a.name === name && a.state === "uploaded" && a.digest)))
  .map(page => parseTag(page.tag_name));
const published = Object.keys(versions).filter(v => /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/.test(v));
const issues = auditVersions(tags, published, complete);
if (npm !== github || published.some(v => newer(v, npm))) issues.push("Latest pointers diverged");
const sha = git("rev-parse", "refs/tags/" + prefix + npm + "^{commit}");
if ((stable || json(root + "/.claude-plugin/marketplace.json").plugins[0].source.ref === "stable") &&
    stable !== sha) issues.push("stable differs from latest tag");
console.log(JSON.stringify({ tags, npm, github, stable, issues }));
for (const issue of issues) {
  if (issue.endsWith(" superseded")) console.warn("::warning::" + issue);
  else {
    console.error("::error::" + issue);
    process.exitCode = 1;
  }
}
