#!/usr/bin/env bash
# Install or refresh the skills, commands and local plugin that OpenCode uses.
# By default it installs into the global native OpenCode path and also keeps the ~/.agents/skills compatibility path; --project syncs into .opencode/ of the current project.

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd -P)"
OPENCODE_PLUGIN_DIR="$HOME/.config/opencode/plugins"
OPENCODE_DATA_DIR="$HOME/.config/opencode/ccl-skills"
OPENCODE_SKILLS_DIR="$HOME/.config/opencode/skills"
OPENCODE_COMMANDS_DIR="$HOME/.config/opencode/commands"
AGENT_SKILLS_DIR="$HOME/.agents/skills"
OPENCODE_PLUGIN_SRC="$REPO_ROOT/packages/opencode-plugin/ccl-skills.ts"
OPENCODE_PLUGIN_DST="$OPENCODE_PLUGIN_DIR/ccl-skills.ts"
# Source path is the repo's agent-context asset; the installed artifact name
# stays bootstrap.md (uninstall manifests and the plugin runtime key on it).
OPENCODE_BOOTSTRAP_SRC="$REPO_ROOT/agent-context/session-start.md"
OPENCODE_BOOTSTRAP_DST="$OPENCODE_DATA_DIR/bootstrap.md"
OPENCODE_POLICY_SRC="$REPO_ROOT/agent-context/session-policy.md"
OPENCODE_RUNTIME_DIR="$OPENCODE_DATA_DIR/runtime"
OPENCODE_MANIFEST_NAME="install-manifest.json"
PROJECT_MODE=0
SKIP_AGENT_SKILLS=0
ONLY_AGENT_SKILLS=0

for arg in "$@"; do
  case "$arg" in
    --project) PROJECT_MODE=1 ;;
    --no-agent) SKIP_AGENT_SKILLS=1 ;;
    --only-agent) ONLY_AGENT_SKILLS=1 ;;
    -h|--help)
      cat <<'EOF'
Usage: bash scripts/install-opencode.sh [--project] [--no-agent] | --only-agent

Default:
  - sync skills to ~/.agents/skills for cross-tool compatibility
  - sync skills to ~/.config/opencode/skills for OpenCode native global discovery
  - install ~/.config/opencode/plugins/ccl-skills.ts
  - install ~/.config/opencode/ccl-skills/bootstrap.md
  - install ~/.config/opencode/ccl-skills/runtime (host hook runtime)
  - install ~/.config/opencode/commands/ccl-*.md

--project:
  sync skills, plugin, bootstrap, hook runtime, and commands only to .opencode/ in the current repository

--no-agent:
  skip the cross-tool ~/.agents/skills compat sync; install skills only to the
  OpenCode native config (~/.config/opencode/skills). No effect with --project
  (that mode never touches ~/.agents/skills).

--only-agent:
  sync only ~/.agents/skills for cross-tool compatibility, without OpenCode assets.
  Cannot be combined with --project or --no-agent.
EOF
      exit 0
      ;;
    *) echo "Unknown option: $arg"; exit 2 ;;
  esac
done

if [ "$ONLY_AGENT_SKILLS" = 1 ] && { [ "$PROJECT_MODE" = 1 ] || [ "$SKIP_AGENT_SKILLS" = 1 ]; }; then
  echo "--only-agent cannot be combined with --project or --no-agent" >&2
  exit 2
fi

note() { printf '\n\033[1m%s\033[0m\n' "$*"; }

# Keep the first replaced directory outside the skill scan root while an
# installation is pending. Retries retain it; only complete installs rotate
# the pending set into the latest directory-level recovery copy.
BACKUP_STAMP="$(date -u +%Y%m%dT%H%M%SZ)-$$" || exit "$?"
BACKUP_ROOTS=()

preserve_replaced_dir() {
  local dst="$1" backup_dir="$2" saved retry
  saved="$backup_dir/$(basename "$dst")"

  [ ! -L "$backup_dir" ] || return 1
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    mkdir -p "$backup_dir" || return "$?"
    if [ -e "$saved" ] || [ -L "$saved" ]; then
      retry="$saved.retry.$BACKUP_STAMP"
      [ ! -e "$retry" ] && [ ! -L "$retry" ] || return 1
      mv "$dst" "$retry" || return "$?"
    else
      mv "$dst" "$saved" || return "$?"
    fi
  fi
}

