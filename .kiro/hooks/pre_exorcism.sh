#!/usr/bin/env bash
# Tombstone Pre-Exorcism Hook (Kiro lifecycle hook)
# Verifies the baseline test suite is green BEFORE any code is touched.
#
# Usage:  pre_exorcism.sh <target-dir>
# Env:    TOMBSTONE_PYTHON  python interpreter used to run pytest (default: python3)
# Exit:   0 = baseline healthy (or nothing to verify), 1 = baseline already failing

set -u
TARGET="${1:-.}"
PY="${TOMBSTONE_PYTHON:-python3}"

echo "[Hook] Pre-exorcism rites on: $TARGET"

if git -C "$TARGET" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    if git -C "$TARGET" diff-index --quiet HEAD -- 2>/dev/null; then
        echo "[Hook] Git tree is clean."
    else
        echo "[Hook] Uncommitted changes present; file snapshots will protect them."
    fi
else
    echo "[Hook] Not a git repository; file snapshots only."
fi

if ! "$PY" -c "import pytest" >/dev/null 2>&1; then
    echo "[Hook] pytest is not available; baseline verification skipped."
    exit 0
fi

OUT="$("$PY" -m pytest "$TARGET" -q --tb=short -p no:cacheprovider -c /dev/null --rootdir "$TARGET" 2>&1)"
RC=$?
echo "$OUT" | tail -n 15

case $RC in
    0) echo "[Hook] Baseline tests passed. The sanctuary is secure."; exit 0 ;;
    5) echo "[Hook] WARNING: no tests found. There is nothing to verify against."; exit 0 ;;
    *) echo "[Hook] FATAL: baseline tests already fail. Exorcism cannot safely proceed."; exit 1 ;;
esac
