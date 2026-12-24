#!/usr/bin/env bash
# Install ccl-skills for every detected host (Claude Code and Codex plugins, native OpenCode skills and plugin,
# native Antigravity plugin) and turn on automatic updates by default.
#
# Usage:
#   bash scripts/install.sh                      # Claude/Codex plugins + native OpenCode skills (leaves ~/.agents/skills alone)
#   bash scripts/install.sh --codex-cron         # also install a daily cron job that stands in for Codex auto-update
#   bash scripts/install.sh --with-agent-skills  # also sync the unmaintained ~/.agents/skills compatibility path (only tools such as Tabnine and Pi need it)
#
# ~/.agents/skills is no longer synced by default: that compatibility path is unmaintained and
# `make update` does not refresh it, so installing it by default would leave a copy that goes stale
# and can also win over the latest version in ~/.config/opencode/skills (OpenCode scans both
# directories and uses whichever skill of the same name it resolves first).
#
# Automatic updates differ per host:
#   - Claude Code: supported natively. The install sets autoUpdate on the marketplace. After the catalog refreshes, still check the installed version.
#   - Codex: no native auto-update. Refresh by hand with `codex plugin marketplace upgrade && codex plugin add`
#     (upgrade refreshes the snapshot, plugin add installs the copy). --codex-cron installs a daily cron job that
#     runs both steps; it changes your crontab, so it is your choice.
#   - Antigravity: no automatic update. `make update` follows the release channel; running the install script by
#     itself uses the current checkout. It replaces only a ccl-skills plugin that this installer put there; a plugin
#     of the same name from elsewhere is left as it is and the install exits with an error.
#   - Agent Skills (with --with-agent-skills): Tabnine, Pi and similar tools read ~/.agents/skills. Install or refresh
#     with `npx skills add <repo> --skill '*' -g -y`, then usually restart the tool or open a new session.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"

HTTP_URL="https://github.com/ccoalm/ccl-skills.git"   # Claude marketplace accepts only http(s)
SSH_URL="https://github.com/ccoalm/ccl-skills.git"  # used by the Codex marketplace
MP="ccl-skills"
PLUGIN="ccl-skills@ccl-skills"
CODEX_CRON=0
WITH_AGENT_SKILLS=0
INSTALL_STATUS=0
for arg in "$@"; do
  case "$arg" in
    --codex-cron) CODEX_CRON=1 ;;
    --with-agent-skills) WITH_AGENT_SKILLS=1 ;;
    *) echo "Unknown option: ${arg} (available: --codex-cron --with-agent-skills)"; exit 2 ;;
  esac
done

