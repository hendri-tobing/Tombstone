"""Shared data models for Tombstone."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import List


class RiskLevel(str, Enum):
    SAFE = "SAFE"
    ELEVATED = "ELEVATED"
    ZOMBIE_DEP = "ZOMBIE_DEP"


class Kind(str, Enum):
    FUNCTION = "function"
    CLASS = "class"
    METHOD = "method"
    IMPORT = "import"
    DEPENDENCY = "dependency"


@dataclass(frozen=True)
class Candidate:
    """A piece of code (or a dependency entry) that looks dead."""

    name: str
    kind: Kind
    file: str
    lineno: int
    end_lineno: int
    risk: RiskLevel
    reason: str
    ecosystem: str = "python"  # "python" | "js"
    detail: str = ""  # human readable statement / version spec
    callers: int = 0  # references coming from other (dead) code

    @property
    def key(self) -> str:
        return f"{self.file}:{self.lineno}:{self.kind.value}:{self.name}"

    @property
    def lines_count(self) -> int:
        return self.end_lineno - self.lineno + 1

    @property
    def label(self) -> str:
        if self.kind is Kind.IMPORT and self.detail:
            return self.detail
        if self.kind is Kind.FUNCTION:
            return f"{self.name}()"
        if self.kind is Kind.METHOD:
            return f"{self.name}()"
        if self.kind is Kind.CLASS:
            return self.name
        return self.name

    @property
    def blast_radius(self) -> float:
        """Blast radius score between 0.0 (harmless) and 1.0 (deadly)."""
        if self.risk is RiskLevel.SAFE:
            return min(0.3, 0.05 * self.callers)
        if self.risk is RiskLevel.ZOMBIE_DEP:
            return 0.1
        return 0.7

    @property
    def safety_rating(self) -> int:
        return round((1.0 - self.blast_radius) * 100)

    def location(self, root: Path | None = None) -> str:
        path = Path(self.file)
        if root is not None:
            try:
                path = path.relative_to(root)
            except ValueError:
                pass
        return f"{path}:{self.lineno}"


@dataclass
class ScanResult:
    root: str
    candidates: List[Candidate] = field(default_factory=list)
    files_scanned: int = 0
    total_lines: int = 0

    @property
    def safe(self) -> List[Candidate]:
        return [c for c in self.candidates if c.risk is not RiskLevel.ELEVATED]

    @property
    def elevated(self) -> List[Candidate]:
        return [c for c in self.candidates if c.risk is RiskLevel.ELEVATED]

    @property
    def zombies(self) -> List[Candidate]:
        return [c for c in self.candidates if c.risk is RiskLevel.ZOMBIE_DEP]

    @property
    def zombie_count(self) -> int:
        return len(self.zombies)

    @property
    def dead_lines(self) -> int:
        return sum(c.lines_count for c in self.candidates if c.kind is not Kind.DEPENDENCY)

    @property
    def necrosis_score(self) -> int:
        """0-100: how much of the codebase is already dead."""
        if not self.candidates:
            return 0
        ratio = self.dead_lines / max(self.total_lines, 1)
        return int(min(100, round(ratio * 200 + self.zombie_count * 5)))
