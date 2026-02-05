from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from robot_app.telemetry import Telemetry


class RobotRuntimeError(RuntimeError):
    pass


HEADINGS = ["N", "E", "S", "W"]


def turn_heading(current: str, direction: str) -> str:
    idx = HEADINGS.index(current)
    if direction == "RIGHT":
        return HEADINGS[(idx + 1) % 4]
    if direction == "LEFT":
        return HEADINGS[(idx - 1) % 4]
    raise RobotRuntimeError(f"Invalid turn direction: {direction}")


@dataclass
class RobotState:
    x: int
    y: int
    heading: str
    inventory: List[str] = field(default_factory=list)
    telemetry: Telemetry = field(default_factory=Telemetry)
    path_trace: List[Tuple[int, int]] = field(default_factory=list)

    def record_position(self) -> None:
        pos = (self.x, self.y)
        if not self.path_trace or self.path_trace[-1] != pos:
            self.path_trace.append(pos)


@dataclass
class Robot:
    width: int
    height: int
    capacity: int
    state: RobotState

    def _check_bounds(self, x: int, y: int) -> None:
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            raise RobotRuntimeError(
                f"Out of bounds move to ({x},{y}) on map {self.width}x{self.height}."
            )

    def move_to(self, x: int, y: int) -> None:
        self._check_bounds(x, y)
        self.state.x = x
        self.state.y = y
        self.state.record_position()

    def turn(self, direction: str) -> None:
        self.state.heading = turn_heading(self.state.heading, direction)

    def pick(self, item: str) -> None:
        if len(self.state.inventory) >= self.capacity:
            raise RobotRuntimeError(f"Inventory full (capacity={self.capacity}). Can't pick '{item}'.")
        self.state.inventory.append(item)

    def place(self, item: Optional[str] = None) -> str:
        if not self.state.inventory:
            raise RobotRuntimeError("Inventory empty. Nothing to place.")
        if item is None:
            return self.state.inventory.pop()
        if item not in self.state.inventory:
            raise RobotRuntimeError(f"Item '{item}' not in inventory. Inventory={self.state.inventory}")
        self.state.inventory.remove(item)
        return item
