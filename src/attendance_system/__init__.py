"""Student Attendance Monitoring and Analysis System."""

from .core import (
    VALID_STATUSES,
    STATUS_LABELS,
    add_student,
    calculate_individual_percentages,
    calculate_classes_to_recover,
    get_students_below_threshold,
    record_attendance,
    summarize_class_attendance,
)
from .dataframe_ops import (
    build_attendance_matrix_df,
    build_daily_summary_df,
    build_student_summary_df,
    export_reports_to_csv,
    filter_below_threshold_df,
)
from .data_structures import AtRiskAlertQueue, AttendanceActionStack
from .charts import (
    plot_attendance_dashboard,
    plot_daily_attendance_bar,
    plot_individual_attendance_bar,
    plot_status_breakdown_bar,
)

__all__ = [
    "VALID_STATUSES",
    "STATUS_LABELS",
    "add_student",
    "record_attendance",
    "calculate_individual_percentages",
    "calculate_classes_to_recover",
    "get_students_below_threshold",
    "summarize_class_attendance",
    "build_attendance_matrix_df",
    "build_student_summary_df",
    "build_daily_summary_df",
    "filter_below_threshold_df",
    "export_reports_to_csv",
    "plot_individual_attendance_bar",
    "plot_daily_attendance_bar",
    "plot_status_breakdown_bar",
    "plot_attendance_dashboard",
    "AttendanceActionStack",
    "AtRiskAlertQueue",
]
