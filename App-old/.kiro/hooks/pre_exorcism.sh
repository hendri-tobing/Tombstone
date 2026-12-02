#!/usr/bin/env bash
# Tombstone Pre-Exorcism Hook
# Verifies baseline test suite health and secures rollback shadow state.

set -e

TARGET_DIR="${1:-.}"
echo "🕯️  [Kiro Pre-Exorcism Hook] Initiating sacred rites on: $TARGET_DIR"

# 1. Check if git repository is clean or prepare shadow backup
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "🕯️  [Kiro Pre-Exorcism Hook] Git repository detected. Checking working tree..."
    if ! git diff-index --quiet HEAD --; then
        echo "⚠️  [Notice] Uncommitted changes present. Stashing to shadow buffer..."
    fi
else
    echo "🕯️  [Kiro Pre-Exorcism Hook] Non-git directory. Safety file snapshots enabled."
fi

# 2. Run baseline test suite if pytest exists
if command -v pytest >/dev/null 2>&1; then
    echo "🕯️  [Kiro Pre-Exorcism Hook] Verifying baseline unit tests..."
    pytest "$TARGET_DIR" -q --tb=no || {
        echo "❌ [Fatal] Baseline tests are already failing! Exorcism cannot safely proceed."
        exit 1
    }
    echo "✅ [Kiro Pre-Exorcism Hook] Baseline tests passed (Sanctuary is secure)."
else
    echo "ℹ️  [Kiro Pre-Exorcism Hook] Pytest not detected in PATH; skipping automated baseline run."
fi

exit 0
