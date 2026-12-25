import assert from "node:assert/strict";
import test from "node:test";
import { parseTag, releaseTag, releaseTags, releaseVersion } from "../scripts/release-tags.mjs";

const at = time => Date.parse(time) / 1000;

test("0.28.0 is the last version under the old name", () => {
  for (const [version, tag] of [["0.9.0", "ccl-skills-v0.9.0"], ["0.28.0", "ccl-skills-v0.28.0"],
    ["0.28.1", "v0.28.1"], ["0.29.0", "v0.29.0"], ["1.0.0", "v1.0.0"]]) {
    assert.equal(releaseTag(version), tag);
    assert.equal(parseTag(tag), version);
  }
});

test("the other name of a version is not its release", () => {
  // v0.28.0 exists, on a generated commit.
  for (const tag of ["v0.28.0", "ccl-skills-v0.29.0", "v0.29", "v00.29.0", "v0.29.0-rc.1", "other-v0.29.0", "xv0.29.0", ""]) {
    assert.equal(releaseVersion(tag), undefined, tag);
    assert.throws(() => parseTag(tag), /Unexpected release tag/, tag);
  }
});

test("a release carries the old name too, up to and including 2027-03-31", () => {
  assert.deepEqual(releaseTags("0.29.0", at("2026-12-26T00:00:00Z")), ["v0.29.0", "ccl-skills-v0.29.0"]);
  assert.deepEqual(releaseTags("0.40.0", at("2027-03-31T23:59:59Z")), ["v0.40.0", "ccl-skills-v0.40.0"]);
  assert.deepEqual(releaseTags("0.40.1", at("2027-04-01T00:00:00Z")), ["v0.40.1"]);
  assert.deepEqual(releaseTags("0.28.0", at("2026-12-25T00:00:00Z")), ["ccl-skills-v0.28.0"]);
  assert.throws(() => releaseTags("0.29.0", NaN), RangeError);
});
