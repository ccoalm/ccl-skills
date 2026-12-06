#!/usr/bin/env bash
# Real-Codex smoke for hooks/codex-hook-trust-sync.py on disposable Codex homes.
# Usage: real-codex-smoke.sh <repo checkout> <new work directory>
# Needs `codex` on PATH, the ccl-skills plugin installed in ~/.codex, and a default home whose
# ccl-skills hooks Codex reports trusted. Reads ~/.codex; writes only inside the work directory.
# Every claim the plan's Final validation makes is asserted here; any failure exits non-zero.
set -euo pipefail
REPO=$(cd "$1" && pwd)
git -C "$REPO" diff --quiet HEAD || { echo "the checkout has uncommitted changes; commit first so the result names its candidate" >&2; exit 2; }
mkdir "$2"  # must not exist yet: everything this run creates stays under it
W=$(cd "$2" && pwd)
SCRIPT="$REPO/hooks/codex-hook-trust-sync.py"
REAL=~/.codex/plugins/cache/ccl-skills/ccl-skills/local
for n in 1 2; do
  mkdir -p "$W/shared$n/cache/ccl-skills/ccl-skills"
  cp -RL "$REAL" "$W/shared$n/cache/ccl-skills/ccl-skills/local"  # -L: real copies, no link back to the install
done
echo "# smoke bundle variant" >> "$W/shared2/cache/ccl-skills/ccl-skills/local/hooks/session-start.sh"

head_cfg='model = "smoke-model"

[marketplaces.ccl-skills]
source_type = "git"
source = "https://github.com/ccoalm/ccl-skills.git"

[plugins."ccl-skills@ccl-skills"]
enabled = true

[features]
hooks = true
'
real_trust() {  # the ccl-skills trust tables of the real default home
  python3 -B - <<'EOF'
import tomllib, os, json
d = tomllib.load(open(os.path.expanduser("~/.codex/config.toml"), "rb"))
for k, v in d["hooks"]["state"].items():
    if k.startswith("ccl-skills@ccl-skills:"):
        print(f'[hooks.state.{json.dumps(k)}]\ntrusted_hash = "{v["trusted_hash"]}"\ntrusted_content_hash = "{v["trusted_content_hash"]}"\n')
EOF
}
OLD="sha256:$(printf '0%.0s' {1..64})"
mk() {  # name shared trust-mode
  mkdir -p "$W/$1"; ln -s "$W/$2" "$W/$1/plugins"
  { printf '%s\n' "$head_cfg"
    if [ "$3" = stale ]; then real_trust | sed -E "s/^trusted_content_hash = .*/trusted_content_hash = \"$OLD\"/"; else real_trust; fi
    printf '[hooks.state."other@market:hooks/hooks.json:stop:0:0"]\ntrusted_hash = "sha256:keep"\ntrusted_content_hash = "sha256:keep"\n'
  } > "$W/$1/config.toml"
  chmod 600 "$W/$1/config.toml"
}
mk A shared1 trusted
mk B shared1 stale
mk C shared2 stale
cp "$W/B/config.toml" "$W/B.before"; cp "$W/C/config.toml" "$W/C.before"

