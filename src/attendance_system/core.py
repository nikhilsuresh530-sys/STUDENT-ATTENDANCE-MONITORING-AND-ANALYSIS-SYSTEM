"""Core attendance monitoring logic using lists, dictionaries, and pure functions."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

# Attendance status codes and human-readable labels
VALID_STATUSES: list[str] = ["P", "L", "E", "A"]

STATUS_LABELS: dict[str, str] = {
    "P": "Present",
    "L": "Late",
    "E": "Excused",
    "A": "Absent",
}

# Default attendance credit weight for each status:
# Present = 1.0, Late = 0.75 (partial credit), Excused = 1.0 (does not penalize), Absent = 0.0
DEFAULT_STATUS_WEIGHTS: dict[str, float] = {
    "P": 1.0,
    "L": 0.75,
    "E": 1.0,
    "A": 0.0,
}

# Strict binary credit weights (Present/Excused = 1.0, Late/Absent = 0.0) if strict mode is chosen
STRICT_STATUS_WEIGHTS: dict[str, float] = {
    "P": 1.0,
    "L": 0.0,
    "E": 1.0,
    "A": 0.0,
}


def validate_date(date_str: str) -> str:
    """Validate and normalize a session date string to YYYY-MM-DD."""
    cleaned = date_str.strip()
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(
            f"Invalid date '{date_str}'. Expected format YYYY-MM-DD (e.g., 2026-09-01)."
        ) from exc
    return parsed.strftime("%Y-%m-%d")


def normalize_status(status: str) -> str:
    """Normalize and validate an attendance status code (P, L, E, A)."""
    code = status.strip().upper()
    aliases: dict[str, str] = {
        "PRESENT": "P",
        "LATE": "L",
        "EXCUSED": "E",
        "ABSENT": "A",
    }
    code = aliases.get(code, code)
    if code not in VALID_STATUSES:
        raise ValueError(
            f"Invalid attendance status '{status}'. Must be one of {VALID_STATUSES} "
            "(Present, Late, Excused, Absent)."
        )
    return code


def add_student(
    students: dict[str, dict[str, str]],
    student_id: str,
    name: str,
    roll_no: str = "",
    department: str = "General",
    email: str = "",
) -> dict[str, str]:
    """Register or update a student record in the students dictionary."""
    sid = student_id.strip().upper()
    if not sid:
        raise ValueError("Student ID cannot be empty.")
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Student name cannot be empty.")

    record: dict[str, str] = {
        "student_id": sid,
        "name": clean_name,
        "roll_no": roll_no.strip() or sid,
        "department": department.strip() or "General",
        "email": email.strip(),
    }
    students[sid] = record
    return record


def record_attendance(
    attendance_records: dict[str, dict[str, str]],
    students: dict[str, dict[str, str]],
    session_date: str,
    statuses: dict[str, str],
    topic: str = "",
    session_topics: dict[str, str] | None = None,
) -> dict[str, str]:
    """Record attendance for a given session date using student_id -> status mappings.

    Args:
        attendance_records: Dictionary mapping YYYY-MM-DD -> {student_id: status_code}.
        students: Dictionary of registered students.
        session_date: Session date string in YYYY-MM-DD format.
        statuses: Dictionary mapping student_id -> status ('P', 'L', 'E', 'A').
        topic: Optional lecture/session topic name.
        session_topics: Optional dictionary mapping YYYY-MM-DD -> topic.

    Returns:
        Normalized {student_id: status_code} dictionary recorded for the date.
    """
    normalized_date = validate_date(session_date)
    day_log: dict[str, str] = attendance_records.get(normalized_date, {}).copy()

    for raw_sid, raw_status in statuses.items():
        sid = raw_sid.strip().upper()
        if sid not in students:
            raise KeyError(f"Unknown student ID '{sid}'. Register the student first.")
        day_log[sid] = normalize_status(raw_status)

    attendance_records[normalized_date] = day_log
    if session_topics is not None and topic.strip():
        session_topics[normalized_date] = topic.strip()

    return day_log


def get_sorted_session_dates(attendance_records: dict[str, dict[str, str]]) -> list[str]:
    """Return a chronologically sorted list of all recorded session dates."""
    return sorted(attendance_records.keys())


def get_student_status_list(
    student_id: str,
    attendance_records: dict[str, dict[str, str]],
    session_dates: list[str] | None = None,
) -> list[str]:
    """Return a student's chronological list of attendance statuses across sessions."""
    sid = student_id.strip().upper()
    dates = session_dates if session_dates is not None else get_sorted_session_dates(attendance_records)
    statuses: list[str] = []
    for dt in dates:
        day_record = attendance_records.get(dt, {})
        if sid in day_record:
            statuses.append(day_record[sid])
    return statuses


def calculate_student_percentage(
    status_list: list[str],
    weights: dict[str, float] | None = None,
) -> float:
    """Compute a single student's attendance percentage from a list of status codes."""
    if not status_list:
        return 0.0
    active_weights = weights or DEFAULT_STATUS_WEIGHTS
    earned_credit = sum(active_weights.get(code, 0.0) for code in status_list)
    return round((earned_credit / len(status_list)) * 100.0, 2)


