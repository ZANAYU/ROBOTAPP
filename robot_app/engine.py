from __future__ import annotations
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from robot_app.robot import Robot, RobotRuntimeError, RobotState
from robot_app.schema import Task, Step, ValidationError, ALLOWED_CLEAN_MODES
from robot_app.logger import JsonlLogger


@dataclass
class ExecutionEvent:
    step_index: int
    action: str
    detail: str
    state: Dict[str, Any]


def _state_snapshot(robot: Robot) -> Dict[str, Any]:
    s = robot.state
    t = s.telemetry
    return {
        "x": s.x,
        "y": s.y,
        "heading": s.heading,
        "inventory": list(s.inventory),
        "battery_level": round(t.battery_level, 2),
        "cpu_temp": round(t.cpu_temp, 2),
        "wheel_slip": round(t.wheel_slip, 3),
        "error_codes": list(t.error_codes),
        "path_trace": list(s.path_trace),
    }


def create_robot_from_task(task: Task) -> Robot:
    x, y = task.start
    state = RobotState(x=x, y=y, heading=task.start_heading)
    state.record_position()
    return Robot(
        width=task.map_size[0],
        height=task.map_size[1],
        capacity=task.inventory_capacity,
        state=state,
    )


def validate_step_params(step: Step) -> None:
    a = step.action
    if a == "MOVE":
        if not (isinstance(step.x, int) and isinstance(step.y, int)):
            raise ValidationError("MOVE requires integer x and y.")
    elif a == "TURN":
        if step.direction not in {"LEFT", "RIGHT"}:
            raise ValidationError("TURN requires direction LEFT or RIGHT.")
    elif a == "PICK":
        if not (isinstance(step.item, str) and step.item.strip()):
            raise ValidationError("PICK requires non-empty item.")
    elif a == "PLACE":
        if step.item is not None and (not isinstance(step.item, str) or not step.item.strip()):
            raise ValidationError("PLACE item must be a non-empty string if provided.")
    elif a == "WAIT":
        if not (isinstance(step.seconds, (int, float)) and step.seconds >= 0):
            raise ValidationError("WAIT requires seconds as number >= 0.")
    elif a == "SAY":
        if not (isinstance(step.message, str) and step.message.strip()):
            raise ValidationError("SAY requires non-empty message.")
    elif a == "CLEAN":
        if step.mode not in ALLOWED_CLEAN_MODES:
            raise ValidationError(f"CLEAN requires mode in {sorted(ALLOWED_CLEAN_MODES)}.")
        if step.intensity is not None and not (isinstance(step.intensity, int) and 1 <= step.intensity <= 5):
            raise ValidationError("CLEAN intensity must be integer 1..5 if provided.")
        if not (isinstance(step.area_id, str) and step.area_id.strip()):
            raise ValidationError("CLEAN requires non-empty area_id.")
    elif a == "CLEAN_ROOM":
        if not (isinstance(step.area_id, str) and step.area_id.strip()):
            raise ValidationError("CLEAN_ROOM requires non-empty area_id.")
        if step.mode is not None and step.mode not in ALLOWED_CLEAN_MODES:
            raise ValidationError(f"CLEAN_ROOM mode must be in {sorted(ALLOWED_CLEAN_MODES)} if provided.")
        if step.intensity is not None and not (isinstance(step.intensity, int) and 1 <= step.intensity <= 5):
            raise ValidationError("CLEAN_ROOM intensity must be integer 1..5 if provided.")


