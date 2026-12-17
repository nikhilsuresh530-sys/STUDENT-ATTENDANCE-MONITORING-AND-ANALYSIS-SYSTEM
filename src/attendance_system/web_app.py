"""FastAPI web server for the Student Attendance Monitoring & Analysis System."""

from __future__ import annotations

import copy
from pathlib import Path
import time
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from .charts import (
    plot_attendance_dashboard,
    plot_daily_attendance_bar,
    plot_individual_attendance_bar,
    plot_status_breakdown_bar,
)
from .core import (
    add_student,
    get_students_below_threshold,
    record_attendance,
    summarize_class_attendance,
)
from .data_structures import AtRiskAlertQueue, AttendanceActionStack
from .dataframe_ops import (
    build_attendance_matrix_df,
    build_daily_summary_df,
    build_student_summary_df,
    compute_pandas_class_stats,
    export_reports_to_csv,
    filter_below_threshold_df,
)
from .storage import create_sample_dataset, load_dataset, save_dataset

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parents[1]
DATA_FILE = PROJECT_ROOT / "data" / "attendance_data.json"
CHARTS_DIR = PROJECT_ROOT / "outputs" / "charts"
REPORTS_DIR = PROJECT_ROOT / "outputs" / "reports"
STATIC_INDEX = PACKAGE_DIR / "static" / "index.html"


class StudentPayload(BaseModel):
    student_id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    roll_no: str = ""
    department: str = "Computer Science"
    email: str = ""


class AttendancePayload(BaseModel):
    session_date: str
    topic: str = ""
    statuses: dict[str, str]


class ThresholdPayload(BaseModel):
    threshold_pct: float = Field(..., ge=0.0, le=100.0)


def _load_initial_dataset() -> dict[str, Any]:
    if DATA_FILE.exists():
        return load_dataset(DATA_FILE)
    sample_file = PROJECT_ROOT / "data" / "sample_attendance.json"
    if sample_file.exists():
        dataset = load_dataset(sample_file)
    else:
        dataset = create_sample_dataset()
    save_dataset(dataset, DATA_FILE)
    return dataset


