import { createHash } from "node:crypto";
import { isDeepStrictEqual } from "node:util";
import { releaseTag } from "./release-tags.mjs";

const repository = "https://github.com/ccoalm/ccl-skills";
const partners = "antigravity-plugins-partners";
export const catalogName = "marketplace.json";
export const pluginDetails = {
  name: "ccl-skills", displayName: "CCL Skills",
  author: { name: "CCL Skills maintainers", url: repository },
  homepage: repository + "#readme", license: "Apache-2.0",
  description: "Plan features, diagnose bugs and review changes with reusable engineering skills. Hooks check worktree isolation and merge authorization.",
  suggestedPrompts: ["Plan a feature for this repository", "Diagnose the failing test", "Review my changes"],
};

export function marketplace(version, sha256) {
  const tag = releaseTag(version);
  return {
    name: "ccl-skills",
    plugins: [{
      $schema: "https://antigravity.google/schemas/v1/plugin.json",
      ...pluginDetails, version,
      logo: `https://raw.githubusercontent.com/ccoalm/ccl-skills/${tag}/packages/ccl-skills-npm/scripts/antigravity-logo.svg`,
      source: { type: "archive", url: `${repository}/releases/download/${tag}/antigravity.zip`, sha256 },
    }],
  };
}

export function verifyMarketplace(catalog, version, sha256) {
  if (!/^[0-9a-f]{64}$/.test(sha256) || !isDeepStrictEqual(catalog, marketplace(version, sha256)))
    throw Error("Invalid Antigravity marketplace for " + version);
}

// Only these controlled messages may appear in the audit log.
export class MarketplaceAuditError extends Error {}

// Check the immutable asset for the current tag only. Older catalogues can use older metadata.
export async function auditMarketplace(version, assets, request = fetch) {
  const asset = name => {
    const matches = assets.filter(a => a.name === name);
    if (matches.length !== 1 || matches[0].state !== "uploaded" || !/^sha256:[0-9a-f]{64}$/.test(matches[0].digest))
      throw new MarketplaceAuditError("Missing or ambiguous release digest for " + name);
    return matches[0].digest.slice(7);
  };
  const zip = asset("antigravity.zip"), digest = asset(catalogName);
  const response = await request(`${repository}/releases/download/${releaseTag(version)}/${catalogName}`,
    { signal: AbortSignal.timeout(20_000) });
  if (!response.ok) throw new MarketplaceAuditError("Marketplace HTTP " + response.status);
  const bytes = Buffer.from(await response.arrayBuffer());
  if (createHash("sha256").update(bytes).digest("hex") !== digest) throw new MarketplaceAuditError("Marketplace digest mismatch");
  let catalog;
  try {
    catalog = JSON.parse(bytes);
  } catch {
    throw new MarketplaceAuditError("Marketplace JSON invalid");
  }
  const entry = catalog?.plugins?.[0];
  // The scheduled audit can run newer code than the latest public release.
  if (!Array.isArray(catalog?.plugins) || catalog.name !== pluginDetails.name ||
      catalog.plugins.length !== 1 || entry?.name !== pluginDetails.name ||
      entry.version !== version || !isDeepStrictEqual(entry.source, marketplace(version, zip).plugins[0].source))
    throw new MarketplaceAuditError("Published marketplace does not match the GitHub release");
}

// Google rehosts partner archives. Compare publisher and version, never equate the two ZIP digests.
export async function partnerStatus(version, request = fetch) {
  try {
    const response = await request("https://www.gstatic.com/antigravity/plugins-partners/marketplace.json",
      { redirect: "error", signal: AbortSignal.timeout(10_000) });
    if (!response.ok) return "unavailable";
    const catalog = await response.json();
    if (catalog.name !== partners || !Array.isArray(catalog.plugins)) return "unverified";
    const matches = catalog.plugins.filter(p => p.name === pluginDetails.name);
    if (!matches.length) return "not listed";
    const [entry] = matches;
    if (matches.length !== 1 || entry.homepage !== pluginDetails.homepage ||
        typeof entry.version !== "string" || !/^\d+\.\d+\.\d+$/.test(entry.version) || entry.source?.type !== "archive" ||
        !entry.source.url?.startsWith("https://www.gstatic.com/antigravity/plugins-partners/ccl-skills/") ||
        !/^[0-9a-f]{64}$/.test(entry.source.sha256)) return "unverified";
    return entry.version === version ? "version matches" : `version mismatch (${entry.version})`;
  } catch {
    return "unavailable";
  }
}
