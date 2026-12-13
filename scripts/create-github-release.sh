#!/usr/bin/env bash
# Create the GitHub Release for a published ccl-skills npm tag.
#
# Usage: scripts/create-github-release.sh <notes|publish> <tag>
#
#   notes    Print the release notes path for <tag> and exit. The notes are
#            read from the HEAD commit, not the working tree: HEAD must hold
#            exactly one specs/<round>/release-notes-<version>.md, as a regular
#            file that is non-empty, valid UTF-8 and within GitHub's release
#            body limit.
#   publish  Same check, then create the release with gh: title
#            "@ccoalm/ccl-skills <version>", body from those committed bytes,
#            --verify-tag. The remote tag must point at HEAD, so the notes and
#            the release come from the commit that was published. A published
#            release that already exists is left alone and the script exits 0,
#            so a re-run is safe.
#
# Run from a checkout of the commit the tag was published from. `publish`
# needs gh authenticated through GH_TOKEN and GH_REPO=<owner>/<repo>.
set -euo pipefail
# Byte-wise matching, so a path that is not valid UTF-8 cannot fall out of the
# notes match in a UTF-8 locale; and only real objects, never local
# replacement refs, supply the committed notes.
export LC_ALL=C GIT_NO_REPLACE_OBJECTS=1

# GitHub rejects a release body longer than 125,000 characters.
readonly MAX_NOTES_CHARS=125000

die() {
  printf 'create-github-release: %s\n' "$*" >&2
  exit 1
}

[[ $# -eq 2 ]] || die "usage: $0 <notes|publish> <tag>"
mode=$1
tag=$2
case "$mode" in
  notes | publish) ;;
  *) die "unknown mode '$mode' (expected notes or publish)" ;;
esac

semver='(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)'
[[ $tag =~ ^ccl-skills-v($semver)$ ]] ||
  die "tag '$tag' is not ccl-skills-v<MAJOR.MINOR.PATCH>"
version=${BASH_REMATCH[1]}

head_sha=$(git rev-parse --verify --quiet 'HEAD^{commit}') ||
  die "not inside a git checkout with a HEAD commit"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# List the commit's tree, not the working tree: a sparse or edited checkout
# must not change which notes are found or what they say.
notes_re="^specs/[^/]+/release-notes-${version//./\\.}\\.md\$"
matches=()
git ls-tree -r -z --full-tree --name-only "$head_sha" -- specs/ >"$work/tree" ||
  die "could not list specs/ at $head_sha"
while IFS= read -r -d '' path; do
  [[ $path =~ $notes_re ]] && matches+=("$path")
done <"$work/tree"
case ${#matches[@]} in
  0) die "no release notes for $version: expected exactly one specs/<round>/release-notes-$version.md at $head_sha" ;;
  1) notes_path=${matches[0]} ;;
  *) die "several release notes for $version, expected one: ${matches[*]}" ;;
esac
notes_mode=$(git ls-tree --full-tree "$head_sha" -- "$notes_path" | cut -d' ' -f1)
[[ $notes_mode == 100644 || $notes_mode == 100755 ]] ||
  die "release notes $notes_path is not a regular file at $head_sha (mode $notes_mode)"
notes_file="$work/release-notes.md"
git cat-file blob "$head_sha:$notes_path" >"$notes_file"
[[ -s $notes_file ]] || die "release notes $notes_path is empty"
# UTF-32 has four bytes per character, so its size counts characters, and the
# conversion fails on invalid UTF-8.
iconv -f UTF-8 -t UTF-32LE <"$notes_file" >"$work/notes.utf32" 2>/dev/null ||
  die "release notes $notes_path is not valid UTF-8"
notes_chars=$(($(wc -c <"$work/notes.utf32") / 4))
((notes_chars <= MAX_NOTES_CHARS)) ||
  die "release notes $notes_path has $notes_chars characters; GitHub accepts at most $MAX_NOTES_CHARS"

if [[ $mode == notes ]]; then
  printf '%s\n' "$notes_path"
  exit 0
fi

[[ -n ${GH_REPO:-} ]] || die "GH_REPO must name the repository as <owner>/<repo>"

tag_commit() {
  gh api "repos/$GH_REPO/commits/refs/tags/$tag" --jq .sha
}

check_tag() {
  local tag_sha
  tag_sha=$(tag_commit) || die "could not resolve tag $tag in $GH_REPO"
  [[ $tag_sha == "$head_sha" ]] ||
    die "tag $tag points at $tag_sha, not the checked-out commit $head_sha${1:-}"
}

# Prints nothing and returns 0 when the published release exists, returns 1
# when it does not, and exits on any other lookup failure. The REST lookup
# finds published releases only; `gh release view` also looks for drafts and
# reports "release not found" when one lookup fails and the other finds
# nothing, which would turn a failed lookup into a create.
release_exists() {
  local lookup_err
  if lookup_err=$(gh api "repos/$GH_REPO/releases/tags/$tag" --jq .id 2>&1 >/dev/null); then
    return 0
  fi
  [[ $lookup_err == *"(HTTP 404)"* ]] ||
    die "could not check for an existing release $tag: $lookup_err"
  return 1
}

check_tag
if release_exists; then
  printf 'GitHub Release %s already exists; skipping.\n' "$tag"
  exit 0
fi

# A draft for the tag is someone's unfinished release: creating a second one
# beside it, or skipping as if it were published, would both be wrong.
drafts=$(gh api --paginate "repos/$GH_REPO/releases?per_page=100" \
  --jq ".[] | select(.draft and .tag_name == \"$tag\") | .id") ||
  die "could not list releases in $GH_REPO"
[[ -z $drafts ]] ||
  die "a draft release exists for $tag; publish or delete it, then re-run"

# Only the highest version becomes Latest, so a late retry of an older release
# does not take Latest from a newer one.
latest_flag=--latest
if latest_tag=$(gh api "repos/$GH_REPO/releases/latest" --jq .tag_name 2>"$work/latest.err"); then
  latest_version=${latest_tag#ccl-skills-v}
  if [[ $latest_version =~ ^$semver$ ]] &&
    [[ $(printf '%s\n%s\n' "$latest_version" "$version" | sort -V | tail -n 1) != "$version" ]]; then
    latest_flag=--latest=false
  fi
elif ! grep -q '(HTTP 404)' "$work/latest.err"; then
  die "could not read the latest release of $GH_REPO: $(cat "$work/latest.err")"
fi

# Attach the verified files at creation time so immutable releases can seal them.
[[ ${RELEASE_HISTORICAL:-0} == 1 ]] && latest_flag=--latest=false
assets=()
if [[ ${RELEASE_ASSETS:-0} == 1 ]]; then
  assets=(packages/ccl-skills-npm/artifacts/plugins/{antigravity.zip,opencode.zip,marketplace.json,distribution.json})
fi

if ! gh release create "$tag" --verify-tag "$latest_flag" \
  --title "@ccoalm/ccl-skills $version" \
  --notes-file "$notes_file" "${assets[@]}"; then
  # Another run or a maintainer may have created it since the lookup.
  if release_exists; then
    check_tag
    printf 'GitHub Release %s was created concurrently; skipping.\n' "$tag"
    exit 0
  fi
  die "gh release create failed for $tag"
fi
# --verify-tag only checks that the tag exists; fail loudly if it moved
# while the release was being created.
check_tag "; the release was created and must be checked by hand"
printf 'Created GitHub Release %s from %s.\n' "$tag" "$notes_path"
