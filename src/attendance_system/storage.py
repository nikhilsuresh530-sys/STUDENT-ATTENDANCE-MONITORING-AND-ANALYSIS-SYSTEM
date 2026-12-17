"""Persistence utilities for saving and loading attendance datasets in JSON and CSV."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .core import add_student, record_attendance


def create_sample_dataset() -> dict[str, Any]:
    """Create a realistic 15-student, 12-session classroom attendance dataset."""
    students: dict[str, dict[str, str]] = {}
    sample_roster: list[tuple[str, str, str, str]] = [
        ("STU001", "Aarav Sharma", "CS-101", "Computer Science"),
        ("STU002", "Priya Nair", "CS-102", "Computer Science"),
        ("STU003", "Rohan Verma", "CS-103", "Computer Science"),
        ("STU004", "Ananya Iyer", "CS-104", "Data Science"),
        ("STU005", "Kabir Mehta", "CS-105", "Data Science"),
        ("STU006", "Sneha Kulkarni", "CS-106", "Computer Science"),
        ("STU007", "Vikram Joshi", "CS-107", "AI & ML"),
        ("STU008", "Meera Reddy", "CS-108", "AI & ML"),
        ("STU009", "Arjun Das", "CS-109", "Computer Science"),
        ("STU010", "Diya Kapoor", "CS-110", "Data Science"),
        ("STU011", "Siddharth Rao", "CS-111", "AI & ML"),
        ("STU012", "Neha Gupta", "CS-112", "Computer Science"),
        ("STU013", "Karan Malhotra", "CS-113", "Data Science"),
        ("STU014", "Ishita Bose", "CS-114", "AI & ML"),
        ("STU015", "Devansh Patel", "CS-115", "Computer Science"),
    ]
    for sid, name, roll, dept in sample_roster:
        add_student(
            students,
            student_id=sid,
            name=name,
            roll_no=roll,
            department=dept,
            email=f"{name.lower().replace(' ', '.')}@university.edu",
        )

    sessions: list[tuple[str, str, list[str]]] = [
        ("2026-09-01", "Python Foundations & Data Types",
         ["P", "P", "A", "P", "P", "P", "A", "P", "L", "P", "A", "P", "P", "P", "A"]),
        ("2026-09-03", "Lists, Tuples & Dictionaries",
         ["P", "P", "P", "P", "L", "P", "A", "P", "P", "P", "A", "P", "A", "P", "L"]),
        ("2026-09-05", "Functions & Modular Design",
         ["P", "P", "A", "P", "P", "P", "P", "P", "A", "P", "A", "P", "P", "P", "A"]),
        ("2026-09-08", "File Handling & JSON Persistence",
         ["P", "L", "A", "P", "P", "P", "A", "P", "P", "E", "L", "P", "P", "P", "A"]),
        ("2026-09-10", "Intro to NumPy & Pandas Series",
         ["P", "P", "L", "P", "P", "L", "A", "P", "P", "P", "A", "P", "L", "P", "P"]),
        ("2026-09-12", "Pandas DataFrames & Indexing",
         ["P", "P", "A", "P", "A", "P", "P", "P", "A", "P", "A", "P", "P", "P", "A"]),
        ("2026-09-15", "Data Cleaning & GroupBy",
         ["P", "P", "A", "P", "P", "P", "A", "P", "P", "P", "P", "P", "A", "P", "L"]),
        ("2026-09-17", "Aggregation & Threshold Filtering",
         ["E", "P", "P", "P", "P", "P", "A", "P", "L", "P", "A", "P", "P", "P", "A"]),
        ("2026-09-19", "Matplotlib Bar & Trend Charts",
         ["P", "P", "A", "P", "L", "P", "L", "P", "P", "P", "A", "P", "A", "P", "A"]),
        ("2026-09-22", "Statistical Summaries & Reports",
         ["P", "P", "A", "P", "P", "P", "A", "P", "A", "P", "A", "P", "P", "P", "P"]),
        ("2026-09-24", "Mid-Term Practical Review",
         ["P", "P", "L", "P", "P", "P", "P", "P", "P", "P", "L", "P", "L", "P", "A"]),
        ("2026-09-26", "Capstone Attendance Analytics",
         ["P", "P", "A", "P", "P", "P", "A", "P", "P", "P", "A", "P", "P", "P", "A"]),
    ]

    attendance_records: dict[str, dict[str, str]] = {}
    session_topics: dict[str, str] = {}
    ordered_ids = [item[0] for item in sample_roster]

    for dt, topic, row_statuses in sessions:
        day_map = dict(zip(ordered_ids, row_statuses))
        record_attendance(
            attendance_records,
            students,
            session_date=dt,
            statuses=day_map,
            topic=topic,
            session_topics=session_topics,
        )

    return {
        "course_name": "CS-204: Python & Data Analytics",
        "threshold_pct": 75.0,
        "students": students,
        "attendance_records": attendance_records,
        "session_topics": session_topics,
    }


def save_dataset(dataset: dict[str, Any], filepath: str | Path) -> Path:
    """Save the attendance dataset dictionary to a formatted JSON file."""
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(dataset, fh, indent=2, ensure_ascii=False)
    return path


def load_dataset(filepath: str | Path) -> dict[str, Any]:
    """Load an attendance dataset dictionary from a JSON file."""
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)

    return {
        "course_name": data.get("course_name", "Python Course"),
        "threshold_pct": float(data.get("threshold_pct", 75.0)),
        "students": data.get("students", {}),
        "attendance_records": data.get("attendance_records", {}),
        "session_topics": data.get("session_topics", {}),
    }
