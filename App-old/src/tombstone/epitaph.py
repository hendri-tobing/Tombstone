"""
Epitaph Generator for Dead Code & Ghost Dependencies.
Infuses mischief and gothic humor into the code review experience (Floor Mesters Protocol).
"""

import random

EPITAPH_TEMPLATES = [
    "Here lies {name} — born during a midnight panic sprint, abandoned for {days} days. May the Garbage Collector grant you eternal peace.",
    "R.I.P. {name}. Conceived in hope, orphaned by refactoring, buried by Tombstone. Zero callers remain to mourn your passing.",
    "In solemn memory of {name}. Devoured {lines} lines of cognitive overhead before the Kiro Exorcist severed your thread.",
    "Rest well, {name}. You survived 12 Git merges and 4 tech leads, yet did nothing of consequence since 2022.",
    "Here rests {name}. Silent as the crypt, uncalled by mortals, now freed from the burdens of memory allocation."
]

ZOMBIE_DEP_TEMPLATES = [
    "Zombie Package: {name}. Lurked in requirements.txt without a single import. Exorcised to lighten the deployment crypt.",
    "Rest in Purgatory: {name}. Incurred CVE audits for 2 years without serving a single request."
]


def generate_epitaph(name: str, lines: int = 15, days_estimate: int = 420) -> str:
    """Generate a gothic epitaph for a dead code artifact."""
    template = random.choice(EPITAPH_TEMPLATES)
    return template.format(name=name, lines=lines, days=days_estimate)


def generate_zombie_epitaph(name: str) -> str:
    """Generate an epitaph for a zombie dependency."""
    template = random.choice(ZOMBIE_DEP_TEMPLATES)
    return template.format(name=name)