def _manhattan(a: Tuple[int, int], b: Tuple[int, int]) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def run_task(
    task: Task,
    *,
    realtime: bool = False,
    logger: Optional[JsonlLogger] = None,
) -> List[ExecutionEvent]:
    robot = create_robot_from_task(task)
    events: List[ExecutionEvent] = []

    metrics: Dict[str, Any] = {
        "steps_total": 0,
        "steps_success": 0,
        "steps_failed": 0,
        "move_count": 0,
        "turn_count": 0,
        "pick_count": 0,
        "place_count": 0,
        "wait_count": 0,
        "say_count": 0,
        "clean_count": 0,
        "clean_room_count": 0,
        "total_duration_ms": 0,
        "distance_manhattan": 0,
        "unique_cells_visited": 0,
        "final_battery_level": None,
        "final_cpu_temp": None,
        "max_cpu_temp": robot.state.telemetry.cpu_temp,
        "max_wheel_slip": robot.state.telemetry.wheel_slip,
        "error_codes_final": [],
        "error_codes_seen": set(),
    }

    def log_event(kind: str, payload: Dict[str, Any]) -> None:
        if logger is None:
            return
        base = {"kind": kind, "task_id": task.task_id, "state": _state_snapshot(robot)}
        base.update(payload)
        logger.write(base)

    log_event("task_start", {"map": {"w": robot.width, "h": robot.height}})

    prev_pos = (robot.state.x, robot.state.y)

    for i, step in enumerate(task.steps):
        validate_step_params(step)
        metrics["steps_total"] += 1

        action = step.action
        start_ts = time.time()

        try:
            # ✅ Type narrowing with local variables + asserts (fixes Pylance Optional errors)

            if action == "MOVE":
                x = step.x
                y = step.y
                assert x is not None and y is not None
                robot.move_to(x, y)
                detail = f"Moved to ({x},{y})"
                metrics["move_count"] += 1

                new_pos = (robot.state.x, robot.state.y)
                metrics["distance_manhattan"] += _manhattan(prev_pos, new_pos)
                prev_pos = new_pos

                log_event("step", {"step_index": i, "action": "MOVE", "x": x, "y": y})

            elif action == "TURN":
                direction = step.direction
                assert direction is not None
                before = robot.state.heading
                robot.turn(direction)
                detail = f"Turned {direction} ({before}->{robot.state.heading})"
                metrics["turn_count"] += 1
                log_event("step", {"step_index": i, "action": "TURN", "direction": direction})

            elif action == "PICK":
                item = step.item
                assert item is not None
                robot.pick(item)
                detail = f"Picked '{item}'"
                metrics["pick_count"] += 1
                log_event("step", {"step_index": i, "action": "PICK", "item": item})

            elif action == "PLACE":
                # item is optional for PLACE (place any)
                item_opt = step.item
                placed = robot.place(item_opt)
                detail = f"Placed '{placed}'"
                metrics["place_count"] += 1
                log_event("step", {"step_index": i, "action": "PLACE", "item": placed})

            elif action == "WAIT":
                seconds = step.seconds
                assert seconds is not None
                detail = f"Waited {seconds} seconds"
                metrics["wait_count"] += 1
                log_event("step", {"step_index": i, "action": "WAIT", "seconds": seconds})
                if realtime:
                    time.sleep(float(seconds))

            elif action == "SAY":
                msg = step.message
                assert msg is not None
                detail = f"SAY: {msg}"
                metrics["say_count"] += 1
                log_event("step", {"step_index": i, "action": "SAY", "message": msg})

            elif action == "CLEAN":
                area = step.area_id
                mode = step.mode
                intensity = step.intensity if step.intensity is not None else 3
                assert area is not None and mode is not None
                detail = f"Cleaned area '{area}' with {mode} (intensity={intensity})"
                metrics["clean_count"] += 1
                log_event("step", {
                    "step_index": i, "action": "CLEAN",
                    "area_id": area, "mode": mode, "intensity": intensity
                })
                if realtime:
                    time.sleep(0.2)

            elif action == "CLEAN_ROOM":
                room = step.area_id
                assert room is not None
                mode = step.mode if step.mode is not None else "VACUUM"
                intensity = step.intensity if step.intensity is not None else 3
                detail = f"Cleaned room '{room}' with {mode} (intensity={intensity})"
                metrics["clean_room_count"] += 1
                log_event("step", {
                    "step_index": i, "action": "CLEAN_ROOM",
                    "room": room, "mode": mode, "intensity": intensity, "passes": 3
                })
                if realtime:
                    time.sleep(0.3)

            else:
                detail = "Unknown action (should never happen)"

        except RobotRuntimeError as e:
            err = str(e)
            dt_ms = int((time.time() - start_ts) * 1000)

            robot.state.telemetry.error_codes.append("RUNTIME_ERROR")
            robot.state.telemetry.update_for_step(action, dt_ms)

            snap = _state_snapshot(robot)
            events.append(ExecutionEvent(step_index=i, action=action, detail=f"ERROR: {err}", state=snap))

            metrics["steps_failed"] += 1
            metrics["total_duration_ms"] += dt_ms
            metrics["max_cpu_temp"] = max(metrics["max_cpu_temp"], snap["cpu_temp"])
            metrics["max_wheel_slip"] = max(metrics["max_wheel_slip"], snap["wheel_slip"])
            for code in snap["error_codes"]:
                metrics["error_codes_seen"].add(code)

            log_event("step_error", {"step_index": i, "action": action, "error": err, "duration_ms": dt_ms})
            break

        dt_ms = int((time.time() - start_ts) * 1000)
        metrics["total_duration_ms"] += dt_ms

        robot.state.telemetry.update_for_step(action, dt_ms)
        snap = _state_snapshot(robot)

        metrics["max_cpu_temp"] = max(metrics["max_cpu_temp"], snap["cpu_temp"])
        metrics["max_wheel_slip"] = max(metrics["max_wheel_slip"], snap["wheel_slip"])
        for code in snap["error_codes"]:
            metrics["error_codes_seen"].add(code)

        events.append(ExecutionEvent(step_index=i, action=action, detail=detail, state=snap))
        metrics["steps_success"] += 1
        log_event("step_done", {"step_index": i, "action": action, "detail": detail, "duration_ms": dt_ms})

    metrics["unique_cells_visited"] = len(set(robot.state.path_trace))

    final_t = robot.state.telemetry
    metrics["final_battery_level"] = round(final_t.battery_level, 2)
    metrics["final_cpu_temp"] = round(final_t.cpu_temp, 2)
    metrics["error_codes_final"] = list(final_t.error_codes)
    metrics["error_codes_seen"] = sorted(list(metrics["error_codes_seen"]))

    success = not (events and events[-1].detail.startswith("ERROR:"))

    log_event("metrics_summary", {"success": success, "metrics": metrics})
    log_event("task_end", {"success": success, "num_events": len(events)})

    return events
