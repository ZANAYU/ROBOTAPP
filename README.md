# Robot Task Executor — Robot Command Runner + Fleet Logging (Python)

Robot Task Executor is a lightweight robotics task execution engine that runs robot commands from JSON task files.  
It simulates how real robot systems execute missions, track robot state, record telemetry, and generate fleet-style logs for debugging and evaluation.

This project demonstrates

- Clean Python project structure (robot engine + CLI + validation)
- Command/task execution pipeline using JSON mission files
- Simulated fleet telemetry (battery, CPU temp, wheel slip, error codes)
- Path tracing for navigation and coverage
- JSONL fleet logging for offline analysis
- Metrics summary generation (counts, duration, distance, errors)
- Unit testing with pytest

## Key Features
- **Task execution from JSON**
  - Actions: MOVE, TURN, PICK, PLACE, WAIT, SAY
- **House cleaning commands**
  - CLEAN, CLEAN_ROOM (VACUUM / MOP / WIPE / DUST)
- **Fleet telemetry simulation**
  - battery_level, cpu_temp, wheel_slip, error_codes
- **Path trace**
  - stores list of visited coordinates for each run
- **Fleet logging (JSONL)**
  - one JSON line per event + metrics_summary at the end
- **User-friendly CLI**
  - interactive menu to pick tasks
  - log summarizer command
- **Automated tests**
  - pytest unit tests

---

## Execution Pipeline Overview

Load Task JSON  
↓  
Validate Steps (types + required fields)  
↓  
Execute Step-by-Step (update robot state)  
↓  
Record Telemetry + Path Trace  
↓  
Write Fleet Logs (JSONL)  
↓  
Emit Metrics Summary (counts, duration, distance, errors)  

---

## Screenshots

### Bad Task (validation/runtime error demo)
![Bad Task](docs/screenshots/bad_task.png)

### Clean House Task
![Clean House](docs/screenshots/clean_house_task.png)

### Clean House + Fleet Logging Task
![Clean House Fleet](docs/screenshots/clean_house_fleet_task.png)

### Demo Task (general commands)
![Demo Task](docs/screenshots/demo_task.png)

---

## Tech Stack

- **Language:** Python
- **Logging:** JSONL fleet logs
- **Testing:** pytest
- **CLI:** argparse

---

## Setup & Run (Mac / Linux)

### Create virtual environment
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
python3 -m robot_app.cli menu
