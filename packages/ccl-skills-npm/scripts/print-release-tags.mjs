// Prints the tags that a release of the checked-out commit needs, one on each line.
import { commitTime, git } from "./distribution.mjs";
import { releaseTags } from "./release-tags.mjs";

const { version } = JSON.parse(git("show", "HEAD:packages/ccl-skills-npm/package.json"));
console.log(releaseTags(version, commitTime("HEAD")).join("\n"));
