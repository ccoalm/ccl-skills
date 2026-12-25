import test from "node:test";
import assert from "node:assert/strict";
import { confirmPublication, decision, missingAssets, verifyPage, auditVersions } from "../scripts/distribution.mjs";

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
  const page = { tag_name: "v1.9.9", name: "@ccoalm/ccl-skills 1.9.9",
    body: "notes\r\n", draft: false, prerelease: false };
  verifyPage(page, "1.9.9", "notes\n");
  for (const bad of [{ name: "" }, { body: "edit" }, { draft: true }, { prerelease: true }, { tag_name: "ccl-skills-v1.9.9" }])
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
  const url = version => marketplace(version, zip).plugins[0].source.url;
  assert.match(url("0.28.0"), /\/download\/ccl-skills-v0\.28\.0\/antigravity\.zip$/);
  assert.match(url("0.29.0"), /\/download\/v0\.29\.0\/antigravity\.zip$/);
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
  const request = async url => {
    assert.equal(url, "https://github.com/ccoalm/ccl-skills/releases/download/v1.9.9/marketplace.json");
    return new Response(bytes);
  };
  await auditMarketplace(state.version, assets, request);
  await assert.rejects(auditMarketplace(state.version, assets.slice(0, 1), request), /digest/);
  await assert.rejects(auditMarketplace(state.version, assets, async () => new Response("other")), /digest/);
  assets[0].digest = "sha256:" + "b".repeat(64);
  await assert.rejects(auditMarketplace(state.version, assets, request), /does not match/);
});

// The registry is modelled against a fake clock: `appears`, `latestAt`, `failUntil` and
// `incompleteAt` are minutes after publish, and every read takes `latency` seconds.
function propagation({ appears = Infinity, latestAt = appears, integrity = state.integrity, failUntil = 0,
  incompleteAt = Infinity, latency = 0 } = {}) {
  const release = { version: state.version, integrity: state.integrity };
  const world = { now: 0, reads: 0, checks: 0, last: undefined };
  const unavailable = message => Object.assign(Error(message), { unavailable: true });
  const read = async () => {
    world.reads++;
    const minutes = world.now / 60_000;
    world.now += latency * 1000;
    if (minutes < failUntil) throw unavailable("Registry HTTP 503");
    if (minutes >= incompleteAt) throw Error("Incomplete npm registry response");
    const versions = { [state.npm]: { dist: { integrity: "sha512-old" } } };
    if (minutes >= appears) versions[state.version] = { dist: { integrity } };
    return world.last = { npm: minutes >= latestAt ? state.version : state.npm, versions };
  };
  // Mirrors inspect(), but only over the snapshot that confirmed the version: a second
  // read could hit a staler cache and reintroduce the false failure.
  const check = async (_, { snapshot } = {}) => {
    world.checks++;
    assert.equal(snapshot, world.last, "the release check reuses the confirming snapshot");
    const { npm, versions } = snapshot;
    return { action: decision({ ...state, npm, existing: versions[state.version]?.dist.integrity ?? null }) };
  };
  const sleep = async ms => { world.now += ms; };
  const options = { read, check, sleep, now: () => world.now, log: () => {} };
  return { world, confirm: () => confirmPublication(release, options) };
}

test("publication confirmation waits out a registry that propagates after several minutes", async () => {
  const { world, confirm } = propagation({ appears: 7 });
  await confirm();
  assert.ok(world.now >= 7 * 60_000 && world.now < 9 * 60_000, "confirms soon after the version appears");
  assert.equal(world.checks, 1);
});

test("publication confirmation tolerates an unavailable registry and a lagging latest tag", async () => {
  const { world, confirm } = propagation({ failUntil: 3, appears: 5, latestAt: 9 });
  await confirm();
  assert.ok(world.now >= 9 * 60_000 && world.now < 11 * 60_000);
});

test("slow registry reads do not shorten the confirmation window", async () => {
  const { world, confirm } = propagation({ appears: 24 + 58 / 60, latency: 15 });
  await confirm();
  assert.ok(world.now >= 25 * 60_000 && world.now <= 25 * 60_000 + 15_000);
});

