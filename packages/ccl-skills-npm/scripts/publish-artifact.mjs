import { execFileSync } from "node:child_process";
import { appendFileSync, writeFileSync } from "node:fs";
import { setTimeout as delay } from "node:timers/promises";
import { verifyArtifact } from "./verify-artifact.mjs";
import { assetHashes, candidate, digest, directory, inspect, manifest, registry } from "./distribution.mjs";

const identity = candidate();
if (process.env.REQUIRE_CLEAN_RELEASE !== "1" || process.env.EXPECT_SOURCE_COMMIT !== identity.sourceCommit)
  throw Error("Release requires clean source binding");
const { artifact, metadata } = verifyArtifact(process.argv[2]);
const release = { ...identity, integrity: metadata.integrity, assets: assetHashes(identity.version) };
writeFileSync(directory + "/" + manifest, JSON.stringify(release, null, 2) + "\n", { flag: "wx" });
appendFileSync(process.env.GITHUB_OUTPUT, "manifest=" + digest(manifest) + "\n");

const { action } = await inspect(release);
if (action === "publish") {
  console.log(JSON.stringify({ status: "publishing-verified-artifact", ...release }));
  // Never retry a write on an ambiguous response. A full rerun verifies the registry first.
  execFileSync("npm", ["publish", artifact, "--access", "public", "--tag", "latest"], { stdio: "inherit", timeout: 300_000 });
  // A registry cache can expose the new version and latest at different times.
  for (const wait of [0, 5, 10, 15, 30, 60]) {
    await delay(wait * 1000);
    const { npm, versions } = await registry();
    const current = versions[release.version];
    if (current && current.dist.integrity !== release.integrity) throw Error("npm integrity mismatch");
    if (current && npm === release.version) break;
  }
  if ((await inspect(release)).action !== "resume") throw Error("npm publication not confirmed");
}
