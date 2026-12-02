"""Epitaph generator: gothic humor for every buried artifact (Floor Mesters protocol)."""

from __future__ import annotations

import random

from tombstone.models import Candidate, Kind

_FUNCTION = [
    "Here lies {name}, born during a midnight panic sprint and uncalled for {days} days. May the Garbage Collector grant you eternal peace.",
    "R.I.P. {name}. Conceived in hope, orphaned by refactoring. {lines} lines of cognitive overhead die with you.",
    "In solemn memory of {name}. You survived 12 merges and 4 tech leads, yet did nothing of consequence for {days} days.",
    "Here rests {name}. Silent as the crypt, uncalled by mortals, now freed from the burden of being maintained.",
]
_CLASS = [
    "Here lies {name}, a class of {lines} lines that was instantiated by no one. Its methods never got to say goodbye.",
    "R.I.P. {name}. A noble abstraction, abandoned {days} days ago. The inheritance tree weeps.",
]
_IMPORT = [
    "Here lies `{name}`, imported with great ambition and never used once. The namespace is lighter without you.",
    "R.I.P. {name}. You were loaded on every start and did nothing. Rest now, unused bytes.",
]
_ZOMBIE = [
    "Zombie package {name}. Lurked in the manifest without a single import for {days} days. Exorcised to lighten the deployment crypt.",
    "Rest in purgatory, {name}. You collected CVE audits for years without serving one request.",
]
_BY_KIND = {
    Kind.FUNCTION: _FUNCTION,
    Kind.METHOD: _FUNCTION,
    Kind.CLASS: _CLASS,
    Kind.IMPORT: _IMPORT,
    Kind.DEPENDENCY: _ZOMBIE,
}


def generate_epitaph(candidate: Candidate) -> str:
    """Deterministic per candidate, so the TUI and the cemetery show the same words."""
    rng = random.Random(candidate.name)
    template = rng.choice(_BY_KIND[candidate.kind])
    return template.format(
        name=candidate.name,
        lines=candidate.lines_count,
        days=rng.randrange(200, 900),
    )
