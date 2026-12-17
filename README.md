# Student Attendance Monitoring & Analysis System

A modular Python analytics system for recording student attendance, calculating individual attendance percentages, flagging students below a configurable attendance threshold, summarizing class performance with **Pandas**, and generating publication-grade **Matplotlib bar charts** and an **HTML Executive Report**.

## Features

- **Core Python Data Structures & Functions (`src/attendance_system/core.py` & `data_structures.py`)**
  - Uses **lists**, **dictionaries**, **functions**, a **LIFO Stack** (`AttendanceActionStack` for Undo history), and a **FIFO Queue** (`AtRiskAlertQueue` backed by `collections.deque` for processing below-threshold student follow-ups).
  - Supports **Present (`P`)**, **Late (`L`)**, **Excused (`E`)**, and **Absent (`A`)** statuses with input validation and automatic recovery-class calculations (`calculate_classes_to_recover`).
- **Interactive Website (`run_web.py` & `src/attendance_system/web_app.py`)**
  - FastAPI web dashboard with live Matplotlib bar charts, attendance recording form, student registration, threshold slider, Pandas analytics tables, CSV downloads, Undo Stack panel, and At-Risk Follow-Up Queue panel.
- **Pandas Analytics & CSV Exports (`src/attendance_system/dataframe_ops.py`)**
  - Builds a full `Students × Dates` attendance matrix `DataFrame`.
  - Computes individual summary `DataFrame` (counts, percentage, `OK` vs `AT RISK` flag, and classes needed to recover).
  - Filters below-threshold students and generates session-by-session class summaries.
  - Exports clean CSV reports to `outputs/reports/`.
- **Matplotlib Bar Charts (`src/attendance_system/charts.py`)**
  - `individual_attendance_bar.png` — Horizontal sorted bar chart with threshold & class-average reference lines and color-coded risk status.
  - `daily_attendance_trend_bar.png` — Vertical bar chart of daily class attendance percentages.
  - `status_breakdown_stacked_bar.png` — Stacked bar chart of `Present`, `Late`, `Excused`, and `Absent` counts per student.
  - `attendance_dashboard.png` — Combined 2x2 executive dashboard figure.
- **Interactive CLI (`main.py`) & Automated Demo (`demo.py`)**
  - Full menu-driven CLI to register students, take attendance by date, inspect thresholds, and export reports.
  - Generates a self-contained single-file HTML Executive Report (`outputs/reports/attendance_report.html`).

## Project Structure

```text
student-attendance-system/
├── main.py                              # Interactive menu-driven CLI
├── demo.py                              # End-to-end demo script
├── requirements.txt                     # pandas, matplotlib
├── data/
│   └── sample_attendance.json           # Generated 15-student, 12-session sample dataset
├── src/attendance_system/
│   ├── __init__.py
│   ├── core.py                          # Lists, dictionaries & pure functions
│   ├── dataframe_ops.py                 # Pandas DataFrame analytics & CSV export
│   ├── charts.py                        # Matplotlib bar charts
│   ├── storage.py                       # JSON persistence & sample dataset
│   └── report_html.py                   # Self-contained HTML report builder
├── tests/
│   └── test_attendance.py               # Unit test suite
└── outputs/
    ├── charts/                          # Generated PNG bar charts
    └── reports/                         # Generated CSVs & HTML report
```

## Quick Start

Activate or use the project's virtual environment:

```powershell
# Launch the web application (http://127.0.0.1:8000)
.\.venv\Scripts\python.exe run_web.py

# Run the automated demo (generates sample data, CSVs, PNG bar charts, and HTML report)
.\.venv\Scripts\python.exe demo.py

# Launch the interactive CLI application
.\.venv\Scripts\python.exe main.py

# Run the unit test suite
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
