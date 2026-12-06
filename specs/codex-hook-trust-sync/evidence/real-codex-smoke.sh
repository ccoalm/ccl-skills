#!/usr/bin/env bash
# Real-Codex smoke for hooks/codex-hook-trust-sync.py on disposable Codex homes.
# Usage: real-codex-smoke.sh <repo checkout> <new work directory>
# Needs `codex` on PATH, the ccl-skills plugin installed in ~/.codex, and a default home whose
# ccl-skills hooks Codex reports trusted. Reads ~/.codex; writes only inside the work directory.
set -euo pipefail
REPO=$1; W=$2
SCRIPT="$REPO/hooks/codex-hook-trust-sync.py"
mkdir "$W"  # must not exist yet: everything this run creates stays under it
REAL=~/.codex/plugins/cache/ccl-skills/ccl-skills/local
for n in 1 2; do
  mkdir -p "$W/shared$n/cache/ccl-skills/ccl-skills"
  cp -a "$REAL" "$W/shared$n/cache/ccl-skills/ccl-skills/local"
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
  python3 - <<'EOF'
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

export XDG_CONFIG_HOME="$W/xdg-config" XDG_STATE_HOME="$W/xdg-state"
H=(--home "$W/A" --home "$W/B" --home "$W/C")
echo "== real codex: $(codex --version)"
echo "== status before"; python3 -I "$SCRIPT" status "${H[@]}"
python3 -I "$SCRIPT" enable --yes "${H[@]}" >/dev/null
echo "== session-start.sh only (no manual sync)"
env -u CODEX_HOME bash "$REPO/hooks/session-start.sh" </dev/null >/dev/null 2>&1 || true
for _ in $(seq 1 120); do [ -f "$XDG_STATE_HOME/ccl-skills/codex-hook-trust-sync.last.json" ] && break; sleep 1; done
python3 - "$XDG_STATE_HOME/ccl-skills/codex-hook-trust-sync.last.json" <<'EOF'
import json, sys
d = json.load(open(sys.argv[1]))
got = (d["status"], d["writes"], {r["home"].rsplit("/", 1)[1]: r["result"] for r in d["homes"]})
print(*got)
assert got == ("needs-approval", 1, {"A": "unchanged", "B": "updated", "C": "needs-approval"}), got
EOF
echo "== status after"; python3 -I "$SCRIPT" status "${H[@]}"
echo "== manual sync (steady state)"; python3 -I "$SCRIPT" sync; echo "rc=$?"
echo "== B diff (expect only ccl-skills trusted_content_hash lines)"
{ diff "$W/B.before" "$W/B/config.toml" || true; } | grep '^[<>]' | sed -E 's/"sha256:[0-9a-f]{8}[0-9a-f]+"/"sha256:<hash>"/' | sort | uniq -c
python3 - "$W/B.before" "$W/B/config.toml" <<'EOF'
import sys, tomllib
a, b = (tomllib.load(open(p, "rb")) for p in sys.argv[1:])
assert b["model"] == "smoke-model" and b["marketplaces"] == a["marketplaces"] and b["features"] == a["features"]
assert b["hooks"]["state"]["other@market:hooks/hooks.json:stop:0:0"] == a["hooks"]["state"]["other@market:hooks/hooks.json:stop:0:0"]
changed = {k for k in a["hooks"]["state"] if a["hooks"]["state"][k] != b["hooks"]["state"].get(k)}
assert all(k.startswith("ccl-skills@ccl-skills:") for k in changed) and set(b["hooks"]["state"]) == set(a["hooks"]["state"])
print(f"B: {len(changed)} ccl-skills entries changed; model, marketplaces, features and the other plugin's entry kept")
EOF
stat -c 'B mode %a' "$W/B/config.toml"; [ "$(stat -c %a "$W/B/config.toml")" = 600 ]
cmp -s "$W/C.before" "$W/C/config.toml"; echo "== C (other bundle) byte-identical"
echo "== stale expectedVersion is refused by real codex"
python3 - "$SCRIPT" "$W/B" <<'EOF'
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
echo "smoke_ok: candidate $(git -C "$REPO" rev-parse HEAD)"
