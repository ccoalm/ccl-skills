// The names of the tags on a release. Up to lastOldVersion, a release has the name
// ccl-skills-vX.Y.Z, and a tag vX.Y.Z is not its commit. Later releases have the name vX.Y.Z.
// Updaters that were installed before look only for the old name, so a release also carries
// it, on the same commit, up to the day bothNamesUntil.
import { readFileSync } from "node:fs";

const { lastOldVersion, bothNamesUntil } =
  JSON.parse(readFileSync(new URL("release-tags.json", import.meta.url), "utf8"));

export function parts(version) {
  if (typeof version !== "string" || !/^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/.test(version))
    throw Error("Invalid stable version " + version);
  return version.split(".").map(BigInt);
}
export function newer(a, b) {
  const x = parts(a), y = parts(b);
  const i = x.findIndex((v, j) => v !== y[j]);
  return i >= 0 && x[i] > y[i];
}

const oldName = version => "ccl-skills-v" + version;
export const releaseTag = version => newer(version, lastOldVersion) ? "v" + version : oldName(version);

// The version whose release has this tag, or undefined for any other tag.
export function releaseVersion(tag) {
  const version = /^(?:ccl-skills-)?v((?:(?:0|[1-9]\d*)\.){2}(?:0|[1-9]\d*))$/.exec(tag)?.[1];
  return version && releaseTag(version) === tag ? version : undefined;
}
export function parseTag(tag) {
  const version = releaseVersion(tag);
  if (!version) throw Error("Unexpected release tag " + tag);
  return version;
}

// `committed` is the time of the release commit in seconds. It never changes, so a rerun
// after the last day needs the same tags as the first run.
export function releaseTags(version, committed) {
  const day = new Date(committed * 1000).toISOString().slice(0, 10);
  const tag = releaseTag(version);
  return tag !== oldName(version) && day <= bothNamesUntil ? [tag, oldName(version)] : [tag];
}
