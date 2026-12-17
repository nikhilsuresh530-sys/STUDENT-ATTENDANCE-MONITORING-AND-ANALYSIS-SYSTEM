"""Unit tests for the Student Attendance Monitoring and Analysis System."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from attendance_system.data_structures import AtRiskAlertQueue, AttendanceActionStack
from attendance_system.charts import (
    plot_attendance_dashboard,
    plot_daily_attendance_bar,
    plot_individual_attendance_bar,
    plot_status_breakdown_bar,
)
from attendance_system.core import (
    add_student,
    calculate_classes_to_recover,
    calculate_individual_percentages,
    get_students_below_threshold,
    record_attendance,
    summarize_class_attendance,
)
from attendance_system.dataframe_ops import (
    build_attendance_matrix_df,
    build_daily_summary_df,
    build_student_summary_df,
    export_reports_to_csv,
    filter_below_threshold_df,
)
from attendance_system.report_html import generate_html_report
from attendance_system.storage import create_sample_dataset, load_dataset, save_dataset


class AttendanceSystemTests(unittest.TestCase):
    """Verify core Python data structures, Pandas DataFrames, and chart generation."""

    def setUp(self) -> None:
        self.students: dict[str, dict[str, str]] = {}
        add_student(self.students, "S1", "Alice", "R01", "CS")
        add_student(self.students, "S2", "Bob", "R02", "CS")
        add_student(self.students, "S3", "Charlie", "R03", "AI")

        self.records: dict[str, dict[str, str]] = {}
        record_attendance(self.records, self.students, "2026-09-01", {"S1": "P", "S2": "A", "S3": "P"})
        record_attendance(self.records, self.students, "2026-09-02", {"S1": "P", "S2": "P", "S3": "L"})
        record_attendance(self.records, self.students, "2026-09-03", {"S1": "P", "S2": "A", "S3": "E"})
        record_attendance(self.records, self.students, "2026-09-04", {"S1": "P", "S2": "A", "S3": "P"})

    def test_individual_percentages(self) -> None:
        pcts = calculate_individual_percentages(self.students, self.records)
        self.assertEqual(pcts["S1"], 100.0)
        self.assertEqual(pcts["S2"], 25.0)
        # S3: P(1.0) + L(0.75) + E(1.0) + P(1.0) = 3.75 / 4 = 93.75%
        self.assertEqual(pcts["S3"], 93.75)

    def test_students_below_threshold(self) -> None:
        below = get_students_below_threshold(self.students, self.records, threshold=75.0)
        self.assertEqual(len(below), 1)
        self.assertEqual(below[0]["student_id"], "S2")
        self.assertEqual(below[0]["shortfall_pct"], 50.0)
        # S2 has 1/4 = 25%; needs (1+k)/(4+k) >= 0.75 -> 1+k >= 3+0.75k -> 0.25k >= 2 -> k=8
        self.assertEqual(below[0]["classes_to_recover"], 8)

    def test_classes_to_recover_boundary(self) -> None:
        self.assertEqual(calculate_classes_to_recover(3.0, 4, 75.0), 0)
        self.assertEqual(calculate_classes_to_recover(2.0, 4, 75.0), 4)

    def test_class_summary(self) -> None:
        summary = summarize_class_attendance(self.students, self.records, threshold=75.0)
        self.assertEqual(summary["total_students"], 3)
        self.assertEqual(summary["total_sessions"], 4)
        self.assertEqual(summary["students_below_threshold"], 1)
        self.assertEqual(summary["highest_attendance"]["student_id"], "S1")
        self.assertEqual(summary["lowest_attendance"]["student_id"], "S2")

    def test_pandas_dataframes_and_exports(self) -> None:
        matrix_df = build_attendance_matrix_df(self.students, self.records)
        summary_df = build_student_summary_df(self.students, self.records, threshold=75.0)
        below_df = filter_below_threshold_df(summary_df, threshold=75.0)
        daily_df = build_daily_summary_df(self.students, self.records)

        self.assertEqual(len(matrix_df), 3)
        self.assertEqual(len(summary_df), 3)
        self.assertEqual(list(below_df["Student ID"]), ["S2"])
        self.assertEqual(len(daily_df), 4)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            csvs = export_reports_to_csv(tmp_path / "reports", matrix_df, summary_df, below_df, daily_df)
            for path in csvs.values():
                self.assertTrue(path.exists())
                self.assertGreater(path.stat().st_size, 0)

            charts = {
                "individual": plot_individual_attendance_bar(summary_df, tmp_path / "ind.png", threshold=75.0),
                "daily": plot_daily_attendance_bar(daily_df, tmp_path / "daily.png", threshold=75.0),
                "breakdown": plot_status_breakdown_bar(summary_df, tmp_path / "stack.png"),
                "dashboard": plot_attendance_dashboard(summary_df, daily_df, tmp_path / "dash.png", threshold=75.0),
            }
            for cpath in charts.values():
                self.assertTrue(cpath.exists())
                self.assertGreater(cpath.stat().st_size, 1000)

            summary = summarize_class_attendance(self.students, self.records, threshold=75.0)
            html_file = generate_html_report(
                tmp_path / "report.html",
                "Test Course",
                summary,
                {
                    "mean_pct": 72.92,
                    "median_pct": 93.75,
                    "std_pct": 33.97,
                    "above_count": 2,
                    "below_count": 1,
                    "compliance_rate_pct": 66.67,
                },
                summary_df,
                below_df,
                daily_df,
                charts,
            )
            self.assertTrue(html_file.exists())
            self.assertIn("Test Course", html_file.read_text(encoding="utf-8"))

    def test_validation_and_persistence(self) -> None:
        with self.assertRaises(ValueError):
            record_attendance(self.records, self.students, "09-01-2026", {"S1": "P"})
        with self.assertRaises(ValueError):
            record_attendance(self.records, self.students, "2026-09-05", {"S1": "INVALID"})
        with self.assertRaises(KeyError):
            record_attendance(self.records, self.students, "2026-09-05", {"UNKNOWN": "P"})

        sample = create_sample_dataset()
        with tempfile.TemporaryDirectory() as tmp:
            json_path = Path(tmp) / "data.json"
            save_dataset(sample, json_path)
            loaded = load_dataset(json_path)
            self.assertEqual(len(loaded["students"]), 15)
            self.assertEqual(len(loaded["attendance_records"]), 12)

    def test_stack_and_queue_operations(self) -> None:
        stack = AttendanceActionStack()
        self.assertTrue(stack.is_empty())
        stack.push({"action_type": "ADD", "description": "First"})
        stack.push({"action_type": "EDIT", "description": "Second"})
        self.assertEqual(stack.size(), 2)
        self.assertEqual(stack.peek()["description"], "Second")
        self.assertEqual(stack.pop()["description"], "Second")
        self.assertEqual(stack.pop()["description"], "First")
        self.assertTrue(stack.is_empty())
        with self.assertRaises(IndexError):
            stack.pop()

        queue = AtRiskAlertQueue()
        self.assertTrue(queue.is_empty())
        self.assertTrue(queue.enqueue({"student_id": "S2", "name": "Bob", "attendance_pct": 25.0}))
        self.assertFalse(queue.enqueue({"student_id": "S2", "name": "Bob", "attendance_pct": 25.0}))
        self.assertTrue(queue.enqueue({"student_id": "S3", "name": "Charlie", "attendance_pct": 60.0}))
        self.assertEqual(queue.size(), 2)
        self.assertEqual(queue.peek()["student_id"], "S2")
        first = queue.dequeue()
        self.assertEqual(first["student_id"], "S2")
        self.assertEqual(queue.size(), 1)
        self.assertEqual(len(queue.processed_log), 1)
        second = queue.dequeue()
        self.assertEqual(second["student_id"], "S3")
        self.assertTrue(queue.is_empty())
        with self.assertRaises(IndexError):
            queue.dequeue()


if __name__ == "__main__":
    unittest.main()
