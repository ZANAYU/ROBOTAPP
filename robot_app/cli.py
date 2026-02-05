from __future__ import annotations
import argparse
import json
import sys
import time
from pathlib import Path
from typing import Optional, List, Dict, Any

from robot_app.schema import Task, ValidationError
from robot_app.engine import run_task
from robot_app.logger import JsonlLogger


def load_task(path: Path) -> Task:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValidationError(f"Task file not found: {path}")
    except json.JSONDecodeError as e:
        raise ValidationError(f"Invalid JSON: {e}")
    return Task.from_dict(raw)


def ensure_logs_dir() -> Path:
    p = Path("logs")
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def print_run_output(task_id: str, log_path: Optional[Path], robot_id: str, run_id: Optional[str], events) -> int:
    print(f"\n✅ Task finished: {task_id}")
    if log_path:
        print(f"📄 JSONL log saved to: {log_path}")
        print(f"🤖 robot_id: {robot_id} | run_id: {run_id}")
    print("-" * 100)

    for ev in events:
        s = ev.state
        print(
            f"[{ev.step_index:02d}] {ev.action:<10} | {ev.detail:<45} | "
            f"pos=({s['x']},{s['y']}) head={s['heading']} "
            f"bat={s['battery_level']}% cpu={s['cpu_temp']}C slip={s['wheel_slip']} "
            f"errors={s['error_codes']}"
        )

    print("-" * 100)
    if events:
        last = events[-1].state
        print(f"Final inventory: {last['inventory']}")
        print(f"Path length: {len(last['path_trace'])} | Unique cells: {len(set(last['path_trace']))}")

    if events and events[-1].detail.startswith("ERROR:"):
        print("\n❌ Run ended with an error (see above).")
        return 1

    print("\n🎉 Run SUCCESS.")
    return 0


def cmd_run(task_file: str, realtime: bool, log_jsonl: Optional[str], robot_id: str) -> int:
    log_path = Path(log_jsonl) if log_jsonl else None
    logger = None
    run_id = None

    if log_path:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        run_id = f"{int(time.time())}"
        logger = JsonlLogger(path=log_path, robot_id=robot_id, run_id=run_id)

    try:
        task = load_task(Path(task_file))
        events = run_task(task, realtime=realtime, logger=logger)
    except ValidationError as e:
        print(f"[VALIDATION ERROR] {e}", file=sys.stderr)
        return 2

    return print_run_output(task.task_id, log_path, robot_id, run_id, events)


def cmd_menu(robot_id: str) -> int:
    tasks_dir = Path("data/tasks")
    if not tasks_dir.exists():
        print("❌ Missing data/tasks folder.")
        return 2

    task_files = sorted([p for p in tasks_dir.glob("*.json")])
    if not task_files:
        print("❌ No task JSON files found in data/tasks.")
        return 2

    print("\n=== Robot Task Runner ===")
    print("Pick a task:\n")
    for i, p in enumerate(task_files, start=1):
        print(f"  {i}) {p.name}")

    print("\nEnter number (or 'q' to quit):")
    choice = input("> ").strip().lower()
    if choice in {"q", "quit", "exit"}:
        print("Bye.")
        return 0
    if not choice.isdigit():
        print("❌ Please enter a valid number.")
        return 2

    idx = int(choice)
    if idx < 1 or idx > len(task_files):
        print("❌ Number out of range.")
        return 2

    chosen = task_files[idx - 1]
    try:
        task = load_task(chosen)
    except ValidationError as e:
        print(f"[VALIDATION ERROR] {e}", file=sys.stderr)
        return 2

    logs_dir = ensure_logs_dir()
    ts = int(time.time())
    log_last = logs_dir / "last_run.jsonl"
    log_named = logs_dir / f"{task.task_id}_{ts}.jsonl"
    run_id = f"{ts}"

    print(f"\n▶ Running: {chosen.name}")
    print(f"📄 Logging: {log_last} and {log_named}\n")

    logger1 = JsonlLogger(path=log_last, robot_id=robot_id, run_id=run_id)
    events = run_task(task, realtime=False, logger=logger1)

    # duplicate log to unique file (simple for demo)
    logger2 = JsonlLogger(path=log_named, robot_id=robot_id, run_id=run_id)
    _ = run_task(task, realtime=False, logger=logger2)

    return print_run_output(task.task_id, log_last, robot_id, run_id, events)