export XDG_CONFIG_HOME="$W/xdg-config" XDG_STATE_HOME="$W/xdg-state" PYTHONDONTWRITEBYTECODE=1
H=(--home "$W/A" --home "$W/B" --home "$W/C")
expect_status() {  # label expected-A expected-B expected-C
  python3 -I "$SCRIPT" status --json "${H[@]}" | python3 -B -c '
import json, sys
label, want = sys.argv[1], dict(zip("ABC", sys.argv[2:]))
got = {r["home"].rsplit("/", 1)[1]: r["state"] for r in json.load(sys.stdin)["homes"]}
print(label, got)
assert got == want, (label, got, want)' "$@"
}
echo "== real codex: $(codex --version)"
expect_status "status before:" in-sync stale stale
python3 -I "$SCRIPT" enable --yes "${H[@]}" >/dev/null
echo "== session-start.sh only (no manual sync)"
env -u CODEX_HOME bash "$REPO/hooks/session-start.sh" </dev/null >/dev/null 2>&1 || true
LAST="$XDG_STATE_HOME/ccl-skills/codex-hook-trust-sync.last.json"
for _ in $(seq 1 120); do [ -f "$LAST" ] && break; sleep 1; done
python3 -B - "$LAST" <<'EOF'
import json, sys
d = json.load(open(sys.argv[1]))
got = (d["status"], d["writes"], {r["home"].rsplit("/", 1)[1]: r["result"] for r in d["homes"]})
print("session-start sync:", *got)
assert got == ("needs-approval", 1, {"A": "unchanged", "B": "updated", "C": "needs-approval"}), got
EOF
# C stays stale: real Codex reports another currentHash for the other bundle, so nothing is copied across.
expect_status "status after:" in-sync in-sync stale
cp "$W/B/config.toml" "$W/B.after"
echo "== manual sync (steady state)"
python3 -I "$SCRIPT" sync --json | python3 -B -c '
import json, sys
d = json.load(sys.stdin)
got = (d["status"], d["writes"], {r["home"].rsplit("/", 1)[1]: r["result"] for r in d["homes"]})
print(*got)
assert got == ("needs-approval", 0, {"A": "unchanged", "B": "unchanged", "C": "needs-approval"}), got'
cmp -s "$W/B.after" "$W/B/config.toml"; echo "B untouched by the steady-state run"
echo "== B before vs after"
python3 -B - "$W/B.before" "$W/B/config.toml" <<'EOF'
import sys, tomllib
a, b = (tomllib.load(open(p, "rb")) for p in sys.argv[1:])
assert {k: v for k, v in a.items() if k != "hooks"} == {k: v for k, v in b.items() if k != "hooks"}, "settings outside hooks changed"
assert set(a["hooks"]) == set(b["hooks"]) == {"state"}
sa, sb = a["hooks"]["state"], b["hooks"]["state"]
assert set(sa) == set(sb), "hook entries added or removed"
changed = {k for k in sa if sa[k] != sb[k]}
assert changed and all(k.startswith("ccl-skills@ccl-skills:") for k in changed), changed
assert all(set(sb[k]) == set(sa[k]) == {"trusted_hash", "trusted_content_hash"} for k in changed)
print(f"B: {len(changed)} ccl-skills entries changed, only their two trust fields; every other setting and entry identical")
EOF
[ "$(stat -c %a "$W/B/config.toml")" = 600 ]; echo "B mode 600"
cmp -s "$W/C.before" "$W/C/config.toml"; echo "C (other bundle) byte-identical"
echo "== stale expectedVersion is refused by real codex"
python3 -B - "$SCRIPT" "$W/B" <<'EOF'
import importlib.util, os, sys
spec = importlib.util.spec_from_file_location("s", sys.argv[1]); s = importlib.util.module_from_spec(spec); spec.loader.exec_module(s)
home = sys.argv[2]; before = open(os.path.join(home, "config.toml"), "rb").read()
with s.open_codex(s.find_codex(os.environ), home, dict(os.environ)) as codex:
    version, values = codex.read()
    with open(os.path.join(home, "config.toml"), "a") as f:
        f.write('\n[smoke]\nexternal = true\n')
    key = next(iter(values))
    try:
        codex.write(version, {key: ("sha256:" + "1" * 64, "sha256:" + "1" * 64)})
        sys.exit("NOT REFUSED")
    except s.CodexError as e:
        print("refused:", e)
        assert str(e) == "configVersionConflict", e
after = open(os.path.join(home, "config.toml"), "rb").read()
assert after == before + b'\n[smoke]\nexternal = true\n'
print("file holds only the external edit")
EOF
echo "smoke_ok: candidate $(git -C "$REPO" rev-parse HEAD) (clean checkout)"
