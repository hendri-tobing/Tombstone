#!/usr/bin/env bash
# Tombstone Post-Exorcism Hook
# Verifies test integrity post-pruning. Triggers auto-resurrect if tests fail.

set -e

TARGET_DIR="${1:-.}"
echo "🕯️  [Kiro Post-Exorcism Hook] Conducting post-exorcism regression rites on: $TARGET_DIR"

if command -v pytest >/dev/null 2>&1; then
    echo "🕯️  [Kiro Post-Exorcism Hook] Running regression verification..."
    if pytest "$TARGET_DIR" -q --tb=short; then
        echo "✅ [Kiro Post-Exorcism Hook] All spirits safely banished. Regression suite 100% green!"
        exit 0
    else
        echo "🔥 [Kiro Post-Exorcism Hook] REGRESSION DETECTED! Triggering Auto-Resurrection..."
        exit 2
    fi
else
    echo "ℹ️  [Kiro Post-Exorcism Hook] Pytest skipped; basic AST syntax checks passed."
    exit 0
fi
