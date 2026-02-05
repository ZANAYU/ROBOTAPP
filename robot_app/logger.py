from __future__ import annotations
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional


@dataclass
class JsonlLogger:
    path: Path
    robot_id: str = "sim-robot-001"
    run_id: Optional[str] = None

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, event: Dict[str, Any]) -> None:
        e = dict(event)
        e.setdefault("ts", time.time())
        e.setdefault("robot_id", self.robot_id)
        if self.run_id:
            e.setdefault("run_id", self.run_id)

        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
