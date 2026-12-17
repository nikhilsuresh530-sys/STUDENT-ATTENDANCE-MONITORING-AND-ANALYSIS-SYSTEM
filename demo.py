"""One-click automated demo that runs the full attendance pipeline and generates all outputs."""

from __future__ import annotations

import sys
from pathlib import Path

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
from attendance_system.core import summarize_class_attendance
from attendance_system.dataframe_ops import (
    build_attendance_matrix_df,
    build_daily_summary_df,
    build_student_summary_df,
    compute_pandas_class_stats,
    export_reports_to_csv,
    filter_below_threshold_df,
)
from attendance_system.report_html import generate_html_report
from attendance_system.storage import create_sample_dataset, save_dataset


def run_demo() -> None:
    """Execute the end-to-end attendance analysis pipeline on the sample dataset."""
    data_path = ROOT_DIR / "data" / "sample_attendance.json"
    charts_dir = ROOT_DIR / "outputs" / "charts"
    reports_dir = ROOT_DIR / "outputs" / "reports"

    dataset = create_sample_dataset()
    save_dataset(dataset, data_path)

    students = dataset["students"]
    attendance_records = dataset["attendance_records"]
    session_topics = dataset["session_topics"]
    threshold = dataset["threshold_pct"]
    course_name = dataset["course_name"]

    matrix_df = build_attendance_matrix_df(students, attendance_records)
    student_summary_df = build_student_summary_df(students, attendance_records, threshold=threshold)
    below_df = filter_below_threshold_df(student_summary_df, threshold=threshold)
    daily_df = build_daily_summary_df(students, attendance_records, session_topics=session_topics)

    class_summary = summarize_class_attendance(students, attendance_records, threshold=threshold)
    pandas_stats = compute_pandas_class_stats(student_summary_df, threshold=threshold)

    csv_paths = export_reports_to_csv(
        reports_dir, matrix_df, student_summary_df, below_df, daily_df
    )

    chart_paths = {
        "individual": plot_individual_attendance_bar(
            student_summary_df,
            charts_dir / "individual_attendance_bar.png",
            threshold=threshold,
            course_name=course_name,
        ),
        "daily": plot_daily_attendance_bar(
            daily_df,
            charts_dir / "daily_attendance_trend_bar.png",
            threshold=threshold,
            course_name=course_name,
        ),
        "breakdown": plot_status_breakdown_bar(
            student_summary_df,
            charts_dir / "status_breakdown_stacked_bar.png",
            course_name=course_name,
        ),
        "dashboard": plot_attendance_dashboard(
            student_summary_df,
            daily_df,
            charts_dir / "attendance_dashboard.png",
            threshold=threshold,
            course_name=course_name,
        ),
    }

    html_path = generate_html_report(
        reports_dir / "attendance_report.html",
        course_name=course_name,
        class_summary=class_summary,
        pandas_stats=pandas_stats,
        student_summary_df=student_summary_df,
        below_threshold_df=below_df,
        daily_summary_df=daily_df,
        chart_paths=chart_paths,
    )

    print("=" * 78)
    print(f" {course_name} — ATTENDANCE MONITORING & ANALYSIS DEMO")
    print("=" * 78)
    print(f"Total Students         : {class_summary['total_students']}")
    print(f"Total Sessions         : {class_summary['total_sessions']}")
    print(f"Threshold Policy       : {threshold:.1f}%")
    print(f"Class Average          : {pandas_stats['mean_pct']:.2f}% (Median: {pandas_stats['median_pct']:.2f}%)")
    print(f"Compliance Rate        : {pandas_stats['compliance_rate_pct']:.1f}% ({pandas_stats['above_count']}/{class_summary['total_students']})")
    if class_summary["highest_attendance"]:
        hi = class_summary["highest_attendance"]
        lo = class_summary["lowest_attendance"]
        print(f"Highest Attendance     : {hi['name']} ({hi['attendance_pct']:.2f}%)")
        print(f"Lowest Attendance      : {lo['name']} ({lo['attendance_pct']:.2f}%)")

    print("\n--- INDIVIDUAL STUDENT SUMMARY (PANDAS DATAFRAME) ---")
    print(student_summary_df.to_string(index=False))

    print(f"\n--- STUDENTS BELOW {threshold:.1f}% THRESHOLD ---")
    if below_df.empty:
        print("All students meet the attendance threshold.")
    else:
        print(below_df[["Student ID", "Name", "Attendance %", "Shortfall %", "Classes to Recover"]].to_string(index=False))

    print("\n--- GENERATED ARTIFACTS ---")
    print(f"Dataset JSON : {data_path}")
    for key, path in csv_paths.items():
        print(f"CSV ({key}): {path}")
    for key, path in chart_paths.items():
        print(f"Chart ({key}): {path}")
    print(f"HTML Report  : {html_path}")


if __name__ == "__main__":
    run_demo()
