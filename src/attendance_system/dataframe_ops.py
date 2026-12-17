"""Pandas DataFrame operations for attendance monitoring, analytics, and CSV export."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from .core import (
    DEFAULT_STATUS_WEIGHTS,
    VALID_STATUSES,
    calculate_classes_to_recover,
    get_sorted_session_dates,
)


def build_attendance_matrix_df(
    students: dict[str, dict[str, str]],
    attendance_records: dict[str, dict[str, str]],
) -> pd.DataFrame:
    """Build a Pandas DataFrame matrix with students as rows and session dates as columns."""
    session_dates = get_sorted_session_dates(attendance_records)
    rows: list[dict[str, Any]] = []

    for sid in sorted(students.keys()):
        student = students[sid]
        row: dict[str, Any] = {
            "Student ID": sid,
            "Roll No": student["roll_no"],
            "Name": student["name"],
            "Department": student["department"],
        }
        for dt in session_dates:
            row[dt] = attendance_records[dt].get(sid, "-")
        rows.append(row)

    columns = ["Student ID", "Roll No", "Name", "Department"] + session_dates
    return pd.DataFrame(rows, columns=columns)


def build_student_summary_df(
    students: dict[str, dict[str, str]],
    attendance_records: dict[str, dict[str, str]],
    threshold: float = 75.0,
    weights: dict[str, float] | None = None,
) -> pd.DataFrame:
    """Build a Pandas DataFrame summarizing each student's attendance counts, percentage, and risk status."""
    active_weights = weights or DEFAULT_STATUS_WEIGHTS
    session_dates = get_sorted_session_dates(attendance_records)
    rows: list[dict[str, Any]] = []

    for sid in sorted(students.keys()):
        student = students[sid]
        statuses = [
            attendance_records[dt][sid]
            for dt in session_dates
            if sid in attendance_records[dt]
        ]
        total = len(statuses)
        present = statuses.count("P")
        late = statuses.count("L")
        excused = statuses.count("E")
        absent = statuses.count("A")
        credits = sum(active_weights.get(code, 0.0) for code in statuses)
        pct = round((credits / total) * 100.0, 2) if total > 0 else 0.0
        below = pct < threshold
        recover = calculate_classes_to_recover(credits, total, threshold) if below else 0

        rows.append(
            {
                "Student ID": sid,
                "Roll No": student["roll_no"],
                "Name": student["name"],
                "Department": student["department"],
                "Sessions": total,
                "Present": present,
                "Late": late,
                "Excused": excused,
                "Absent": absent,
                "Attendance %": pct,
                "Status": "AT RISK" if below else "OK",
                "Classes to Recover": recover,
            }
        )

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(by=["Attendance %", "Name"], ascending=[False, True]).reset_index(
            drop=True
        )
    return df


def filter_below_threshold_df(
    student_summary_df: pd.DataFrame,
    threshold: float = 75.0,
) -> pd.DataFrame:
    """Return a filtered Pandas DataFrame of students strictly below the attendance threshold."""
    if student_summary_df.empty:
        return student_summary_df.copy()
    filtered = student_summary_df[student_summary_df["Attendance %"] < threshold].copy()
    filtered["Shortfall %"] = (threshold - filtered["Attendance %"]).round(2)
    return filtered.sort_values(by=["Attendance %", "Name"], ascending=[True, True]).reset_index(
        drop=True
    )


def build_daily_summary_df(
    students: dict[str, dict[str, str]],
    attendance_records: dict[str, dict[str, str]],
    session_topics: dict[str, str] | None = None,
    weights: dict[str, float] | None = None,
) -> pd.DataFrame:
    """Build a Pandas DataFrame summarizing class attendance per session date."""
    active_weights = weights or DEFAULT_STATUS_WEIGHTS
    session_dates = get_sorted_session_dates(attendance_records)
    topics = session_topics or {}
    rows: list[dict[str, Any]] = []

    for dt in session_dates:
        day_log = attendance_records[dt]
        recorded = [day_log[sid] for sid in students if sid in day_log]
        total = len(recorded)
        counts = {code: recorded.count(code) for code in VALID_STATUSES}
        credits = sum(active_weights.get(code, 0.0) for code in recorded)
        pct = round((credits / total) * 100.0, 2) if total > 0 else 0.0

        rows.append(
            {
                "Date": dt,
                "Topic": topics.get(dt, "General Session"),
                "Recorded": total,
                "Present": counts["P"],
                "Late": counts["L"],
                "Excused": counts["E"],
                "Absent": counts["A"],
                "Class Attendance %": pct,
            }
        )

    return pd.DataFrame(rows)


def compute_pandas_class_stats(student_summary_df: pd.DataFrame, threshold: float = 75.0) -> dict[str, Any]:
    """Compute descriptive class statistics from the student summary DataFrame."""
    if student_summary_df.empty:
        return {
            "mean_pct": 0.0,
            "median_pct": 0.0,
            "std_pct": 0.0,
            "min_pct": 0.0,
            "max_pct": 0.0,
            "above_count": 0,
            "below_count": 0,
            "compliance_rate_pct": 0.0,
        }

    series = student_summary_df["Attendance %"]
    above_count = int((series >= threshold).sum())
    below_count = int((series < threshold).sum())
    total = len(series)

    return {
        "mean_pct": round(float(series.mean()), 2),
        "median_pct": round(float(series.median()), 2),
        "std_pct": round(float(series.std(ddof=0)), 2),
        "min_pct": round(float(series.min()), 2),
        "max_pct": round(float(series.max()), 2),
        "above_count": above_count,
        "below_count": below_count,
        "compliance_rate_pct": round((above_count / total) * 100.0, 2) if total else 0.0,
    }


def export_reports_to_csv(
    output_dir: str | Path,
    matrix_df: pd.DataFrame,
    student_summary_df: pd.DataFrame,
    below_threshold_df: pd.DataFrame,
    daily_summary_df: pd.DataFrame,
) -> dict[str, Path]:
    """Export all attendance DataFrames to timestamp-free, clean CSV files."""
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    outputs: dict[str, Path] = {
        "attendance_matrix": target_dir / "attendance_matrix.csv",
        "student_summary": target_dir / "student_summary.csv",
        "below_threshold": target_dir / "students_below_threshold.csv",
        "daily_summary": target_dir / "daily_attendance_summary.csv",
    }

    matrix_df.to_csv(outputs["attendance_matrix"], index=False)
    student_summary_df.to_csv(outputs["student_summary"], index=False)
    below_threshold_df.to_csv(outputs["below_threshold"], index=False)
    daily_summary_df.to_csv(outputs["daily_summary"], index=False)

    return outputs
