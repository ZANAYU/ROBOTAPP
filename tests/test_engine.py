from pathlib import Path
from robot_app.logger import JsonlLogger

def test_clean_room_logs_jsonl(tmp_path):
    doc = {
        "task_id": "clean",
        "map": {"width": 5, "height": 5},
        "start": {"x": 0, "y": 0, "heading": "E"},
        "inventory_capacity": 1,
        "steps": [{"action": "CLEAN_ROOM", "area_id": "bedroom", "mode": "VACUUM", "intensity": 2}],
    }
    from robot_app.schema import Task
    from robot_app.engine import run_task

    log_path = tmp_path / "fleet.jsonl"
    logger = JsonlLogger(path=log_path, robot_id="testbot", run_id="run1")

    events = run_task(Task.from_dict(doc), logger=logger)
    assert events[-1].detail.startswith("Cleaned room")

    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) >= 2  # task_start + step...
