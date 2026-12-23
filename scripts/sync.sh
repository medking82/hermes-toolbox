#!/usr/bin/env bash
# Hermes Toolbox sync: test the committed HEAD, push it to GitHub, publish a
# release when VERSION has no tag yet, and install the committed files into
# unmanaged development copies only. Market and Git installs own their pins.
# Runs from .git/hooks/post-commit in the background; log: ~/.hermes/logs/toolbox-sync.log
# Manual: scripts/sync.sh [--no-push] [--no-mac]
# Restarts stay manual: local hermes-restart --gateway; the Mac gateway only after asking.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
GH_REPO=medking82/hermes-toolbox
BRANCH=feature/toolbox-4.0
LOCAL_HOMES=("$HOME/.hermes" "$HOME/.hermes/profiles/athena" "$HOME/.hermes/profiles/themis" "$HOME/.hermes/profiles/hestia" "$HOME/.hermes/profiles/terra")
MAC_HOST=mac
MAC_HOMES=('~/.hermes')
FILES=(__init__.py team.py role_models.py jev_gate.py plugin.yaml README.md desktop/plugin.js)

push=1 mac=1
for a in "$@"; do
  case "$a" in
    --no-push) push=0 ;;
    --no-mac) mac=0 ;;
    *) echo "unknown option: $a" >&2; exit 2 ;;
  esac
done

export PATH="$HOME/.local/bin:$PATH"
cd "$REPO"
log() { printf '%s %s\n' "$(date '+%F %T')" "$*"; }
fail() { log "FAILED: $*"; command -v notify-send >/dev/null && notify-send "Toolbox sync 失败" "$*" || true; exit 1; }
trap 'fail "line $LINENO"' ERR

[ "$(git rev-parse --abbrev-ref HEAD)" = "$BRANCH" ] || { log "not on $BRANCH, skip"; exit 0; }
git diff --quiet HEAD -- "${FILES[@]}" || fail "uncommitted changes in plugin files; commit first"
SHA=$(git rev-parse HEAD)
VERSION=$(sed -n "s/^VERSION = '\(.*\)'/\1/p" __init__.py)
for f in plugin.yaml desktop/plugin.js tests/desktop.unit.mjs; do
  grep -q "$VERSION" "$f" || fail "version $VERSION missing in $f"
done
log "sync $VERSION @ ${SHA:0:7}"

# --- gate: tests on a clean export of HEAD -----------------------------------
PY=""
for c in "$(command -v python3 || true)" "$HOME/.hermes/hermes-agent/.venv/bin/python" "$HOME"/.hermes/installs/*/environments/*/venv/bin/python3; do
  [ -x "$c" ] && PYTHONPATH="$HOME/.hermes/hermes-agent" "$c" -c 'import hermes_cli, httpx' 2>/dev/null && { PY="$c"; break; }
done
[ -n "$PY" ] || fail "no Hermes python found"
NODE=$(command -v node || ls "$HOME"/.hermes/tools/node-*/bin/node 2>/dev/null | tail -1)
W=$(mktemp -d "${TMPDIR:-/tmp}/toolbox-sync.XXXXXX"); trap 'rm -rf "$W"' EXIT
git archive HEAD | tar -x -C "$W"
ln -s "$REPO/node_modules" "$W/node_modules" 2>/dev/null || true
(cd "$W/tests" && PYTHONPATH="$HOME/.hermes/hermes-agent" "$PY" -m unittest test_team test_toolbox 2>&1 | tail -1) | grep -qx OK || fail "python tests"
(cd "$W" && "$NODE" tests/desktop.unit.mjs 2>&1 | tail -1) | grep -q OK || fail "desktop tests"
v=$(hermes plugins validate "$W" 2>&1)
grep -q 'Validation passed' <<<"$v" || fail "plugins validate"
grep -q '⚠' <<<"$v" && fail "plugins validate has ⚠ lines"
log "tests ok ($PY)"

