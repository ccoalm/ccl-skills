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

test("Google listing status distinguishes pending, other publishers, drift and outages", async () => {
  const { partnerStatus } = await import("../scripts/antigravity-marketplace.mjs");
  const entry = { name: "ccl-skills", version: state.version, homepage: "https://github.com/ccoalm/ccl-skills#readme",
    source: { type: "archive", url: "https://www.gstatic.com/antigravity/plugins-partners/ccl-skills/ccl-skills.zip", sha256: "a".repeat(64) } };
  const check = plugins => partnerStatus(state.version, async () =>
    Response.json({ name: "antigravity-plugins-partners", plugins }));
  assert.equal(await check([]), "not listed");
  assert.equal(await check([entry]), "version matches");
  assert.equal(await check([{ ...entry, version: "1.0.0" }]), "version mismatch (1.0.0)");
  assert.equal(await check([entry, entry]), "unverified");
  assert.equal(await check([{ ...entry, homepage: "https://example.invalid" }]), "unverified");
  assert.equal(await check([{ ...entry, source: {} }]), "unverified");
  assert.equal(await partnerStatus(state.version, async () => Response.error()), "unavailable");
  assert.equal(await partnerStatus(state.version, async () => { throw Error(); }), "unavailable");
});

test("the latest published catalogue must identify the tag and actual ZIP digest", async () => {
  const { marketplace, verifyMarketplace } = await import("../scripts/antigravity-marketplace.mjs");
  const zip = "b".repeat(64);
  const catalog = marketplace(state.version, zip);
  verifyMarketplace(catalog, state.version, zip);
  assert.throws(() => verifyMarketplace(catalog, state.version, "a".repeat(64)), /Invalid Antigravity/);
  assert.throws(() => verifyMarketplace(catalog, "1.0.0", zip), /Invalid Antigravity/);
  catalog.plugins[0].source.url = "https://example.invalid/other.zip";
  assert.throws(() => verifyMarketplace(catalog, state.version, zip), /Invalid Antigravity/);
});

test("daily audit binds the latest catalogue to both published digests", async () => {
  const { marketplace, auditMarketplace } = await import("../scripts/antigravity-marketplace.mjs");
  const { createHash } = await import("node:crypto");
  const zip = "a".repeat(64);
  const bytes = JSON.stringify(marketplace(state.version, zip));
  const assets = [
    { name: "antigravity.zip", state: "uploaded", digest: "sha256:" + zip },
    { name: "marketplace.json", state: "uploaded", digest: "sha256:" + createHash("sha256").update(bytes).digest("hex") },
  ];
  const request = async () => new Response(bytes);
  await auditMarketplace(state.version, assets, request);
  await assert.rejects(auditMarketplace(state.version, assets.slice(0, 1), request), /digest/);
  await assert.rejects(auditMarketplace(state.version, assets, async () => new Response("other")), /digest/);
  assets[0].digest = "sha256:" + "b".repeat(64);
  await assert.rejects(auditMarketplace(state.version, assets, request), /does not match/);
});
