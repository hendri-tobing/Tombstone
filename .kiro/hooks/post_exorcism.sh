#!/usr/bin/env bash
# Tombstone Post-Exorcism Hook (Kiro lifecycle hook)
# Re-runs the regression suite after pruning. A non-zero exit triggers Auto-Resurrection.
#
# Usage:  post_exorcism.sh <target-dir>
# Env:    TOMBSTONE_PYTHON  python interpreter used to run pytest (default: python3)
# Exit:   0 = no regression, 2 = regression detected (resurrect!)

set -u
TARGET="${1:-.}"
PY="${TOMBSTONE_PYTHON:-python3}"

echo "[Hook] Post-exorcism rites: running regression suite on $TARGET"

# Cheap syntax gate that never writes bytecode.
"$PY" - "$TARGET" <<'EOF'
import ast, pathlib, sys
skip = {".git", ".venv", "venv", "node_modules", "__pycache__", ".kiro"}
bad = []
for p in pathlib.Path(sys.argv[1]).rglob("*.py"):
    if skip & set(p.parts):
        continue
    try:
        ast.parse(p.read_text(encoding="utf-8"))
    except SyntaxError as e:
        bad.append(f"{p}: {e}")
if bad:
    print("\n".join(bad))
    sys.exit(1)
EOF
if [ $? -ne 0 ]; then
    echo "[Hook] REGRESSION: a file no longer parses."
    exit 2
fi

if ! "$PY" -c "import pytest" >/dev/null 2>&1; then
    echo "[Hook] pytest is not available; only the syntax check ran."
    exit 0
fi

OUT="$("$PY" -m pytest "$TARGET" -q --tb=short -p no:cacheprovider -c /dev/null --rootdir "$TARGET" 2>&1)"
RC=$?
echo "$OUT" | tail -n 25

case $RC in
    0) echo "[Hook] All tests green. No regression."; exit 0 ;;
    5) echo "[Hook] WARNING: no tests found; only the syntax check ran."; exit 0 ;;
    *) echo "[Hook] REGRESSION DETECTED. Triggering auto-resurrection."; exit 2 ;;
esac