def cmd_summarize(log_file: str) -> int:
    p = Path(log_file)
    rows = read_jsonl(p)
    if not rows:
        print("❌ No logs found or file is empty.")
        return 2

    ms = None
    for r in rows[::-1]:
        if r.get("kind") == "metrics_summary":
            ms = r
            break

    print("\n=== Fleet Log Summary ===")
    first = rows[0]
    print(f"File: {p}")
    print(f"task_id: {first.get('task_id')} | robot_id: {first.get('robot_id')} | run_id: {first.get('run_id')}")

    last_state = rows[-1].get("state", {})
    if last_state:
        print("\n--- Final Telemetry ---")
        print(f"battery_level: {last_state.get('battery_level')}%")
        print(f"cpu_temp: {last_state.get('cpu_temp')} C")
        print(f"wheel_slip: {last_state.get('wheel_slip')}")
        print(f"error_codes: {last_state.get('error_codes')}")
        path_trace = last_state.get("path_trace", [])
        print(f"path_trace length: {len(path_trace)} | unique cells: {len(set(map(tuple, path_trace))) if path_trace else 0}")

    if ms and "metrics" in ms:
        m = ms["metrics"]
        print("\n--- Metrics Summary ---")
        print(f"success: {ms.get('success')}")
        print(f"steps_total: {m.get('steps_total')} | success: {m.get('steps_success')} | failed: {m.get('steps_failed')}")
        print(f"move: {m.get('move_count')} turn: {m.get('turn_count')} clean: {m.get('clean_count')} clean_room: {m.get('clean_room_count')}")
        print(f"total_duration_ms: {m.get('total_duration_ms')} | distance_manhattan: {m.get('distance_manhattan')}")
        print(f"max_cpu_temp: {m.get('max_cpu_temp')} | max_wheel_slip: {m.get('max_wheel_slip')}")
        print(f"errors_seen: {m.get('error_codes_seen')}")
    else:
        print("\n(No metrics_summary found in log.)")

    last_error = None
    for r in rows[::-1]:
        if r.get("kind") == "step_error":
            last_error = r
            break
    if last_error:
        print("\n--- Last Error ---")
        print(f"step_index: {last_error.get('step_index')} action: {last_error.get('action')}")
        print(f"error: {last_error.get('error')}")

    print("\n✅ Done.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="robot_app", description="Robot Command Executor (simulated, user-friendly)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    run_p = sub.add_parser("run", help="Run a task JSON file")
    run_p.add_argument("task_file", help="Path to task JSON")
    run_p.add_argument("--realtime", action="store_true", help="Sleep for WAIT/CLEAN steps")
    run_p.add_argument("--log-jsonl", default=None, help="Write JSONL logs to this path")
    run_p.add_argument("--robot-id", default="sim-robot-001")

    menu_p = sub.add_parser("menu", help="Pick a task from data/tasks and run it")
    menu_p.add_argument("--robot-id", default="sim-robot-001")

    sum_p = sub.add_parser("summarize", help="Summarize a JSONL log file")
    sum_p.add_argument("log_file")

    args = parser.parse_args(argv)

    if args.cmd == "run":
        return cmd_run(args.task_file, args.realtime, args.log_jsonl, args.robot_id)
    if args.cmd == "menu":
        return cmd_menu(args.robot_id)
    if args.cmd == "summarize":
        return cmd_summarize(args.log_file)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
