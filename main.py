"""Interactive CLI application for Student Attendance Monitoring and Analysis."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from attendance_system.charts import (
    plot_attendance_dashboard,
    plot_daily_attendance_bar,
    plot_individual_attendance_bar,
    plot_status_breakdown_bar,
)
from attendance_system.core import (
    STATUS_LABELS,
    add_student,
    record_attendance,
    summarize_class_attendance,
    validate_date,
)
from attendance_system.dataframe_ops import (
    build_attendance_matrix_df,
    build_daily_summary_df,
    build_student_summary_df,
    compute_pandas_class_stats,
    export_reports_to_csv,
    filter_below_threshold_df,
)
from attendance_system.report_html import generate_html_report
from attendance_system.storage import create_sample_dataset, load_dataset, save_dataset

DEFAULT_DATA_FILE = ROOT_DIR / "data" / "attendance_data.json"
CHARTS_DIR = ROOT_DIR / "outputs" / "charts"
REPORTS_DIR = ROOT_DIR / "outputs" / "reports"


def _load_or_initialize() -> dict[str, Any]:
    """Load existing workspace dataset or initialize from the built-in sample dataset."""
    if DEFAULT_DATA_FILE.exists():
        return load_dataset(DEFAULT_DATA_FILE)
    sample_file = ROOT_DIR / "data" / "sample_attendance.json"
    if sample_file.exists():
        dataset = load_dataset(sample_file)
    else:
        dataset = create_sample_dataset()
    save_dataset(dataset, DEFAULT_DATA_FILE)
    return dataset


def _print_header(dataset: dict[str, Any]) -> None:
    print("\n" + "=" * 72)
    print(f"  STUDENT ATTENDANCE MONITORING SYSTEM  |  {dataset['course_name']}")
    print(
        f"  Students: {len(dataset['students'])}  |  Sessions: {len(dataset['attendance_records'])}"
        f"  |  Threshold: {dataset['threshold_pct']:.1f}%"
    )
    print("=" * 72)


def _handle_view_students(dataset: dict[str, Any]) -> None:
    students = dataset["students"]
    if not students:
        print("\nNo students registered yet.")
        return
    df = pd.DataFrame(list(students.values())).sort_values(by="student_id")
    print("\n--- REGISTERED STUDENTS ---")
    print(df.to_string(index=False))


def _handle_add_student(dataset: dict[str, Any]) -> None:
    print("\n--- ADD / UPDATE STUDENT ---")
    sid = input("Student ID (e.g., STU016): ").strip()
    name = input("Full Name: ").strip()
    roll_no = input("Roll No (optional, press Enter to reuse ID): ").strip()
    dept = input("Department [Computer Science]: ").strip() or "Computer Science"
    email = input("Email (optional): ").strip()

    try:
        record = add_student(
            dataset["students"],
            student_id=sid,
            name=name,
            roll_no=roll_no,
            department=dept,
            email=email,
        )
        save_dataset(dataset, DEFAULT_DATA_FILE)
        print(f"Saved student: {record['student_id']} - {record['name']} ({record['department']})")
    except ValueError as err:
        print(f"Error: {err}")


def _handle_record_attendance(dataset: dict[str, Any]) -> None:
    students = dataset["students"]
    if not students:
        print("\nAdd at least one student before recording attendance.")
        return

    print("\n--- RECORD CLASS ATTENDANCE ---")
    raw_date = input("Session Date (YYYY-MM-DD): ").strip()
    try:
        session_date = validate_date(raw_date)
    except ValueError as err:
        print(f"Error: {err}")
        return

    topic = input("Session Topic (optional): ").strip()
    print("Enter status for each student: P=Present, L=Late, E=Excused, A=Absent (default=P)")

    statuses: dict[str, str] = {}
    for sid in sorted(students.keys()):
        student = students[sid]
        while True:
            entry = input(f"  {sid} ({student['name']}) [P/L/E/A, Enter=P]: ").strip() or "P"
            try:
                statuses[sid] = entry
                record_attendance(
                    {},
                    students,
                    session_date,
                    {sid: entry},
                )
                break
            except ValueError as err:
                print(f"    {err}")

    record_attendance(
        dataset["attendance_records"],
        students,
        session_date=session_date,
        statuses=statuses,
        topic=topic,
        session_topics=dataset["session_topics"],
    )
    save_dataset(dataset, DEFAULT_DATA_FILE)
    print(f"Attendance saved for {session_date} ({len(statuses)} students).")


def _handle_individual_report(dataset: dict[str, Any]) -> None:
    df = build_student_summary_df(
        dataset["students"],
        dataset["attendance_records"],
        threshold=dataset["threshold_pct"],
    )
    print("\n--- INDIVIDUAL ATTENDANCE PERCENTAGES ---")
    if df.empty:
        print("No attendance records found.")
    else:
        print(df.to_string(index=False))


def _handle_below_threshold(dataset: dict[str, Any]) -> None:
    raw = input(
        f"\nEnter attendance threshold % [Enter for {dataset['threshold_pct']:.1f}%]: "
    ).strip()
    threshold = dataset["threshold_pct"]
    if raw:
        try:
            threshold = float(raw)
            if not 0.0 <= threshold <= 100.0:
                raise ValueError
        except ValueError:
            print("Invalid threshold. Please enter a number between 0 and 100.")
            return

    summary_df = build_student_summary_df(
        dataset["students"], dataset["attendance_records"], threshold=threshold
    )
    below_df = filter_below_threshold_df(summary_df, threshold=threshold)
    print(f"\n--- STUDENTS BELOW {threshold:.1f}% THRESHOLD ---")
    if below_df.empty:
        print("Great news! Zero students are below this threshold.")
    else:
        print(
            below_df[
                ["Student ID", "Name", "Department", "Attendance %", "Shortfall %", "Classes to Recover"]
            ].to_string(index=False)
        )


def _handle_class_summary(dataset: dict[str, Any]) -> None:
    threshold = dataset["threshold_pct"]
    summary = summarize_class_attendance(
        dataset["students"], dataset["attendance_records"], threshold=threshold
    )
    student_df = build_student_summary_df(
        dataset["students"], dataset["attendance_records"], threshold=threshold
    )
    stats = compute_pandas_class_stats(student_df, threshold=threshold)
    daily_df = build_daily_summary_df(
        dataset["students"],
        dataset["attendance_records"],
        session_topics=dataset["session_topics"],
    )

    print("\n--- CLASS ATTENDANCE SUMMARY ---")
    print(f"Course                : {dataset['course_name']}")
    print(f"Total Students        : {summary['total_students']}")
    print(f"Total Sessions        : {summary['total_sessions']}")
    print(f"Class Mean / Median   : {stats['mean_pct']:.2f}% / {stats['median_pct']:.2f}%")
    print(f"Std Deviation         : {stats['std_pct']:.2f}%")
    print(f"Meeting >= {threshold:.1f}%     : {stats['above_count']} ({stats['compliance_rate_pct']:.1f}%)")
    print(f"Below {threshold:.1f}%          : {stats['below_count']}")
    if summary["highest_attendance"]:
        hi = summary["highest_attendance"]
        lo = summary["lowest_attendance"]
        print(f"Highest Attendance    : {hi['name']} ({hi['attendance_pct']:.2f}%)")
        print(f"Lowest Attendance     : {lo['name']} ({lo['attendance_pct']:.2f}%)")
    print("Status Counts         :", ", ".join(f"{STATUS_LABELS[k]}={v}" for k, v in summary["status_totals"].items()))

    if not daily_df.empty:
        print("\n--- SESSION-BY-SESSION SUMMARY ---")
        print(daily_df.to_string(index=False))


def _handle_generate_outputs(dataset: dict[str, Any]) -> None:
    students = dataset["students"]
    records = dataset["attendance_records"]
    topics = dataset["session_topics"]
    threshold = dataset["threshold_pct"]
    course_name = dataset["course_name"]

    matrix_df = build_attendance_matrix_df(students, records)
    student_df = build_student_summary_df(students, records, threshold=threshold)
    below_df = filter_below_threshold_df(student_df, threshold=threshold)
    daily_df = build_daily_summary_df(students, records, session_topics=topics)
    class_summary = summarize_class_attendance(students, records, threshold=threshold)
    pandas_stats = compute_pandas_class_stats(student_df, threshold=threshold)

    csv_paths = export_reports_to_csv(REPORTS_DIR, matrix_df, student_df, below_df, daily_df)
    chart_paths = {
        "individual": plot_individual_attendance_bar(
            student_df, CHARTS_DIR / "individual_attendance_bar.png", threshold, course_name
        ),
        "daily": plot_daily_attendance_bar(
            daily_df, CHARTS_DIR / "daily_attendance_trend_bar.png", threshold, course_name
        ),
        "breakdown": plot_status_breakdown_bar(
            student_df, CHARTS_DIR / "status_breakdown_stacked_bar.png", course_name
        ),
        "dashboard": plot_attendance_dashboard(
            student_df, daily_df, CHARTS_DIR / "attendance_dashboard.png", threshold, course_name
        ),
    }
    html_path = generate_html_report(
        REPORTS_DIR / "attendance_report.html",
        course_name,
        class_summary,
        pandas_stats,
        student_df,
        below_df,
        daily_df,
        chart_paths,
    )

    print("\n--- EXPORTED CHARTS, CSVs & EXECUTIVE HTML REPORT ---")
    for label, path in csv_paths.items():
        print(f"  CSV [{label}]   : {path}")
    for label, path in chart_paths.items():
        print(f"  Chart [{label}] : {path}")
    print(f"  HTML Report     : {html_path}")


def _handle_update_threshold(dataset: dict[str, Any]) -> None:
    raw = input(f"\nNew attendance threshold % (current {dataset['threshold_pct']:.1f}%): ").strip()
    try:
        value = float(raw)
        if not 0.0 <= value <= 100.0:
            raise ValueError
        dataset["threshold_pct"] = value
        save_dataset(dataset, DEFAULT_DATA_FILE)
        print(f"Updated default threshold to {value:.1f}%.")
    except ValueError:
        print("Invalid value. Enter a percentage between 0 and 100.")


def main() -> None:
    """Run the interactive attendance management menu loop."""
    dataset = _load_or_initialize()

    actions = {
        "1": _handle_view_students,
        "2": _handle_add_student,
        "3": _handle_record_attendance,
        "4": _handle_individual_report,
        "5": _handle_below_threshold,
        "6": _handle_class_summary,
        "7": _handle_generate_outputs,
        "8": _handle_update_threshold,
    }

    while True:
        _print_header(dataset)
        print("  1. View Registered Students")
        print("  2. Add / Update a Student")
        print("  3. Record Attendance for a Session Date")
        print("  4. View Individual Attendance Percentages (Pandas)")
        print("  5. Identify Students Below Threshold")
        print("  6. Summarize Class Attendance")
        print("  7. Generate Bar Charts, CSVs & HTML Executive Report")
        print("  8. Change Default Threshold (%)")
        print("  9. Reset to Sample Dataset")
        print("  0. Exit")

        choice = input("\nSelect an option [0-9]: ").strip()
        if choice == "0":
            print("Goodbye!")
            break
        if choice == "9":
            dataset = create_sample_dataset()
            save_dataset(dataset, DEFAULT_DATA_FILE)
            print("Dataset reset to sample 15-student classroom data.")
            continue
        handler = actions.get(choice)
        if handler is None:
            print("Invalid choice. Please select a number from 0 to 9.")
        else:
            handler(dataset)


if __name__ == "__main__":
    main()
