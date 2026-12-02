# Kiro Spec: Autonomous Dead Code & Ghost Dependency Exorcism
Version: 1.0.0
Author: Tombstone Team
Target System: Python AST / Polyglot Codebases

## 1. Objective
Autonomously detect, analyze, verify, and excise orphaned AST nodes (functions, classes, unreferenced imports) and zombie package dependencies from a codebase without introducing runtime regression or breaking existing test suites.

## 2. Blast Radius & Risk Assessment Matrix
Before removing any candidate node, the Agent must calculate the `BlastRadiusScore` (0.0 to 1.0):
- **Call Graph References (Direct)**: Must be `0`.
- **Dynamic Access Risk**: Scan for `getattr()`, `globals()`, `locals()`, `eval()`, string-based reflection, or `__all__` exports.
  - If dynamic reflection risk is detected: `RiskLevel = ELEVATED`.
  - Action: DO NOT purge automatically unless an explicit mock regression test verifies no dynamic dependency exists.
- **Transitive Dependency Check**: Ensure removing the candidate does not orphan dependent AST children that are still reachable.

## 3. Exorcism Protocol
1. **Pre-Flight Hook Execution**:
   - Invoke `.kiro/hooks/pre_exorcism.sh`.
   - Snapshot git working directory or create temporary shadow branch `tombstone/shadow-backup`.
   - Execute baseline test suite. If baseline fails, ABORT immediately.

2. **Surgical AST Transformation**:
   - Parse target module into Abstract Syntax Tree.
   - Identify precise line boundaries `(lineno, end_lineno)` of the dead node including docstrings and decorators.
   - Cleanly prune the node while preserving surrounding indentation, formatting, and file integrity.

3. **Post-Flight Hook Execution & Regression Verification**:
   - Invoke `.kiro/hooks/post_exorcism.sh`.
   - Run the complete project test suite.
   - If tests FAIL:
     - Trigger **AUTO-RESURRECT**: Revert changes from `tombstone/shadow-backup`.
     - Log failure reason in `.kiro/cemetery/resurrections.log`.
     - Emit warning: "The ghost fought back! Node preserved to prevent build failure."
   - If tests PASS:
     - Generate digital epitaph and record entry into `cemetery/graveyard.json`.
     - Finalize excision commit.
