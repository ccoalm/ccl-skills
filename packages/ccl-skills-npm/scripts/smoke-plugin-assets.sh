#!/usr/bin/env bash
# Exercise release ZIPs without any existing host installs or sign-in.
set -euo pipefail
assets=$(cd "$(dirname "$0")/../artifacts/plugins" && pwd)
source_root=$(cd "$assets/../../../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
env -i PATH="$PATH" HOME="$tmp" CODEX_HOME="$tmp/.codex" XDG_CONFIG_HOME="$tmp/.config" \
  XDG_STATE_HOME="$tmp/state" XDG_CACHE_HOME="$tmp/cache" XDG_DATA_HOME="$tmp/data" \
  GIT_CONFIG_NOSYSTEM=1 OPENCODE_DISABLE_AUTOUPDATE=1 bash -s "$assets" "$source_root" <<'SMOKE'
set -euo pipefail
umask 022
assets=$1
source_root=$2
mkdir workspace
cd workspace
expected=$(find "$assets/opencode/skills" -mindepth 2 -maxdepth 2 -name SKILL.md | wc -l)
version=$(jq -er .version "$assets/opencode/package.json")
echo "Testing plugin assets $version with $(opencode --version), agy $(agy --version)"

agy plugin validate --json "$assets/antigravity.zip" > validate.json
# Activation length is a host limit. Preserve the full skill on disk.
jq -e --argjson count "$expected" '
  .components.skills == $count and .components.hooks == 1 and
  all(.findings[]; .severity == "note" or
    (.severity == "warning" and (.file | startswith("skills/")) and (.message | contains("24000"))))
' validate.json >/dev/null
jq -r '.findings[] | select(.severity=="warning") | .file + " " + .message' validate.json
# Exercise the real catalogue loader against the built ZIP, without contacting GitHub.
openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem -subj /CN=127.0.0.1 \
  -addext "subjectAltName=IP:127.0.0.1,DNS:localhost" -days 1 2>/dev/null
tag=$(node --input-type=module -e 'const { releaseTag } = await import(process.argv[1]); console.log(releaseTag(process.argv[2]))' \
  "$source_root/packages/ccl-skills-npm/scripts/release-tags.mjs" "$version")
python3 -I - "$assets" "$version" "$expected" "$tag" <<'PY'
import http.server
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import threading

assets = Path(sys.argv[1])
archive = (assets / "antigravity.zip").read_bytes()
catalog = json.loads((assets / "marketplace.json").read_text())
plugin, = catalog["plugins"]
version = sys.argv[2]
url = f"https://github.com/ccoalm/ccl-skills/releases/download/{sys.argv[4]}/antigravity.zip"
if plugin["source"]["url"] != url:
    sys.exit("unexpected catalogue URL")

class Archive(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/latest/download/marketplace.json", "/antigravity.zip"):
            self.send_response(302)
            target = "catalog" if self.path.endswith(".json") else "asset"
            self.send_header("Location", f"https://localhost:{self.server.server_port}/{target}")
            self.end_headers()
            return
        if self.path not in ("/catalog", "/asset"):
            self.send_error(404)
            return
        data = json.dumps(catalog).encode() if self.path == "/catalog" else archive
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

with http.server.HTTPServer(("127.0.0.1", 0), Archive) as server:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain("cert.pem", "key.pem")
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host, port = server.server_address
    plugin["source"]["url"] = f"https://{host}:{port}/antigravity.zip"
    def validate():
        url = f"https://{host}:{port}/latest/download/marketplace.json"
        return subprocess.run(["agy", "plugin", "validate", "--json", url],
                              env={**os.environ, "SSL_CERT_FILE": str(Path("cert.pem").resolve())},
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)

    result = validate()
    result.check_returncode()
    item, = json.loads(result.stdout)["plugins"]
    if (item["id"] != "ccl-skills/plugin/ccl-skills" or item["version"] != version
            or item["components"]["skills"] != int(sys.argv[3]) or item["components"]["hooks"] != 1):
        sys.exit("unexpected Antigravity marketplace entry")
    plugin["source"]["sha256"] = "0" * 64
    bad = validate()
    if bad.returncode == 0 or "checksum" not in bad.stdout:
        sys.exit("expected Antigravity to refuse an incorrect archive checksum")
    server.shutdown()
print("Antigravity marketplace and checksum rejection verified")
PY

unzip -q "$assets/antigravity.zip" -d agy
cp -R agy previous
manifest=.antigravity-plugin/plugin.json
jq '.version="0.0.0"' "agy/$manifest" > "previous/$manifest"
agy plugin install "$PWD/previous" >/dev/null
agy plugin list --json | jq -e 'any(.[]; .name=="ccl-skills" and .version=="0.0.0")' >/dev/null
agy plugin install "$PWD/agy" >/dev/null
agy plugin list --json | jq -e --arg version "$version" 'any(.[]; .name=="ccl-skills" and .enabled and .version==$version)' >/dev/null
installed="$HOME/.gemini/config/plugins/ccl-skills"
diff -qr agy/skills "$installed/skills"
echo '{}' | python3 -I "$installed/hooks/agy-bridge.py" SessionStart | grep 'ccl-skills-routing' >/dev/null
agy plugin disable ccl-skills
agy plugin list --json | jq -e 'any(.[]; .name=="ccl-skills" and .enabled==false)' >/dev/null
agy plugin enable ccl-skills
agy plugin uninstall ccl-skills
agy plugin list --json | jq -e 'all(.[]; .name!="ccl-skills")' >/dev/null

# OpenCode loads Git plugins in the background. Start one private server and
# wait for agent setup before querying its registries. A standalone list alone
# can exit before setup completes.
server=
stop_server() {
  if [[ -n "$server" ]]; then
    kill "$server" 2>/dev/null || true
    wait "$server" || true
    server=
  fi
}
trap stop_server EXIT
export OPENCODE_PASSWORD
OPENCODE_PASSWORD=$(openssl rand -hex 16)
start_server() {
  stop_server
  local host=127.0.0.1
  local address="http://$host:"
  log=$(mktemp "$HOME/server.XXXXXX")
  opencode serve --hostname "$host" --port 0 >"$log" 2>&1 &
  server=$!
  for _ in {1..100}; do
    if grep -Fq "$address" "$log"; then break; fi
    sleep 0.1
  done
  url=$(grep -Eo "${address}[0-9]+" "$log" | head -1)
  opencode debug agents --server "$url" >/dev/null
}
check_package() {
  local revision path
  revision=$(git -C "$repo" rev-parse --short=7 HEAD)
  opencode plugin list --server "$url" | grep "ccl-skills.*$revision" >/dev/null
  opencode api skill.list --server "$url" > skills.json
  jq -e --argjson count "$expected" '[.data[]|select(.path|contains("/opencode-ccl-skills/skills/"))]|length==$count' skills.json >/dev/null
  path=$(jq -er '.data[] | select(.id=="testing-strategy") | .path' skills.json)
  local installed=${path%/skills/testing-strategy/SKILL.md}
  if [[ $1 == "$repo" ]]; then
    for file in package.json packages/opencode-plugin/git.ts packages/opencode-plugin/ccl-skills.ts \
        agent-context/session-start.md hooks/hooks.json skills/testing-strategy/SKILL.md; do
      cmp "$repo/$file" "$installed/$file"
    done
  else
    diff -qr "$1" "$installed"
  fi
  opencode api command.list --server "$url" | jq -r '.data[].name' > commands.txt
  for file in "$assets/opencode/commands/"*.md; do
    grep -Fx "$(basename "$file" .md)" commands.txt >/dev/null
  done
}

repo="$HOME/fixture"
git init -qb stable "$repo"
mkdir "$repo/packages"
unzip -q "$assets/opencode.zip" -d "$repo/packages/plugin"
diff -qr "$assets/opencode" "$repo/packages/plugin"
jq '.version="0.0.0"' "$assets/opencode/package.json" > "$repo/packages/plugin/package.json"
git -C "$repo" add .
git -C "$repo" -c user.name=Test -c user.email=test@example.invalid commit -qm 'Initial fixture'
target="git+file://$repo#stable::path:packages/plugin"
opencode plugin add "$target"
start_server
check_package "$repo/packages/plugin"
cp "$assets/opencode/package.json" "$repo/packages/plugin/package.json"
git -C "$repo" -c user.name=Test -c user.email=test@example.invalid commit -aqm 'Updated fixture'
opencode plugin update "$target" --server "$url"
start_server
check_package "$assets/opencode"
opencode plugin remove "$target"
stop_server

# Load the source package from the same branch as the marketplace plugins.
repo="$HOME/source"
git init -qb main "$repo"
git -C "$source_root" ls-files -z -- package.json packages/opencode-plugin agent-context hooks skills scripts/owner-dispatch |
  python3 -I -c '
from pathlib import Path
import shutil, sys
root, dest = map(Path, sys.argv[1:])
for name in sys.stdin.buffer.read().decode().split(chr(0)):
    if not name:
        continue
    path = root / name
    if path.resolve() != path or not path.is_file():
        raise SystemExit("Expected a tracked regular file")
    (dest / name).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, dest / name)
' "$source_root" "$repo"
git -C "$repo" add .
git -C "$repo" -c user.name=Test -c user.email=test@example.invalid commit -qm 'Shared source fixture'
git -C "$repo" branch stable
for branch in main stable; do
  git -C "$repo" checkout -q "$branch"
  target="git+file://$repo#$branch"
  opencode plugin add "$target"
  start_server
  check_package "$repo"
  echo "Update $branch" >> "$repo/skills/testing-strategy/SKILL.md"
  git -C "$repo" -c user.name=Test -c user.email=test@example.invalid commit -aqm 'Update skill'
  opencode plugin update "$target" --server "$url"
  start_server
  check_package "$repo"
  opencode plugin remove "$target"
  stop_server
done
start_server
opencode api command.list --server "$url" | jq -e 'all(.data[].name; startswith("ccl-")|not)' >/dev/null
opencode api skill.list --server "$url" | jq -e 'all(.data[].path; contains("/opencode-ccl-skills/skills/")|not)' >/dev/null
echo "Plugin lifecycle checks passed"
SMOKE
