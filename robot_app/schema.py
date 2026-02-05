from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


class ValidationError(ValueError):
    pass


ALLOWED_ACTIONS = {
    "MOVE", "TURN", "PICK", "PLACE", "WAIT", "SAY",
    "CLEAN", "CLEAN_ROOM",
}

ALLOWED_TURN = {"LEFT", "RIGHT"}
ALLOWED_CLEAN_MODES = {"VACUUM", "MOP", "WIPE", "DUST"}


@dataclass(frozen=True)
class Step:
    action: str

    # generic
    x: Optional[int] = None
    y: Optional[int] = None
    direction: Optional[str] = None
    item: Optional[str] = None
    seconds: Optional[float] = None
    message: Optional[str] = None

    # cleaning
    mode: Optional[str] = None
    area_id: Optional[str] = None
    intensity: Optional[int] = None  # 1..5

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Step":
        if not isinstance(d, dict):
            raise ValidationError("Each step must be an object/dict.")

        action = d.get("action")
        if action not in ALLOWED_ACTIONS:
            raise ValidationError(f"Invalid action '{action}'. Allowed: {sorted(ALLOWED_ACTIONS)}")

        return Step(
            action=action,
            x=d.get("x"),
            y=d.get("y"),
            direction=d.get("direction"),
            item=d.get("item"),
            seconds=d.get("seconds"),
            message=d.get("message"),
            mode=d.get("mode"),
            area_id=d.get("area_id"),
            intensity=d.get("intensity"),
        )


@dataclass(frozen=True)
class Task:
    task_id: str
    map_size: Tuple[int, int]  # (width, height)
    start: Tuple[int, int]
    start_heading: str  # N,E,S,W
    inventory_capacity: int
    steps: List[Step]

    @staticmethod
    def from_dict(doc: Dict[str, Any]) -> "Task":
        if not isinstance(doc, dict):
            raise ValidationError("Task file must be a JSON object.")

        task_id = str(doc.get("task_id", "unknown-task"))

        map_doc = doc.get("map", {})
        width = map_doc.get("width")
        height = map_doc.get("height")
        if not (isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0):
            raise ValidationError("map.width and map.height must be positive integers.")

        start_doc = doc.get("start", {})
        sx = start_doc.get("x")
        sy = start_doc.get("y")
        heading = start_doc.get("heading")
        if heading not in {"N", "E", "S", "W"}:
            raise ValidationError("start.heading must be one of N,E,S,W.")
        if not (isinstance(sx, int) and isinstance(sy, int)):
            raise ValidationError("start.x and start.y must be integers.")

        cap = doc.get("inventory_capacity", 1)
        if not (isinstance(cap, int) and cap >= 0):
            raise ValidationError("inventory_capacity must be an integer >= 0.")

        steps_doc = doc.get("steps")
        if not isinstance(steps_doc, list) or len(steps_doc) == 0:
            raise ValidationError("steps must be a non-empty list.")

        steps = [Step.from_dict(s) for s in steps_doc]

        return Task(
            task_id=task_id,
            map_size=(width, height),
            start=(sx, sy),
            start_heading=heading,
            inventory_capacity=cap,
            steps=steps,
        )