class AttendanceAppState:
    """In-memory state wrapper backed by JSON persistence, Undo Stack, and At-Risk Queue."""

    def __init__(self) -> None:
        self.dataset: dict[str, Any] = _load_initial_dataset()
        self.undo_stack = AttendanceActionStack(max_size=50)
        self.alert_queue = AtRiskAlertQueue()
        self.chart_version: int = int(time.time() * 1000)
        self._sync_artifacts()
        self._seed_queue_from_threshold()

    def _seed_queue_from_threshold(self) -> None:
        flagged = get_students_below_threshold(
            self.dataset["students"],
            self.dataset["attendance_records"],
            threshold=self.dataset["threshold_pct"],
        )
        self.alert_queue.enqueue_many(flagged)

    def _sync_artifacts(self) -> dict[str, Any]:
        students = self.dataset["students"]
        records = self.dataset["attendance_records"]
        topics = self.dataset["session_topics"]
        threshold = self.dataset["threshold_pct"]
        course_name = self.dataset["course_name"]

        matrix_df = build_attendance_matrix_df(students, records)
        student_df = build_student_summary_df(students, records, threshold=threshold)
        below_df = filter_below_threshold_df(student_df, threshold=threshold)
        daily_df = build_daily_summary_df(students, records, session_topics=topics)
        class_summary = summarize_class_attendance(students, records, threshold=threshold)
        pandas_stats = compute_pandas_class_stats(student_df, threshold=threshold)

        export_reports_to_csv(REPORTS_DIR, matrix_df, student_df, below_df, daily_df)
        plot_individual_attendance_bar(
            student_df, CHARTS_DIR / "individual_attendance_bar.png", threshold, course_name
        )
        plot_daily_attendance_bar(
            daily_df, CHARTS_DIR / "daily_attendance_trend_bar.png", threshold, course_name
        )
        plot_status_breakdown_bar(
            student_df, CHARTS_DIR / "status_breakdown_stacked_bar.png", course_name
        )
        plot_attendance_dashboard(
            student_df, daily_df, CHARTS_DIR / "attendance_dashboard.png", threshold, course_name
        )
        self.chart_version = int(time.time() * 1000)

        return {
            "matrix_df": matrix_df,
            "student_df": student_df,
            "below_df": below_df,
            "daily_df": daily_df,
            "class_summary": class_summary,
            "pandas_stats": pandas_stats,
        }

    def snapshot_and_push(self, action_type: str, description: str) -> None:
        self.undo_stack.push(
            {
                "action_type": action_type,
                "description": description,
                "snapshot": copy.deepcopy(self.dataset),
            }
        )

    def build_dashboard_payload(self) -> dict[str, Any]:
        students = self.dataset["students"]
        records = self.dataset["attendance_records"]
        topics = self.dataset["session_topics"]
        threshold = self.dataset["threshold_pct"]

        matrix_df = build_attendance_matrix_df(students, records)
        student_df = build_student_summary_df(students, records, threshold=threshold)
        below_df = filter_below_threshold_df(student_df, threshold=threshold)
        daily_df = build_daily_summary_df(students, records, session_topics=topics)
        class_summary = summarize_class_attendance(students, records, threshold=threshold)
        pandas_stats = compute_pandas_class_stats(student_df, threshold=threshold)

        return {
            "course_name": self.dataset["course_name"],
            "threshold_pct": threshold,
            "chart_version": self.chart_version,
            "class_summary": class_summary,
            "pandas_stats": pandas_stats,
            "students": [students[k] for k in sorted(students.keys())],
            "student_summary": student_df.to_dict(orient="records"),
            "below_threshold": below_df.to_dict(orient="records"),
            "daily_summary": daily_df.to_dict(orient="records"),
            "matrix_columns": list(matrix_df.columns),
            "matrix_rows": matrix_df.to_dict(orient="records"),
            "undo_stack": {
                "size": self.undo_stack.size(),
                "top": {
                    "action_type": self.undo_stack.peek()["action_type"],
                    "description": self.undo_stack.peek()["description"],
                    "timestamp": self.undo_stack.peek()["timestamp"],
                }
                if self.undo_stack.peek()
                else None,
                "items": [
                    {
                        "action_type": item["action_type"],
                        "description": item["description"],
                        "timestamp": item["timestamp"],
                    }
                    for item in self.undo_stack.to_list()
                ],
            },
            "alert_queue": {
                "size": self.alert_queue.size(),
                "front": self.alert_queue.peek(),
                "items": self.alert_queue.to_list(),
                "processed_log": self.alert_queue.processed_log,
            },
        }


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(title="Student Attendance Monitoring & Analysis", version="2.0.0")
    state = AttendanceAppState()
    app.state.attendance = state

    @app.get("/", response_class=HTMLResponse)
    def serve_index() -> HTMLResponse:
        if not STATIC_INDEX.exists():
            raise HTTPException(status_code=500, detail="Frontend template not found.")
        return HTMLResponse(content=STATIC_INDEX.read_text(encoding="utf-8"))

    @app.get("/api/dashboard")
    def get_dashboard() -> dict[str, Any]:
        return state.build_dashboard_payload()

    @app.post("/api/students")
    def create_or_update_student(payload: StudentPayload) -> dict[str, Any]:
        state.snapshot_and_push(
            "ADD_STUDENT", f"Added/updated {payload.student_id.upper()} ({payload.name})"
        )
        try:
            add_student(
                state.dataset["students"],
                student_id=payload.student_id,
                name=payload.name,
                roll_no=payload.roll_no,
                department=payload.department,
                email=payload.email,
            )
        except ValueError as exc:
            state.undo_stack.pop()
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        save_dataset(state.dataset, DATA_FILE)
        state._sync_artifacts()
        return state.build_dashboard_payload()

    @app.post("/api/attendance")
    def submit_attendance(payload: AttendancePayload) -> dict[str, Any]:
        state.snapshot_and_push(
            "RECORD_ATTENDANCE", f"Recorded attendance for {payload.session_date}"
        )
        try:
            record_attendance(
                state.dataset["attendance_records"],
                state.dataset["students"],
                session_date=payload.session_date,
                statuses=payload.statuses,
                topic=payload.topic,
                session_topics=state.dataset["session_topics"],
            )
        except (ValueError, KeyError) as exc:
            state.undo_stack.pop()
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        save_dataset(state.dataset, DATA_FILE)
        state._sync_artifacts()
        state._seed_queue_from_threshold()
        return state.build_dashboard_payload()

    @app.post("/api/threshold")
    def update_threshold(payload: ThresholdPayload) -> dict[str, Any]:
        state.snapshot_and_push(
            "UPDATE_THRESHOLD", f"Changed threshold to {payload.threshold_pct:.1f}%"
        )
        state.dataset["threshold_pct"] = payload.threshold_pct
        save_dataset(state.dataset, DATA_FILE)
        state._sync_artifacts()
        state.alert_queue.clear()
        state._seed_queue_from_threshold()
        return state.build_dashboard_payload()

    @app.post("/api/stack/undo")
    def undo_last_action() -> dict[str, Any]:
        if state.undo_stack.is_empty():
            raise HTTPException(status_code=400, detail="Undo stack is empty.")
        popped = state.undo_stack.pop()
        state.dataset = popped["snapshot"]
        save_dataset(state.dataset, DATA_FILE)
        state._sync_artifacts()
        state.alert_queue.clear()
        state._seed_queue_from_threshold()
        result = state.build_dashboard_payload()
        result["undone_action"] = popped["description"]
        return result

    @app.post("/api/queue/enqueue-at-risk")
    def enqueue_at_risk_students() -> dict[str, Any]:
        flagged = get_students_below_threshold(
            state.dataset["students"],
            state.dataset["attendance_records"],
            threshold=state.dataset["threshold_pct"],
        )
        added = state.alert_queue.enqueue_many(flagged)
        result = state.build_dashboard_payload()
        result["enqueued_count"] = added
        return result

    @app.post("/api/queue/dequeue")
    def dequeue_next_student() -> dict[str, Any]:
        if state.alert_queue.is_empty():
            raise HTTPException(status_code=400, detail="At-risk follow-up queue is empty.")
        processed = state.alert_queue.dequeue()
        result = state.build_dashboard_payload()
        result["processed_student"] = processed
        return result

    @app.post("/api/queue/clear")
    def clear_queue() -> dict[str, Any]:
        state.alert_queue.clear()
        return state.build_dashboard_payload()

    @app.post("/api/reset-sample")
    def reset_sample() -> dict[str, Any]:
        state.snapshot_and_push("RESET_SAMPLE", "Reset dataset to sample 15-student classroom")
        state.dataset = create_sample_dataset()
        save_dataset(state.dataset, DATA_FILE)
        state._sync_artifacts()
        state.alert_queue.clear()
        state._seed_queue_from_threshold()
        return state.build_dashboard_payload()

    @app.get("/charts/{chart_name}")
    def get_chart(chart_name: str) -> FileResponse:
        allowed = {
            "individual_attendance_bar.png",
            "daily_attendance_trend_bar.png",
            "status_breakdown_stacked_bar.png",
            "attendance_dashboard.png",
        }
        if chart_name not in allowed:
            raise HTTPException(status_code=404, detail="Chart not found.")
        file_path = CHARTS_DIR / chart_name
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Chart not generated yet.")
        return FileResponse(file_path, media_type="image/png")

    @app.get("/api/export/{report_name}")
    def download_csv(report_name: str) -> FileResponse:
        allowed = {
            "student_summary.csv",
            "students_below_threshold.csv",
            "daily_attendance_summary.csv",
            "attendance_matrix.csv",
        }
        if report_name not in allowed:
            raise HTTPException(status_code=404, detail="Report not found.")
        file_path = REPORTS_DIR / report_name
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Report file missing.")
        return FileResponse(file_path, media_type="text/csv", filename=report_name)

    return app


app = create_app()
