from __future__ import annotations
import random
from dataclasses import dataclass, field
from typing import List


@dataclass
class Telemetry:
    battery_level: float = 100.0
    cpu_temp: float = 45.0
    wheel_slip: float = 0.0
    error_codes: List[str] = field(default_factory=list)

    def update_for_step(self, action: str, duration_ms: int) -> None:
        drain = 0.01 * (duration_ms / 1000.0)
        if action in {"MOVE", "CLEAN", "CLEAN_ROOM"}:
            drain += 0.20 * (duration_ms / 1000.0)
        elif action == "TURN":
            drain += 0.05 * (duration_ms / 1000.0)

        self.battery_level = max(0.0, self.battery_level - drain)

        heat = 0.02 * (duration_ms / 1000.0)
        if action in {"CLEAN", "CLEAN_ROOM"}:
            heat += 0.50 * (duration_ms / 1000.0)
        elif action == "MOVE":
            heat += 0.20 * (duration_ms / 1000.0)
        else:
            heat -= 0.05 * (duration_ms / 1000.0)

        self.cpu_temp = min(95.0, max(30.0, self.cpu_temp + heat))

        if action == "MOVE":
            self.wheel_slip = min(1.0, max(0.0, random.random() * 0.15))
        else:
            self.wheel_slip = max(0.0, self.wheel_slip * 0.5)

        self._refresh_errors()

    def _refresh_errors(self) -> None:
        codes = set(self.error_codes)

        if self.battery_level < 15.0:
            codes.add("LOW_BATTERY")
        else:
            codes.discard("LOW_BATTERY")

        if self.cpu_temp > 85.0:
            codes.add("CPU_OVERHEAT")
        else:
            codes.discard("CPU_OVERHEAT")

        if self.wheel_slip > 0.25:
            codes.add("WHEEL_SLIP_HIGH")
        else:
            codes.discard("WHEEL_SLIP_HIGH")

        self.error_codes = sorted(codes)
