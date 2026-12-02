"""The digital cemetery: a record of everything Tombstone has buried (or failed to)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List


@dataclass
class Cemetery:
    kiro_dir: Path

    @property
    def directory(self) -> Path:
        return self.kiro_dir / "cemetery"

    @property
    def graveyard_file(self) -> Path:
        return self.directory / "graveyard.json"

    @property
    def resurrection_log(self) -> Path:
        return self.directory / "resurrections.log"

    @property
    def snapshots_dir(self) -> Path:
        return self.directory / "snapshots"

    def load(self) -> List[Dict]:
        if not self.graveyard_file.exists():
            return []
        try:
            data = json.loads(self.graveyard_file.read_text(encoding="utf-8"))
        except ValueError:
            return []
        return data if isinstance(data, list) else []

    def bury(self, entries: List[Dict]) -> None:
        if not entries:
            return
        self.directory.mkdir(parents=True, exist_ok=True)
        records = self.load()
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for e in entries:
            records.append({**e, "buried_at": now})
        self.graveyard_file.write_text(json.dumps(records, indent=2), encoding="utf-8")

    def log_resurrection(self, name: str, file: str, reason: str) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.resurrection_log.open("a", encoding="utf-8") as fh:
            fh.write(f"{now}\t{name}\t{file}\t{reason}\n")

    def stats(self) -> Dict[str, int]:
        records = self.load()
        return {
            "spirits": len(records),
            "lines": sum(int(r.get("lines_buried", 0)) for r in records),
        }