copy_dir_replace() {
  local src="$1" dst="$2" backup_dir="$3"

  preserve_replaced_dir "$dst" "$backup_dir" || return "$?"
  mkdir -p "$(dirname "$dst")" || return "$?"
  cp -R "$src" "$dst"
}

finish_backups() {
  local root pending previous
  for root in "${BACKUP_ROOTS[@]}"; do
    pending="$root/.pending"
    [ ! -L "$pending" ] || return 1
    [ -d "$pending" ] || continue
    [ ! -e "$root/$BACKUP_STAMP" ] && [ ! -L "$root/$BACKUP_STAMP" ] || return 1
    mv "$pending" "$root/$BACKUP_STAMP" || return 1
    for previous in "$root"/*; do
      [ "$previous" != "$root/$BACKUP_STAMP" ] || continue
      [[ "${previous##*/}" =~ ^[0-9]{8}T[0-9]{6}Z(-[0-9]+)?$ ]] || continue
      [ -d "$previous" ] && [ ! -L "$previous" ] || continue
      rm -rf -- "$previous" || return 1
    done
    echo "  ⓘ Recovery copies kept in $root/$BACKUP_STAMP"
  done
}

# Skills this package used to ship under another name. Each row is
# "<retired name>|<file only the shipped skill carried>|<replacement>|<proof>".
# A directory is moved out of the skill scan root only when its frontmatter name
# and the marker file match, and, for proof "history", only when its SKILL.md is
# byte-identical to a version this repository once shipped. A personal skill
# that happens to share the name and the marker file is therefore kept. Without
# a git checkout to compare against, a "history" row cannot be proven and the
# directory is kept with a warning.
RETIRED_SKILLS=(
  "claude-code-review|scripts/claude_review.sh|code-review|marker"
  "go-microservice-architecture|references/architecture-playbook.md|software-architecture|history"
  "python-service-architecture|references/architecture-playbook.md|software-architecture|history"
)

# True when FILE's bytes equal some version of skills/<name>/SKILL.md in this
# repository's history.
shipped_skill_md() { # <name> <file>
  local blob
  git -C "$REPO_ROOT" rev-parse --git-dir >/dev/null 2>&1 || return 1
  blob="$(git -C "$REPO_ROOT" hash-object --no-filters -- "$2" 2>/dev/null)" || return 1
  [ -n "$blob" ] || return 1
  # Raw diff lines carry both blob ids as space-delimited fields.
  git -C "$REPO_ROOT" log --all --format= --raw --no-abbrev -- "skills/$1/SKILL.md" 2>/dev/null \
    | grep -F -- " $blob " >/dev/null
}

