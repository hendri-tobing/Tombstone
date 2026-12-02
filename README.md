# Tombstone: the Dead Code & Ghost Dependency Exorcist

*"Scare me, then make it easy."* Tombstone finds dead code, then buries it only when your tests prove the build survives.

Every mature codebase is haunted by functions nobody calls and packages nobody imports. Developers leave them alone because something might break. Tombstone removes that fear. It scans, shows you the damage in a gothic terminal UI, removes what is provably dead, and restores anything the test suite needs.

## What it finds

| Spirit | Example |
| :--- | :--- |
| Dead functions, classes, methods | unreachable from module code, tests, `__all__` and entry points |
| Ghost imports | `import zlib` that nothing uses |
| Zombie packages | `requirements.txt` and `package.json` entries that are never imported |
| Restless spirits | looks dead, but a `globals()`/`getattr()` lookup, a string registry or a decorator may still reach it. These are never removed automatically |

Analysis is by reachability, not name counting: two functions with the same name in different modules are told apart, callbacks passed as values stay alive, and dead chains (`a` calls `b` calls `a`) are found.

## Quickstart

```bash
pip install -e .            # Python 3.9+

tombstone scan samples/haunted_repo           # the scare
tombstone ui samples/haunted_repo             # interactive crypt (Space, E, V, A, R, Q)
tombstone exorcise samples/haunted_repo -y    # the relief
tombstone cemetery samples/haunted_repo       # epitaphs of the departed
```

Or run the whole story on a throwaway copy of the sample (the sample itself is never modified):

```bash
scripts/demo.sh
```

### Commands

| Command | Purpose |
| :--- | :--- |
| `tombstone scan [PATH] [--fail-on-safe]` | List ghosts, zombies and restless spirits. `--fail-on-safe` exits 1 for CI. |
| `tombstone exorcise [PATH] [-y] [--force] [--dry-run]` | Bury what is safe. `--dry-run` prints diffs and touches nothing. `--force` also attempts restless spirits; the tests still guard the build. |
| `tombstone cemetery [PATH]` | Show everything buried so far. |
| `tombstone ui [PATH] [--force]` | Interactive TUI. |

### TUI keys

`Space` toggle, `A` select all safe, `V` view epitaph, `E` exorcise selected (opens the live ritual log), `R` rescan, `Q` flee.

## How Kiro is used (and what runs at runtime)

Be precise about the split:

| Artifact | Role | Runs at runtime? |
| :--- | :--- | :--- |
| `.kiro/specs/dead_code_exorcism.md` | The design contract, written and iterated in Kiro. It defines the risk matrix, protocol and acceptance criteria. `tests/` encode those criteria (for example the sample must yield exactly 4 ghost imports, 5 dead symbols, 2 restless spirits, 2 zombie packages). | No. The engine is deterministic Python (`ast`) that implements the spec. |
| `.kiro/steering/safety_and_exorcism.md` | The rules and persona that governed Kiro while it built this project (zero regression, scope discipline, epitaph style). | No. The same rules are enforced in code (restless spirits are refused without `--force`). |
| `.kiro/hooks/pre_exorcism.sh`, `post_exorcism.sh` | Safety gates. The engine calls them before and after every exorcism. They are plain shell scripts, not Kiro IDE agent hooks. | **Yes.** A red post hook triggers auto-resurrection. |
| `.kiro/cemetery/` | graveyard.json, resurrections.log and file snapshots written by every run. | **Yes** (written). |

There is no LLM in the removal path. That is deliberate: a safety tool must be deterministic and testable.

```
.kiro/
├── specs/dead_code_exorcism.md
├── steering/safety_and_exorcism.md
├── hooks/{pre,post}_exorcism.sh
└── cemetery/
```

The ritual, as implemented in `src/tombstone/exorcist.py`:

1. **Steering gate**: restless spirits are refused unless you select them and pass `--force`.
2. **Pre hook** runs once. Red baseline means zero files modified.
3. **Snapshot** of every file to be changed, plus the branch `tombstone/shadow-backup` in git repos.
4. **Surgery** in one batch (decorators, comments and blank lines handled; JSON stays valid; every Python file must still parse).
5. **Post hook** runs once.
6. **Green**: epitaphs are written to the graveyard. **Red**: everything is restored, then bisected file by file and candidate by candidate. Safe parts stay buried, the culprit is resurrected and logged.

## Security note

`tombstone scan` only parses files; it never imports or runs the code it scans.
`tombstone exorcise` and the TUI's `E` key **run the target repository's test suite** (through the hooks), which means running that repository's code. Only exorcise repositories you trust.

## CI

- **Guard your own project:** copy `docs/examples/tombstone-scan.yml` to `.github/workflows/` in that project. It runs `tombstone scan . --fail-on-safe` on pull requests, so new dead code is caught before it settles in. Tombstone is not on PyPI yet, so the example installs it from its git URL (edit the placeholder).
- **This repository** runs only its own test suite (`.github/workflows/ci.yml`). It does not scan itself with `--fail-on-safe`, because `samples/` and `App-old/` contain dead code on purpose.

## Layout

```
src/tombstone/
  scanner/{pyscan,risk,deps,files}.py   analysis
  surgery.py  snapshot.py  exorcist.py  removal, safety net, orchestration
  epitaph.py  cemetery.py               the mischief and the record
  cli.py  ui/{app,screens,graveyard_view,theme}.py
samples/haunted_repo/                   a deliberately haunted project
tests/                                  scanner, surgery, exorcist, CLI and TUI tests
App-old/                                archived first prototype
docs/examples/tombstone-scan.yml        CI workflow to copy into other projects
```

## Development

```bash
python -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python -m pytest
```

## Limits

- Only Python source is analysed for dead code. JavaScript is checked for unused `dependencies` only; `devDependencies` and packages used from scripts or config files are not examined.
- Methods are matched by attribute name project-wide. This is conservative: it can keep dead methods alive, but should not mark live ones dead.
- Safety is only as strong as your tests. With no tests, Tombstone only checks that files still parse and says so.

## License

MIT. See `LICENSE`.