# --- GitHub ------------------------------------------------------------------
if [ $push = 1 ]; then
  git fetch -q origin
  refs=("HEAD:refs/heads/$BRANCH")
  git merge-base --is-ancestor origin/main HEAD && refs+=("HEAD:refs/heads/main") || log "main not fast-forward, branch only"
  git push -q origin "${refs[@]}"
  log "pushed ${refs[*]}"
  tag="v$VERSION"
  if ! git rev-parse -q --verify "refs/tags/$tag" >/dev/null; then
    git tag -a "$tag" -m "Hermes Toolbox $VERSION"
    git push -q origin "$tag"
    R="$W/release"; mkdir -p "$R"
    git archive --format=zip --prefix=hermes-toolbox/ -o "$R/hermes-toolbox-$VERSION.zip" "$tag"
    (cd "$R" && sha256sum "hermes-toolbox-$VERSION.zip" > SHA256SUMS)
    hv=$(cd "$HOME/.hermes/hermes-agent" && git describe --tags --always 2>/dev/null || echo unknown)
    { git log -1 --format=%B "$tag"; echo
      echo "Tested: offline unit tests (Python + desktop), \`hermes plugins validate\` with no warnings, on Hermes $hv / Linux."
      echo "Not covered by this automatic release: live-account probes. The Marketplace listing is updated separately."; } > "$R/notes.md"
    gh release create "$tag" -R "$GH_REPO" --verify-tag --latest --title "Hermes Toolbox $VERSION" \
      --notes-file "$R/notes.md" "$R/hermes-toolbox-$VERSION.zip" "$R/SHA256SUMS" >/dev/null
    log "released $tag"
  elif [ "$(git rev-list -n1 "$tag")" != "$SHA" ]; then
    log "note: $tag already points at $(git rev-list -n1 "$tag" | cut -c1-7); no release for ${SHA:0:7} (bump VERSION to release)"
  fi
fi

# --- install -----------------------------------------------------------------
stamp=$(date +%Y%m%d-%H%M%S)
backup="$HOME/.hermes/backups/hermes-toolbox-$stamp"
for h in "${LOCAL_HOMES[@]}"; do
  d="$h/plugins/hermes-toolbox"
  [ -d "$d" ] || { log "skip $h (no toolbox installed)"; continue; }
  if [ -L "$d" ] || [ -e "$d/.git" ] || [ -e "$d/.hermes-catalog.json" ] || [ -e "$d/.install-metadata.json" ]; then
    log "skip $h (managed install or link)"
    continue
  fi
  mkdir -p "$backup"; cp -a "$d" "$backup/$(basename "$h")"
  rm -rf "$d/__pycache__"
  for f in "${FILES[@]}"; do mkdir -p "$(dirname "$d/$f")"; cp "$W/$f" "$d/$f"; cmp -s "$W/$f" "$d/$f"; done
  log "installed $h"
done

if [ $mac = 1 ]; then
  if ssh -o BatchMode=yes -o ConnectTimeout=5 "$MAC_HOST" true 2>/dev/null; then
    (cd "$W" && shasum -a 256 "${FILES[@]}") > "$W/files.sha"
    for h in "${MAC_HOMES[@]}"; do
      if ! ssh -o BatchMode=yes "$MAC_HOST" "d=$h/plugins/hermes-toolbox; test -d \$d && test ! -L \$d && test ! -e \$d/.git && test ! -e \$d/.hermes-catalog.json && test ! -e \$d/.install-metadata.json"; then
        log "skip mac:$h (unavailable, managed install or link)"
        continue
      fi
      ssh -o BatchMode=yes "$MAC_HOST" "d=$h/plugins/hermes-toolbox; test -d \$d && mkdir -p ~/.hermes/backups/hermes-toolbox-$stamp && cp -a \$d ~/.hermes/backups/hermes-toolbox-$stamp/\$(basename $h) && rm -rf \$d/__pycache__"
      (cd "$W" && tar -c "${FILES[@]}" files.sha) | ssh -o BatchMode=yes "$MAC_HOST" "cd $h/plugins/hermes-toolbox && tar -x && shasum -a 256 -c files.sha >/dev/null && rm files.sha"
      log "installed mac:$h"
    done
  else
    log "mac unreachable, skipped"
  fi
fi

log "done $VERSION @ ${SHA:0:7}. Restart to load (local hermes-restart --gateway; Mac gateway separately)"