# The name a SKILL.md declares in its frontmatter: the first `name:` line between
# the opening `---` and the closing one. A body line that merely looks like
# frontmatter does not count.
# Pure bash: the installer runs with a small fixed set of external commands
# (scripts/test_install_status.py pins it), and awk is not among them.
frontmatter_name() {
  local line first=1
  while IFS= read -r line || [ -n "$line" ]; do
    if [ "$first" = 1 ]; then
      first=0
      [ "$line" = "---" ] || return 0
      continue
    fi
    [[ "$line" =~ ^---[[:space:]]*$ ]] && return 0
    if [[ "$line" == name:* ]]; then
      # The first name field decides, even when it is empty.
      line="${line#name:}"
      line="${line#"${line%%[![:space:]]*}"}"
      line="${line%"${line##*[![:space:]]}"}"
      printf '%s\n' "$line"
      return 0
    fi
  done <"$1"
}

# Returns 0 when at least one retired skill was moved out, 1 when none was, and 2
# when a move failed. Every row is attempted: one unrecognised directory must not
# leave a later retired skill installed beside its replacement.
migrate_retired_skills() {
  local dst_root="$1"
  local backup_root backup_dir row name marker replacement legacy_dir moved=1

  backup_root="$(dirname "$dst_root")/.ccl-skills-backup/$(basename "$dst_root")"
  BACKUP_ROOTS+=("$backup_root")
  backup_dir="$backup_root/.pending"
  for row in "${RETIRED_SKILLS[@]}"; do
    IFS='|' read -r name marker replacement proof <<<"$row"
    legacy_dir="$dst_root/$name"
    [ -d "$legacy_dir" ] || continue
    if [ -f "$legacy_dir/SKILL.md" ] \
      && [ "$(frontmatter_name "$legacy_dir/SKILL.md")" = "$name" ] \
      && [ -f "$legacy_dir/$marker" ] \
      && { [ "$proof" = marker ] || shipped_skill_md "$name" "$legacy_dir/SKILL.md"; }; then
      preserve_replaced_dir "$legacy_dir" "$backup_dir" || return 2
      echo "  ⓘ The old ${name} was moved out of the skill scan directory; ${replacement} replaces it"
      moved=0
    else
      echo "  ⚠ Kept an unrecognized directory with the same name: ${legacy_dir} (it does not have the structure of an old CCL skill, so it was not migrated)"
    fi
  done
  return "$moved"
}

sync_skill_set() {
  local dst_root="$1"
  local backup_root backup_dir migration_rc replaced_any=0

  mkdir -p "$dst_root" || return "$?"
  # e.g. ~/.config/opencode/skills -> ~/.config/opencode/.ccl-skills-backup/skills
  backup_root="$(dirname "$dst_root")/.ccl-skills-backup/$(basename "$dst_root")"
  backup_dir="$backup_root/.pending"
  BACKUP_ROOTS+=("$backup_root")
  if migrate_retired_skills "$dst_root"; then
    replaced_any=1
  else
    migration_rc=$?
    [ "$migration_rc" -eq 1 ] || return "$migration_rc"
  fi
  for src in "$REPO_ROOT"/skills/*; do
    [ -d "$src" ] || continue
    [ -e "$dst_root/$(basename "$src")" ] && replaced_any=1
    copy_dir_replace "$src" "$dst_root/$(basename "$src")" "$backup_dir" || return "$?"
  done
  if [ "$replaced_any" = 1 ]; then
    echo "  ⓘ Keeping a copy of the original directory until the install finishes: ${backup_dir}"
  fi
}

sync_commands() {
  local dst_root="$1"

  mkdir -p "$dst_root" || return "$?"
  cp "$REPO_ROOT"/packages/opencode-plugin/commands/ccl-*.md "$dst_root"/
}

sync_runtime() {
  local data_dir="$1"
  local runtime="$data_dir/runtime"
  local backup="$data_dir/.runtime-backup/.pending"
  local stage src

  BACKUP_ROOTS+=("$data_dir/.runtime-backup")
  mkdir -p "$data_dir" || return 1
  stage=$(mktemp -d "$data_dir/.runtime-stage.XXXXXX") || return 1
  case "$stage" in "$data_dir"/.runtime-stage.*) ;; *) return 1 ;; esac
  mkdir -p "$stage/hooks" "$stage/scripts/owner-dispatch" "$stage/agent-context" || { rm -rf -- "$stage"; return 1; }
  cp "$REPO_ROOT/hooks/hooks.json" "$REPO_ROOT/hooks/host-input.py" \
    "$REPO_ROOT/hooks/host_input_paths.py" "$REPO_ROOT/hooks/host_input_prose.py" \
    "$REPO_ROOT/hooks/host_input_records.py" \
    "$REPO_ROOT/hooks/skill-loading.py" "$REPO_ROOT/hooks/hazard_cards.py" \
    "$REPO_ROOT/hooks/merge-guard-grant.py" \
    "$stage/hooks/" || { rm -rf -- "$stage"; return 1; }
  for src in "$REPO_ROOT"/hooks/*.sh; do
    case "$(basename "$src")" in test_*) continue ;; esac
    cp "$src" "$stage/hooks/" || { rm -rf -- "$stage"; return 1; }
  done
  cp "$REPO_ROOT/scripts/owner-dispatch/owner-dispatch.sh" "$stage/scripts/owner-dispatch/" || { rm -rf -- "$stage"; return 1; }
  cp "$REPO_ROOT/agent-context/session-start.md" "$OPENCODE_POLICY_SRC" "$REPO_ROOT/agent-context/stop-recheck.md" "$REPO_ROOT/agent-context/subagent-start.md" "$stage/agent-context/" || { rm -rf -- "$stage"; return 1; }

  mkdir -p "$runtime" || { rm -rf -- "$stage"; return 1; }
  copy_dir_replace "$stage/hooks" "$runtime/hooks" "$backup" || { rm -rf -- "$stage"; return 1; }
  mkdir -p "$runtime/scripts" || { rm -rf -- "$stage"; return 1; }
  copy_dir_replace "$stage/scripts/owner-dispatch" "$runtime/scripts/owner-dispatch" "$backup" || { rm -rf -- "$stage"; return 1; }
  copy_dir_replace "$stage/agent-context" "$runtime/agent-context" "$backup" || { rm -rf -- "$stage"; return 1; }
  rm -rf -- "$stage" || return 1
}

source_commit() {
  git -C "$REPO_ROOT" rev-parse HEAD 2>/dev/null || printf 'unknown'
}

write_manifest() {
  local data_dir="$1"
  local mode="$2"
  local manifest="$data_dir/$OPENCODE_MANIFEST_NAME"
  local temporary installed_at

  mkdir -p "$data_dir" || return "$?"
  installed_at="$(date -u +%Y-%m-%dT%H:%M:%SZ)" || return "$?"
  temporary="$(mktemp "$manifest.XXXXXX")" || return "$?"
  if ! cat > "$temporary" <<EOF
{
  "installed_at": "$installed_at",
  "source_commit": "$(source_commit)",
  "install_mode": "$mode",
  "installer": "scripts/install-opencode.sh"
}
EOF
  then
    rm -f "$temporary"
    return 1
  fi
  mv "$temporary" "$manifest" || { rm -f "$temporary"; return 1; }
}

install_opencode_assets() {
  local base="$1"
  local data_dir="$2"

  sync_skill_set "$base/skills" || return "$?"
  sync_commands "$base/commands" || return "$?"
  mkdir -p "$base/plugins" "$data_dir" || return "$?"
  cp "$OPENCODE_PLUGIN_SRC" "$base/plugins/ccl-skills.ts" || return "$?"
  cp "$OPENCODE_BOOTSTRAP_SRC" "$data_dir/bootstrap.md" || return "$?"
  cp "$OPENCODE_POLICY_SRC" "$data_dir/session-policy.md" || return "$?"
  sync_runtime "$data_dir" || return 1
  write_manifest "$data_dir" "project"
}

# The plugin file serves OpenCode 1.4+ (default.server) and 2.4+ (default.setup);
# see specs/opencode-2-plugin/plan.md. With no opencode on PATH the files are
# installed for a later one, as before.
if [ "$ONLY_AGENT_SKILLS" = 0 ] && command -v opencode >/dev/null 2>&1; then
  # 1.x prints `1.19.6`, 2.x `opencode v2.4.4`; a prerelease of x.4.0 comes before x.4.0.
  opencode_version=$(opencode --version 2>/dev/null) || opencode_version=""
  if ! [[ $opencode_version =~ ^(opencode[[:space:]]+)?v?([0-9]+)\.([0-9]+)\.([0-9]+)(-[0-9A-Za-z.-]+)?$ ]] \
    || { [ "${BASH_REMATCH[2]}" != 1 ] && [ "${BASH_REMATCH[2]}" != 2 ]; } \
    || [ "${BASH_REMATCH[3]}" -lt 4 ] \
    || { [ "${BASH_REMATCH[3]}" = 4 ] && [ "${BASH_REMATCH[4]}" = 0 ] && [ -n "${BASH_REMATCH[5]}" ]; }; then
    echo "OpenCode ${opencode_version:-(version unknown)} is not supported; ccl-skills supports OpenCode 1.4 or later 1.x, and 2.4 or later 2.x" >&2
    exit 1
  fi
fi

if [ "$ONLY_AGENT_SKILLS" = 1 ]; then
  note "[Agent Skills] Install or refresh the compatibility path"
  sync_skill_set "$AGENT_SKILLS_DIR" || exit "$?"
  finish_backups || { echo "The installed files were updated, but tidying the backups failed; keep the recovery copies" >&2; exit 1; }
  echo "  ✔ Shared Agent Skills compatibility path synced: $AGENT_SKILLS_DIR"
  exit 0
fi

if [ "$PROJECT_MODE" = 0 ]; then
  note "[OpenCode] Install or refresh the global skills"

  sync_skill_set "$OPENCODE_SKILLS_DIR" || exit "$?"
  echo "  ✔ Native global OpenCode skills synced: $OPENCODE_SKILLS_DIR"

  if [ "$SKIP_AGENT_SKILLS" = 0 ]; then
    sync_skill_set "$AGENT_SKILLS_DIR" || exit "$?"
    echo "  ✔ Shared Agent Skills compatibility path synced: $AGENT_SKILLS_DIR"
  else
    if migrate_retired_skills "$AGENT_SKILLS_DIR"; then
      echo "  ⓘ --no-agent only moved retired skills out; the other compatibility skills were not synced"
    else
      migration_rc=$?
      [ "$migration_rc" -eq 1 ] || exit "$migration_rc"
    fi
    echo "  ⓘ --no-agent: skipped the ~/.agents/skills compatibility sync (${AGENT_SKILLS_DIR})"
  fi
fi

if [ "$PROJECT_MODE" = 0 ]; then
  if [ -f "$OPENCODE_PLUGIN_SRC" ]; then
    mkdir -p "$OPENCODE_PLUGIN_DIR" "$OPENCODE_DATA_DIR" || exit "$?"
    sync_commands "$OPENCODE_COMMANDS_DIR" || exit "$?"
    cp "$OPENCODE_PLUGIN_SRC" "$OPENCODE_PLUGIN_DST" || exit "$?"
    cp "$OPENCODE_BOOTSTRAP_SRC" "$OPENCODE_BOOTSTRAP_DST" || exit "$?"
    cp "$OPENCODE_POLICY_SRC" "$OPENCODE_DATA_DIR/session-policy.md" || exit "$?"
    sync_runtime "$OPENCODE_DATA_DIR" || exit 1
    write_manifest "$OPENCODE_DATA_DIR" "global" || exit "$?"
    echo "  ✔ OpenCode plugin installed: $OPENCODE_PLUGIN_DST"
    echo "  ✔ OpenCode bootstrap installed: $OPENCODE_BOOTSTRAP_DST"
    echo "  ✔ OpenCode hooks runtime installed: $OPENCODE_RUNTIME_DIR"
    echo "  ✔ OpenCode install manifest written: $OPENCODE_DATA_DIR/$OPENCODE_MANIFEST_NAME"
    echo "  ✔ OpenCode commands installed: $OPENCODE_COMMANDS_DIR/ccl-*.md"
    echo "    - Injects agent-context/session-start.md from this repository"
    echo "    - Blocks edit/write/apply_patch in the main checkout (on every branch of a repository marked .worktree-only, and also while parallel worktrees are active)"
  else
    echo "  ⚠ OpenCode plugin source file not found: $OPENCODE_PLUGIN_SRC" >&2
    exit 1
  fi
fi

if [ "$PROJECT_MODE" = 1 ]; then
  note "[OpenCode] Sync the project-level .opencode/"
  install_opencode_assets "$REPO_ROOT/.opencode" "$REPO_ROOT/.opencode/ccl-skills" || exit "$?"
  echo "  ✔ Project-level skills, commands and plugin synced to: $REPO_ROOT/.opencode"
fi

finish_backups || { echo "The installed files were updated, but tidying the backups failed; keep the recovery copies" >&2; exit 1; }
echo "  ⓘ Restart OpenCode or open a new session for this to take effect"