warn_legacy_links() {
# ── Old symlink notice (use the plugin or the symlink, not both, or skills load twice) ──
echo "Checking for old symlinks"
found=0
for base in "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills" "${CODEX_HOME:-$HOME/.codex}/skills"; do
  [ -d "$base" ] || continue
  for l in "$base"/*; do
    [ -L "$l" ] || continue
    case "$(readlink "$l")" in *ccoalm/ccl-skills*) echo "  ⚠ Leftover symlink: $l"; found=1;; esac
  done
done
[ "$found" = 1 ] && echo "  → The Claude/Codex plugin has taken over, so consider deleting the symlinks above (with both the plugin and a symlink, skills load twice). Do not delete ~/.agents/skills, which OpenCode reads automatically, or the symlinks that tools use to reach it, such as ~/.tabnine/agent/skills and ~/.pi/agent/skills." || echo "  ✔ No old Claude/Codex symlink points to this repository"

}

# Both catalogs opt in together. Existing profiles use the ownership and
# source checks even before activation. Never retry a failed stable install
# with local checkout files.
if [ -f "$SCRIPT_DIR/../Makefile" ]; then
  channel=$(python3 -I "$SCRIPT_DIR/stable-update.py" channel) || exit "$?"
  if [ "$channel" = stable ] || [ -d "${CODEX_HOME:-$HOME/.codex}/plugins" ] ||
     [ -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/plugins" ] || [ -d "$HOME/.config/opencode" ] ||
     [ "$WITH_AGENT_SKILLS" = 1 -a -d "$HOME/.agents/skills" ]; then
    python3 -I "$SCRIPT_DIR/stable-update.py" install "$@" || INSTALL_STATUS=$?
    warn_legacy_links
    exit "$INSTALL_STATUS"
  fi
fi

note() { printf '\n\033[1m%s\033[0m\n' "$*"; }
record_failure() {
  # Continue independent host installs, retaining the first failed operation.
  [ "$INSTALL_STATUS" -ne 0 ] || INSTALL_STATUS="$1"
}

# ── Claude Code ────────────────────────────────────────────────────────────
if command -v claude >/dev/null 2>&1; then
  note "[Claude] Register the marketplace, install, turn on automatic updates"
  claude plugin marketplace add "$HTTP_URL" 2>&1 | tail -1 || record_failure "$?"
  settings="$HOME/.claude/settings.json"
  if command -v jq >/dev/null 2>&1 && [ -f "$settings" ]; then
    # Write the complete extraKnownMarketplaces entry (source + autoUpdate) to turn on Claude's native auto-update.
    # source is required: `plugin marketplace add` writes only ~/.claude/plugins/known_marketplaces.json, not
    # settings.json, so setting autoUpdate alone would create an invalid entry without a source, and Claude would
    # skip the whole settings.json (its env and tokens stop working too). Assigning the whole entry (a merge) also
    # repairs an entry that is already broken.
    # Atomic write: jq writes to a temporary file in the same directory, which replaces the original with mv only
    # after a non-empty check. If jq fails or prints nothing, the original settings stay as they are
    # (`> $settings` would truncate first, and a later failure would lose settings that hold tokens).
    stmp="$(mktemp "${settings}.XXXXXX")"
    # `if type=="object"` guard: if settings is not a JSON object (null, array, scalar or broken JSON), error out, write nothing and leave the file as it is.
    if jq --arg mp "$MP" --arg url "$HTTP_URL" \
         'if type=="object" then (.extraKnownMarketplaces[$mp] = ((.extraKnownMarketplaces[$mp] // {}) + {source:{source:"git",url:$url}, autoUpdate:true})) else error("settings not an object") end' \
         "$settings" > "$stmp" 2>/dev/null && [ -s "$stmp" ]; then
      mv "$stmp" "$settings" \
        && echo "  ✔ settings.json: $MP marketplace (source + autoUpdate) written"
    else
      rm -f "$stmp"
      echo "  ⚠ settings.json was not written automatically (jq failed, or settings is not a JSON object), and the file is unchanged. Add this by hand: extraKnownMarketplaces.$MP = {\"source\":{\"source\":\"git\",\"url\":\"$HTTP_URL\"},\"autoUpdate\":true}."
    fi
  else
    echo "  ⚠ Not written automatically (jq or settings.json is missing). Add the complete entry by hand: extraKnownMarketplaces.$MP = {\"source\":{\"source\":\"git\",\"url\":\"$HTTP_URL\"},\"autoUpdate\":true}. An entry with only autoUpdate makes the whole settings.json invalid."
  fi
  claude plugin install "$PLUGIN" 2>&1 | tail -1 || record_failure "$?"
else
  echo "[Claude] claude CLI not found, skipped"
fi

# ── Codex ──────────────────────────────────────────────────────────────────
if command -v codex >/dev/null 2>&1; then
  note "[Codex] Register the marketplace, install"
  codex plugin marketplace add "$SSH_URL" 2>&1 | tail -1 || record_failure "$?"
  codex plugin add "$PLUGIN" 2>&1 | tail -1 || record_failure "$?"
  if [ "$CODEX_CRON" = 1 ]; then
    python3 -I "$SCRIPT_DIR/stable-update.py" schedule || record_failure "$?"
  else
    echo "  ⓘ Refresh Codex by hand: make update"
    echo "    For daily updates, run this script again with --codex-cron (installs a daily cron job)."
  fi
else
  echo "[Codex] codex CLI not found, skipped"
fi

# ── Native OpenCode skills/plugin (--no-agent by default; only --with-agent-skills syncs the unmaintained ~/.agents/skills)
if command -v opencode >/dev/null 2>&1; then
  if [ "$WITH_AGENT_SKILLS" = 1 ]; then
    bash "$SCRIPT_DIR/install-opencode.sh" || record_failure "$?"
  else
    bash "$SCRIPT_DIR/install-opencode.sh" --no-agent || record_failure "$?"
  fi
else
  echo "[OpenCode] opencode CLI not found, skipped"
  if [ "$WITH_AGENT_SKILLS" = 1 ]; then
    bash "$SCRIPT_DIR/install-opencode.sh" --only-agent || record_failure "$?"
  fi
fi

# ── Native Antigravity plugin (.antigravity-plugin/plugin.json + root hooks.json) ────
if command -v agy >/dev/null 2>&1; then
  note "[Antigravity] Install the native plugin"
  bash "$SCRIPT_DIR/install-antigravity.sh" || record_failure "$?"
else
  echo "[Antigravity] agy CLI not found, skipped"
fi

warn_legacy_links

if [ "$INSTALL_STATUS" -ne 0 ]; then
  echo "Part of the install failed; the parts that finished were not rolled back. Read the errors above, then try again." >&2
  exit "$INSTALL_STATUS"
fi
note "Done. Restart the clients you use (Claude Code, Codex, OpenCode, Antigravity, Tabnine, Pi) so the new skills take effect."