def calculate_individual_percentages(
    students: dict[str, dict[str, str]],
    attendance_records: dict[str, dict[str, str]],
    weights: dict[str, float] | None = None,
) -> dict[str, float]:
    """Calculate attendance percentage for every student in the class.

    Returns:
        Dictionary mapping student_id -> attendance percentage (0.0 to 100.0).
    """
    session_dates = get_sorted_session_dates(attendance_records)
    percentages: dict[str, float] = {}
    for sid in sorted(students.keys()):
        statuses = get_student_status_list(sid, attendance_records, session_dates)
        percentages[sid] = calculate_student_percentage(statuses, weights=weights)
    return percentages


def calculate_classes_to_recover(
    attended_credits: float,
    total_sessions: int,
    threshold: float,
) -> int:
    """Compute consecutive full-credit sessions needed to reach the threshold percentage.

    Solves (attended_credits + k) / (total_sessions + k) >= threshold / 100 for integer k >= 0.
    """
    if threshold <= 0.0 or total_sessions <= 0:
        return 0
    target = threshold / 100.0
    if target >= 1.0:
        return 0 if math.isclose(attended_credits, total_sessions) else -1
    current = attended_credits / total_sessions
    if current >= target:
        return 0
    needed = (target * total_sessions - attended_credits) / (1.0 - target)
    return max(0, math.ceil(needed - 1e-9))


def get_students_below_threshold(
    students: dict[str, dict[str, str]],
    attendance_records: dict[str, dict[str, str]],
    threshold: float = 75.0,
    weights: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Identify students whose attendance percentage is strictly below threshold.

    Returns:
        A list of dictionaries sorted from lowest attendance % to highest.
    """
    if not 0.0 <= threshold <= 100.0:
        raise ValueError("Threshold must be between 0 and 100.")

    active_weights = weights or DEFAULT_STATUS_WEIGHTS
    session_dates = get_sorted_session_dates(attendance_records)
    percentages = calculate_individual_percentages(students, attendance_records, weights=active_weights)
    flagged: list[dict[str, Any]] = []

    for sid, pct in percentages.items():
        if pct < threshold:
            statuses = get_student_status_list(sid, attendance_records, session_dates)
            credits = sum(active_weights.get(code, 0.0) for code in statuses)
            flagged.append(
                {
                    "student_id": sid,
                    "name": students[sid]["name"],
                    "roll_no": students[sid]["roll_no"],
                    "department": students[sid]["department"],
                    "sessions_recorded": len(statuses),
                    "present_count": statuses.count("P"),
                    "late_count": statuses.count("L"),
                    "excused_count": statuses.count("E"),
                    "absent_count": statuses.count("A"),
                    "attendance_pct": pct,
                    "shortfall_pct": round(threshold - pct, 2),
                    "classes_to_recover": calculate_classes_to_recover(
                        credits, len(statuses), threshold
                    ),
                }
            )

    flagged.sort(key=lambda item: (item["attendance_pct"], item["name"]))
    return flagged


def summarize_class_attendance(
    students: dict[str, dict[str, str]],
    attendance_records: dict[str, dict[str, str]],
    threshold: float = 75.0,
    weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Compute a comprehensive class-level attendance summary dictionary."""
    session_dates = get_sorted_session_dates(attendance_records)
    percentages = calculate_individual_percentages(students, attendance_records, weights=weights)
    below = get_students_below_threshold(
        students, attendance_records, threshold=threshold, weights=weights
    )

    total_students = len(students)
    total_sessions = len(session_dates)
    pct_values: list[float] = list(percentages.values())

    status_totals: dict[str, int] = {code: 0 for code in VALID_STATUSES}
    for dt in session_dates:
        for status in attendance_records[dt].values():
            if status in status_totals:
                status_totals[status] += 1

    if pct_values:
        avg_pct = round(sum(pct_values) / len(pct_values), 2)
        highest_sid = max(percentages, key=lambda sid: percentages[sid])
        lowest_sid = min(percentages, key=lambda sid: percentages[sid])
        highest_student = {
            "student_id": highest_sid,
            "name": students[highest_sid]["name"],
            "attendance_pct": percentages[highest_sid],
        }
        lowest_student = {
            "student_id": lowest_sid,
            "name": students[lowest_sid]["name"],
            "attendance_pct": percentages[lowest_sid],
        }
        above_count = total_students - len(below)
        compliance_rate = round((above_count / total_students) * 100.0, 2) if total_students else 0.0
    else:
        avg_pct = 0.0
        highest_student = None
        lowest_student = None
        above_count = 0
        compliance_rate = 0.0

    return {
        "total_students": total_students,
        "total_sessions": total_sessions,
        "threshold_pct": threshold,
        "class_average_pct": avg_pct,
        "students_above_or_equal_threshold": above_count,
        "students_below_threshold": len(below),
        "compliance_rate_pct": compliance_rate,
        "highest_attendance": highest_student,
        "lowest_attendance": lowest_student,
        "status_totals": status_totals,
        "flagged_student_ids": [item["student_id"] for item in below],
        "session_dates": session_dates,
    }
