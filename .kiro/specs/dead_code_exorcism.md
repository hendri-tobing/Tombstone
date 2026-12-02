# Kiro Spec: Autonomous Dead Code & Ghost Dependency Exorcism

Version: 2.0.0
Target: Python source (AST), `requirements*.txt`, JavaScript/TypeScript `package.json`
Implemented by: `src/tombstone/` (scanner, surgery, exorcist). Verified by: `tests/`.

## 1. Objective

Detect, assess, remove and, when necessary, resurrect dead code and zombie dependencies
without ever leaving the repository in a worse state than it was found.

**Invariant:** after an exorcism the project's own test suite is exactly as green as it
was before. Anything that cannot be proven safe by that suite is put back.

## 2. Definitions

| Term | Meaning |
| :--- | :--- |
| Ghost | A top-level function, class or method that is unreachable from any root. |
| Ghost import | A module-level import never used in its module. |
| Zombie package | A `requirements*.txt` or `package.json` `dependencies` entry never imported. |
| Restless spirit | A candidate that *might* be alive through runtime lookup. Never removed automatically. |
| Roots | Module-level code of every module, every definition in test files, `__all__` names, packaging entry points (`module:func`). |

## 3. Detection Rules (scanner)

1. **Reachability, not name counting.** Build a per-module symbol table and a reference
   graph. Imports are resolved to the module that defines the symbol (including
   re-exports and relative imports), so two functions with the same name in different
   modules are never confused. A candidate is dead when no root reaches it. A dead
   chain (`a -> b -> a`) and self recursion do not keep each other alive.
2. **References include values**, not only calls: callbacks, decorators, default
   arguments, base classes, `module.attr` chains.
3. **Methods** are matched by attribute name project-wide (conservative).
   Dunder methods of reachable classes are reachable.
4. **Ghost imports:** module-level only, skipping `__init__.py`, `__future__`, `*`,
   `noqa`, `# tombstone: keep`, names in `__all__`, names in string annotations.
5. **Zombie packages:** requirement names map to import names (installed metadata,
   aliases, normalization). Tooling packages (pytest, black, ...) are exempt. JS imports
   are found with `require()`, `import ... from`, `import()` and side-effect `import`.
   Only `dependencies` is checked.

## 4. Blast Radius & Dynamic Reflection Risk Matrix

`BlastRadiusScore` (0.0-1.0): SAFE = 0.0 (+0.05 per dead caller), ZOMBIE = 0.1, ELEVATED = 0.7.
`SafetyRating = (1 - BlastRadiusScore)`.

A dead candidate becomes **ELEVATED (restless)** when any of these holds:

| Signal | Rationale |
| :--- | :--- |
| Its name appears as a string literal elsewhere in non-test code | registry, config, routing table |
| `globals()` / `locals()` is indexed with a key whose literal prefix or suffix matches the name | f-string / `+` / `%` / `.format` keys are analysed generically |
| `globals()` / `locals()` / `eval` / `exec` is used with a fully computed key in the same module | any name in that module could be reached |
| `getattr`/`setattr`/`hasattr` key literal fragments match the name | attribute lookup by name |
| Opaque `getattr` and the candidate is a method | any method could be reached |
| Decorated with something other than a known harmless decorator | framework registration |
| Method of a class with base classes | may override an inherited interface |
| Class with a custom metaclass | registry side effects |

No project-specific names are hardcoded. A symbol only reachable through a restless
spirit is **not** reported as dead (removing it could break the spirit).

## 5. Exorcism Protocol (exorcist)

1. **Steering gate.** ELEVATED candidates are refused unless `--force`
   (see `.kiro/steering/safety_and_exorcism.md`).
2. **Pre-flight hook** `.kiro/hooks/pre_exorcism.sh` runs once per batch. If the baseline
   suite is red, ABORT without touching a file.
3. **Safety net.** Copy every file that will change to `.kiro/cemetery/snapshots/<ts>/`.
   In a git repository also create the branch `tombstone/shadow-backup` at HEAD
   (no checkout, the working tree is untouched).
4. **Surgery** (one batch): remove nodes including decorators, adjacent comments and
   seam blank lines; rewrite partial imports; drop dependency lines (JSON stays valid).
   Every edited Python file must still parse. A file whose edit cannot be built is skipped.
5. **Post-flight hook** `.kiro/hooks/post_exorcism.sh` runs once per batch.
6. **Green:** record epitaphs in `.kiro/cemetery/graveyard.json`.
7. **Red: AUTO-RESURRECT.** Restore every file from the snapshot, then bisect: re-apply
   file by file, and inside a failing file candidate by candidate, running the post hook
   each time. Safe parts stay buried; culprits are restored and logged to
   `.kiro/cemetery/resurrections.log`. Message: *"The ghost fought back!"*
8. Any unexpected exception restores the snapshot.

## 6. Hook Contract

| Hook | Args | Env | Exit |
| :--- | :--- | :--- | :--- |
| `pre_exorcism.sh` | target dir | `TOMBSTONE_PYTHON` | 0 healthy or nothing to verify, 1 baseline red |
| `post_exorcism.sh` | target dir | `TOMBSTONE_PYTHON` | 0 no regression, 2 regression |

## 7. Acceptance Criteria

- Scanning `samples/haunted_repo` reports 4 ghost imports, 5 dead symbols, 2 restless
  spirits, 2 zombie packages (one Python, one JS) and no live code.
- `tombstone exorcise samples/haunted_repo --yes` buries the 11 safe items, refuses the
  2 restless ones, and the sample tests stay green.
- `--force` on the dynamic worker triggers an auto-resurrection and a green suite.
- Red baseline: zero files modified.
- `--dry-run`: zero files modified, no `.kiro/cemetery` created.