test("publication confirmation fails closed with recovery guidance after a bounded wait", async () => {
  const { world, confirm } = propagation({ latency: 7 });
  await assert.rejects(confirm(), error =>
    /npm publication not confirmed after 25 minutes/.test(error.message) &&
    /version missing/.test(error.message) && /Recover partial releases/.test(error.message) &&
    /latest tag points to it/.test(error.message));
  assert.ok(world.now >= 25 * 60_000 && world.now <= 25 * 60_000 + 7_000, "waits the full window and no longer");
  assert.equal(world.checks, 0, "never reports a release that the registry has not confirmed");

  const lagging = propagation({ appears: 2, latestAt: Infinity });
  await assert.rejects(lagging.confirm(), /npm publication not confirmed/);
  assert.equal(lagging.world.checks, 0);
});

test("publication confirmation stops at the first differing integrity, before latest moves", async () => {
  const { world, confirm } = propagation({ appears: 6, latestAt: Infinity, integrity: "sha512-other" });
  await assert.rejects(confirm(), /npm integrity mismatch/);
  assert.ok(world.now >= 6 * 60_000 && world.now < 7 * 60_000, "rejects on the first conflicting read");
  assert.equal(world.checks, 0);
});

test("publication confirmation never retries an invalid registry response", async () => {
  const { world, confirm } = propagation({ incompleteAt: 2, appears: 4 });
  await assert.rejects(confirm(), /Incomplete npm registry response/);
  assert.ok(world.now >= 2 * 60_000 && world.now < 3 * 60_000);
  assert.equal(world.checks, 0);
});

test("publication confirmation never retries a failed release check", async () => {
  let checks = 0, now = 0;
  const snapshot = { npm: state.version, versions: { [state.version]: { dist: { integrity: state.integrity } } } };
  const options = { read: async () => snapshot, sleep: async ms => { now += ms; }, now: () => now, log: () => {},
    check: async () => { checks++; throw Error("Conflicting draft or existing release"); } };
  await assert.rejects(confirmPublication({ version: state.version, integrity: state.integrity }, options), /Conflicting draft/);
  assert.equal(checks, 1);
  assert.equal(now, 0);
  options.check = async () => ({ action: "historical" });
  await assert.rejects(confirmPublication({ version: state.version, integrity: state.integrity }, options),
    /not confirmed: release decision is historical/);
});

test("only network failures, rate limits and server errors are retryable registry reads", async t => {
  const { registry } = await import("../scripts/distribution.mjs");
  const original = globalThis.fetch;
  t.after(() => { globalThis.fetch = original; });
  const body = { name: "@ccoalm/ccl-skills", "dist-tags": { latest: "1.0.0" }, versions: { "1.0.0": { dist: { integrity: "sha512-x" } } } };
  const outcome = async respond => {
    globalThis.fetch = async (_, options) => {
      assert.equal(options.redirect, "manual", "a redirect reaches the status check");
      return respond();
    };
    try { return await registry(); } catch (error) { return error.unavailable ? "retry" : "stop: " + error.message; }
  };
  assert.equal(await outcome(() => Promise.reject(new TypeError("fetch failed"))), "retry");
  assert.equal(await outcome(() => new Response("", { status: 503 })), "retry");
  assert.equal(await outcome(() => new Response("", { status: 429 })), "retry");
  assert.equal(await outcome(() => new Response("", { status: 403 })), "stop: Registry HTTP 403");
  assert.equal(await outcome(() => new Response("", { status: 404 })), "stop: Registry HTTP 404");
  assert.equal(await outcome(() => new Response("", { status: 302 })), "stop: Registry HTTP 302");
  assert.equal(await outcome(() => new Response(JSON.stringify(body), { status: 202 })), "stop: Registry HTTP 202");
  assert.equal(await outcome(() => ({ status: 600, json: async () => body })), "stop: Registry HTTP 600");
  assert.equal(await outcome(() => new Response("{not json", { status: 200 })), "stop: Invalid npm registry response");
  assert.equal(await outcome(() => new Response(JSON.stringify({ ...body, versions: {} }))), "stop: Incomplete npm registry response");
  assert.deepEqual(await outcome(() => Response.json(body)), { npm: "1.0.0", versions: body.versions });
});
