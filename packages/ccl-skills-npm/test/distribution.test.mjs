import test from "node:test";
import assert from "node:assert/strict";
import { decision, missingAssets, verifyPage, auditVersions } from "../scripts/distribution.mjs";

const state = {
  version: "1.9.9", npm: "1.9.8", github: "1.9.7", stable: "1.8.0",
  integrity: "sha512-verified", existing: null, page: false,
};

test("a new version can publish once, a lost response can only resume", () => {
  assert.equal(decision(state), "publish");
  const published = { ...state, npm: state.version, existing: state.integrity };
  assert.equal(decision(published), "resume");
  assert.equal(decision({ ...published, page: true }), "resume");
  assert.throws(() => decision({ ...published, existing: "different" }), /integrity/);
  assert.throws(() => decision({ ...published, npm: "1.9.8" }), /latest/);
});

test("out-of-order tags cannot take Latest or advance a channel", () => {
  for (const key of ["npm", "github", "stable"]) {
    const moved = { ...state, [key]: "1.10.0" };
    assert.equal(decision(moved), "superseded");
    assert.equal(decision({ ...moved, existing: state.integrity }), "historical");
    assert.throws(() => decision({ ...state, [key]: state.version }), /missing/);
    assert.throws(() => decision({ ...state, [key]: "01.0.0" }), /version/);
  }
  assert.throws(() => decision({ ...state, page: true }), /missing/);
  assert.throws(() => decision({ ...state, npm: undefined }), /version/);
});

test("retries only add absent assets after verifying the page and every existing digest", () => {
  const page = { tag_name: "ccl-skills-v1.9.9", name: "@ccoalm/ccl-skills 1.9.9",
    body: "notes\r\n", draft: false, prerelease: false };
  verifyPage(page, "1.9.9", "notes\n");
  for (const bad of [{ name: "" }, { body: "edit" }, { draft: true }, { prerelease: true }, { tag_name: "" }])
    assert.throws(() => verifyPage({ ...page, ...bad }, "1.9.9", "notes"));
  const asset = { name: "a.zip", state: "uploaded", digest: "sha256:abc" };
  const expected = { "a.zip": "abc", "b.zip": "def" };
  assert.deepEqual(missingAssets([asset], expected), ["b.zip"]);
  for (const bad of [{ digest: "bad" }, { state: "starter" }])
    assert.throws(() => missingAssets([{ ...asset, ...bad }], expected), /a.zip/);
});

test("audit reports queue gaps separately from historical supersession", () => {
  const tags = ["1.0.0", "1.0.1", "1.0.2"];
  assert.deepEqual(auditVersions(tags, ["1.0.1"], []),
    ["1.0.0 superseded", "1.0.1 missing page or assets", "1.0.2 missing npm"]);
  assert.deepEqual(auditVersions(tags, tags, tags), []);
});
