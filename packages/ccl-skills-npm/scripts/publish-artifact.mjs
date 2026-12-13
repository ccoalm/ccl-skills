import { execFileSync } from "node:child_process";
import { appendFileSync, writeFileSync } from "node:fs";
import { verifyArtifact } from "./verify-artifact.mjs";
import { assetHashes, candidate, confirmPublication, digest, directory, inspect, manifest } from "./distribution.mjs";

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
  await confirmPublication(release);
}
