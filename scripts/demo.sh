#!/usr/bin/env bash
# Tombstone demo: runs the whole ritual on a throwaway copy of the haunted repo,
# so samples/haunted_repo itself is never modified.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
TS="${TOMBSTONE_BIN:-tombstone}"
WORK="$(mktemp -d)/haunted_repo"
cp -R "$HERE/samples/haunted_repo" "$WORK"
find "$WORK" -name __pycache__ -prune -exec rm -rf {} +
# Let the copy use the same Kiro hooks, specs and steering as this repo.
mkdir -p "$WORK/.kiro" && cp -R "$HERE/.kiro/hooks" "$HERE/.kiro/specs" "$HERE/.kiro/steering" "$WORK/.kiro/"

echo "== 1. Scan =="
"$TS" scan "$WORK"
echo "== 2. Exorcise (restless spirits are refused) =="
"$TS" exorcise "$WORK" --yes
echo "== 3. Force a restless spirit: the tests must fight back =="
"$TS" exorcise "$WORK" --yes --force || true
echo "== 4. The cemetery =="
"$TS" cemetery "$WORK"
echo
echo "Try the interactive crypt:  $TS ui \"$WORK\""
