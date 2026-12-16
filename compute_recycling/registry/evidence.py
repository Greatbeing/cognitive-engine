"""Evidence store: per (task_class, strategy) win stats, upserted by task."""
from __future__ import annotations

import json
from pathlib import Path

class EvidenceStore:
    """Per (task_class, strategy) win stats from evaluation runs. JSON file.

    Outcomes are upserted by task_id, so re-running the same task set *replaces* prior
    outcomes instead of double-counting them (run_benchmark records once per task).
    """

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self.stats: dict = json.loads(self.path.read_text(encoding="utf-8")) if self.path and self.path.exists() else {}

    def lift(self, task_class: str, strategy: str) -> tuple[float, int]:
        s = self.stats.get(task_class, {}).get(strategy)
        if not s:
            return 0.0, 0
        return (s["wins"] + 1) / (s["n"] + 2) - 0.5, s["n"]

    def record(self, task_class: str, strategy: str, win: bool, task_id: str | None = None) -> None:
        s = self.stats.setdefault(task_class, {}).setdefault(strategy, {"wins": 0, "n": 0})
        if task_id is not None:
            bt = s.setdefault("_by_task", {})
            prev = bt.get(task_id)
            if prev is not None:          # re-running the same task: undo its old contribution
                s["wins"] -= int(prev)
                s["n"] -= 1
            bt[task_id] = bool(win)
        s["wins"] += int(win)
        s["n"] += 1
        self._save()

    def _save(self) -> None:
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.stats, ensure_ascii=False, indent=1), encoding="utf-8")

