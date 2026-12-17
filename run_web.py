"""Launch script for the Student Attendance Monitoring & Analysis website."""

from __future__ import annotations

import sys
from pathlib import Path

import uvicorn

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


if __name__ == "__main__":
    print("Starting Student Attendance Monitoring & Analysis Web App at http://127.0.0.1:8000")
    uvicorn.run("attendance_system.web_app:app", host="127.0.0.1", port=8000, reload=False)
