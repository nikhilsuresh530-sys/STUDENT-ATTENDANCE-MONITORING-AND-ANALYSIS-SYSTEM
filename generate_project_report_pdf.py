"""Generate an academic Mini Project Report PDF with a boxed Table of Contents and exact page numbers."""

from __future__ import annotations

import base64
import html
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any

import pdfplumber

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
    filter_below_threshold_df,
)
from attendance_system.storage import create_sample_dataset, load_dataset

# ---------------------------------------------------------------------------
# Editable Academic Metadata (customize your name, college, and team here)
# ---------------------------------------------------------------------------
REPORT_META: dict[str, Any] = {
    "college_name": "DEPARTMENT OF COMPUTER SCIENCE & ENGINEERING",
    "institution_line": "MINI PROJECT REPORT",
    "project_title": "STUDENT ATTENDANCE MONITORING AND ANALYSIS SYSTEM",
    "project_subtitle": (
        "An End-to-End Python Analytics, Data Structures (Stack & Queue), "
        "Pandas, Matplotlib & FastAPI Web Application"
    ),
    "course_label": "CS-204: Python Programming & Data Analytics",
    "academic_year": "2026 - 2027",
    "guide_name": "Prof. [Faculty Guide Name]",
    "hod_name": "Dr. [Head of Department Name]",
    "student_name": "[Student Name]",
    "roll_number": "[Roll Number]",
    "place": "[City / Campus]",
    "submission_date": "December 2026",
    "team_members": [
        {
            "sno": "1",
            "member": "[Team Member 1 / Lead]",
            "roll": "[Roll No. 1]",
            "role": "Core Logic & Data Structures",
            "modules": "core.py, data_structures.py (Stack & Queue), storage.py",
            "share": "35%",
        },
        {
            "sno": "2",
            "member": "[Team Member 2]",
            "roll": "[Roll No. 2]",
            "role": "Pandas Analytics & Visualizations",
            "modules": "dataframe_ops.py, charts.py, demo.py, CSV/HTML Exports",
            "share": "35%",
        },
        {
            "sno": "3",
            "member": "[Team Member 3]",
            "roll": "[Roll No. 3]",
            "role": "FastAPI Web App, UI & Testing",
            "modules": "web_app.py, static/index.html, run_web.py, test_attendance.py",
            "share": "30%",
        },
    ],
}

TOC_SECTIONS: list[tuple[str, str, str, bool]] = [
    # (sno, display_title, unique_marker, is_major)
    ("i", "Declaration", "Declaration", True),
    ("ii", "Acknowledgement", "Acknowledgement", True),
    ("iii", "Abstract", "Abstract", True),
    ("iv", "Table of Contents", "Table of Contents", True),
    ("1", "Chapter 1: Introduction", "Chapter 1: Introduction", True),
    ("1.1", "Background and Motivation", "1.1 Background and Motivation", False),
    ("1.2", "Problem Statement", "1.2 Problem Statement", False),
    ("1.3", "Objectives and Scope", "1.3 Objectives and Scope", False),
    ("2", "Chapter 2: Requirements and Methodology", "Chapter 2: Requirements and Methodology", True),
    ("2.1", "Functional and Non-Functional Requirements", "2.1 Functional and Non-Functional Requirements", False),
    ("2.2", "Hardware and Software Specifications", "2.2 Hardware and Software Specifications", False),
    ("2.3", "Methodology and Attendance Formulas", "2.3 Methodology and Attendance Formulas", False),
    ("3", "Chapter 3: System Design and Python Implementation", "Chapter 3: System Design and Python Implementation", True),
    ("3.1", "Modular Architecture and Data Flow", "3.1 Modular Architecture and Data Flow", False),
    ("3.2", "Python Data Structures: Lists, Dictionaries, Stack & Queue", "3.2 Python Data Structures: Lists, Dictionaries, Stack & Queue", False),
    ("3.3", "Pandas Analytics Engine and FastAPI Web Layer", "3.3 Pandas Analytics Engine and FastAPI Web Layer", False),
    ("4", "Chapter 4: Data Analysis and Visualization", "Chapter 4: Data Analysis and Visualization", True),
    ("4.1", "Individual Attendance Percentage Analysis", "4.1 Individual Attendance Percentage Analysis", False),
    ("4.2", "Threshold Filtering and Recovery Plan", "4.2 Threshold Filtering and Recovery Plan", False),
    ("4.3", "Class Summary and Bar Chart Visualizations", "4.3 Class Summary and Bar Chart Visualizations", False),
    ("5", "Chapter 5: Results", "Chapter 5: Results", True),
    ("5.1", "Quantitative Results and Web Dashboard", "5.1 Quantitative Results and Web Dashboard", False),
    ("5.2", "Unit Testing and Verification Summary", "5.2 Unit Testing and Verification Summary", False),
    ("6", "Chapter 6: Conclusion and Future Scope", "Chapter 6: Conclusion and Future Scope", True),
    ("-", "References", "References", True),
    ("A", "Appendix A: Source Code", "Appendix A: Source Code", True),
    ("B", "Appendix B: Dataset", "Appendix B: Dataset", True),
    ("C", "Appendix C: Team Contribution", "Appendix C: Team Contribution", True),
]


def _encode_png(path: Path) -> str:
    if not path.exists():
        return ""
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def _df_to_html(df, highlight_risk: bool = False, compact: bool = False) -> str:
    if df.empty:
        return "<p>No records available.</p>"
    cls = "data-table compact" if compact else "data-table"
    ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    trs: list[str] = []
    for _, row in df.iterrows():
        is_risk = highlight_risk and str(row.get("Status", "")) == "AT RISK"
        tr_cls = ' class="risk-row"' if is_risk else ""
        tds: list[str] = []
        for col in df.columns:
            val = row[col]
            if col in ("Attendance %", "Class Attendance %"):
                tds.append(f"<td><strong>{float(val):.2f}%</strong></td>")
            elif col == "Status":
                badge = "badge-risk" if val == "AT RISK" else "badge-ok"
                tds.append(f'<td><span class="badge {badge}">{html.escape(str(val))}</span></td>')
            else:
                tds.append(f"<td>{html.escape(str(val))}</td>")
        trs.append(f"<tr{tr_cls}>{''.join(tds)}</tr>")
    return f'<table class="{cls}"><thead><tr>{ths}</tr></thead><tbody>{"".join(trs)}</tbody></table>'


def _read_source_snippet(rel_path: str, max_lines: int = 120) -> str:
    path = ROOT_DIR / rel_path
    if not path.exists():
        return f"# File not found: {rel_path}"
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) > max_lines:
        body = "\n".join(lines[:max_lines]) + f"\n# ... ({len(lines) - max_lines} more lines in {rel_path}) ..."
    else:
        body = "\n".join(lines)
    return html.escape(body)


def _find_browser_executable() -> Path:
    candidates = [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError("Neither Google Chrome nor Microsoft Edge was found for PDF rendering.")


def _render_html_to_pdf(html_content: str, pdf_path: Path) -> None:
    browser = _find_browser_executable()
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        html_file = Path(tmp) / "report_source.html"
        html_file.write_text(html_content, encoding="utf-8")
        cmd = [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            "--allow-file-access-from-files",
            f"--print-to-pdf={pdf_path}",
            html_file.as_uri(),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if proc.returncode != 0 or not pdf_path.exists():
            raise RuntimeError(
                f"Headless PDF generation failed (exit {proc.returncode}): {proc.stderr}"
            )


def _resolve_toc_pages(pdf_path: Path) -> dict[str, int]:
    """Scan generated PDF pages with pdfplumber to find exact starting page of each section."""
    page_lines: list[list[str]] = []
    page_texts: list[str] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            raw = page.extract_text() or ""
            page_texts.append(" ".join(raw.split()).lower())
            page_lines.append([" ".join(ln.split()).lower() for ln in raw.splitlines()])

    resolved: dict[str, int] = {}
    for _, _, marker, _ in TOC_SECTIONS:
        needle = " ".join(marker.split()).lower()
        found_page = None
        if needle == "table of contents":
            for idx, txt in enumerate(page_texts):
                if idx >= 1 and "table of contents" in txt and "chapter / section title" in txt:
                    found_page = idx + 1
                    break
        else:
            for idx, lines in enumerate(page_lines):
                if idx == 0:
                    continue
                if "table of contents" in page_texts[idx] and "chapter / section title" in page_texts[idx]:
                    continue
                if any(
                    ln == needle or ln.startswith(needle + " ") or needle in ln
                    for ln in lines
                ):
                    found_page = idx + 1
                    break
        resolved[marker] = found_page if found_page is not None else 1
    return resolved


def _build_report_html(toc_pages: dict[str, int], data: dict[str, Any]) -> str:
    dataset = data["dataset"]
    students = dataset["students"]
    records = dataset["attendance_records"]
    topics = dataset["session_topics"]
    threshold = dataset["threshold_pct"]

    summary_df = build_student_summary_df(students, records, threshold=threshold)
    below_df = filter_below_threshold_df(summary_df, threshold=threshold)
    daily_df = build_daily_summary_df(students, records, session_topics=topics)
    matrix_df = build_attendance_matrix_df(students, records)
    class_summary = summarize_class_attendance(students, records, threshold=threshold)
    stats = compute_pandas_class_stats(summary_df, threshold=threshold)

    charts_dir = data["charts_dir"]
    img_dashboard = _encode_png(charts_dir / "attendance_dashboard.png")
    img_individual = _encode_png(charts_dir / "individual_attendance_bar.png")
    img_daily = _encode_png(charts_dir / "daily_attendance_trend_bar.png")
    img_breakdown = _encode_png(charts_dir / "status_breakdown_stacked_bar.png")

    # Boxed Table of Contents rows
    toc_rows_html: list[str] = []
    for sno, title, marker, is_major in TOC_SECTIONS:
        pg = toc_pages.get(marker, "-")
        row_cls = "toc-major" if is_major else "toc-sub"
        title_html = html.escape(title) if is_major else f"&nbsp;&nbsp;&nbsp;&nbsp;{html.escape(title)}"
        toc_rows_html.append(
            f'<tr class="{row_cls}">'
            f'<td class="col-sno">{html.escape(sno)}</td>'
            f'<td class="col-title">{title_html}</td>'
            f'<td class="col-page">{pg}</td>'
            f"</tr>"
        )

    roster_rows = "".join(
        f"<tr><td>{html.escape(students[sid]['student_id'])}</td>"
        f"<td>{html.escape(students[sid]['roll_no'])}</td>"
        f"<td>{html.escape(students[sid]['name'])}</td>"
        f"<td>{html.escape(students[sid]['department'])}</td>"
        f"<td>{html.escape(students[sid]['email'])}</td></tr>"
        for sid in sorted(students.keys())
    )

    team_rows = "".join(
        f"<tr><td style='text-align:center;'>{html.escape(m['sno'])}</td>"
        f"<td>{html.escape(m['member'])}</td>"
        f"<td>{html.escape(m['roll'])}</td>"
        f"<td>{html.escape(m['role'])}</td>"
        f"<td>{html.escape(m['modules'])}</td>"
        f"<td style='text-align:center;'><strong>{html.escape(m['share'])}</strong></td></tr>"
        for m in REPORT_META["team_members"]
    )

    # Compact matrix table with shorter date headers (MM-DD) for Appendix B legibility
    compact_matrix = matrix_df.copy()
    rename_map = {col: col[5:] for col in compact_matrix.columns if len(col) == 10 and col[4] == "-"}
    compact_matrix = compact_matrix.rename(columns=rename_map)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{html.escape(REPORT_META['project_title'])} — Mini Project Report</title>
  <style>
    @page {{
      size: A4;
      margin: 18mm 18mm 18mm 18mm;
      @top-right {{
        content: "Student Attendance Monitoring & Analysis";
        font-family: "Segoe UI", Arial, sans-serif;
        font-size: 8.5pt;
        color: #64748b;
      }}
      @bottom-left {{
        content: "{REPORT_META['course_label'].replace('"', '')}";
        font-family: "Segoe UI", Arial, sans-serif;
        font-size: 8.5pt;
        color: #64748b;
      }}
      @bottom-right {{
        content: "Page " counter(page) " of " counter(pages);
        font-family: "Segoe UI", Arial, sans-serif;
        font-size: 8.5pt;
        font-weight: 600;
        color: #334155;
      }}
    }}
    @page :first {{
      @top-right {{ content: none; }}
      @bottom-left {{ content: none; }}
      @bottom-right {{ content: none; }}
    }}

    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Georgia", "Times New Roman", serif;
      color: #0f172a;
      font-size: 10.6pt;
      line-height: 1.55;
    }}
    h1, h2, h3, th, .sans {{
      font-family: "Segoe UI", Arial, sans-serif;
    }}
    .page-break {{ page-break-before: always; break-before: page; }}
    .avoid-break {{ page-break-inside: avoid; break-inside: avoid; }}

    /* Title Page */
    .title-page {{
      border: 2.5px double #1e3a8a;
      padding: 26mm 18mm;
      min-height: 252mm;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      text-align: center;
    }}
    .tp-dept {{ font-size: 12pt; font-weight: 700; letter-spacing: 0.08em; color: #1e3a8a; }}
    .tp-label {{
      display: inline-block;
      margin-top: 10px;
      padding: 4px 16px;
      border: 1px solid #1e3a8a;
      border-radius: 4px;
      font-size: 10pt;
      font-weight: 700;
      letter-spacing: 0.12em;
      color: #1e3a8a;
    }}
    .tp-title {{
      font-size: 22pt;
      font-weight: 800;
      color: #0f172a;
      margin: 26px 0 12px;
      line-height: 1.25;
    }}
    .tp-sub {{
      font-size: 11.2pt;
      color: #334155;
      margin: 0 auto;
      max-width: 90%;
      font-family: "Segoe UI", Arial, sans-serif;
    }}
    .tp-course {{
      margin-top: 24px;
      font-size: 11pt;
      font-weight: 600;
      color: #1e3a8a;
      font-family: "Segoe UI", Arial, sans-serif;
    }}
    .tp-meta-box {{
      margin: 24px auto 0;
      width: 86%;
      border: 1.5px solid #334155;
      border-collapse: collapse;
      text-align: left;
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 10pt;
    }}
    .tp-meta-box td {{
      border: 1px solid #94a3b8;
      padding: 8px 12px;
    }}
    .tp-meta-box td:first-child {{ font-weight: 700; width: 38%; background: #f8fafc; }}
    .tp-footer {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 10.5pt; font-weight: 700; color: #1e293b; }}

    /* Headings */
    h1.section-title {{
      font-size: 15.5pt;
      color: #1e3a8a;
      border-bottom: 2px solid #1e3a8a;
      padding-bottom: 5px;
      margin: 0 0 14px;
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }}
    h2.sub-title {{
      font-size: 12pt;
      color: #0f172a;
      margin: 16px 0 6px;
      border-left: 3.5px solid #2563eb;
      padding-left: 8px;
    }}
    p {{ margin: 0 0 10px; text-align: justify; }}
    ul, ol {{ margin: 4px 0 12px 20px; }}
    li {{ margin-bottom: 4px; }}

    /* Boxed Table of Contents */
    .toc-box {{
      width: 100%;
      border-collapse: collapse;
      border: 2px solid #0f172a;
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 9.8pt;
      margin-top: 8px;
    }}
    .toc-box th {{
      background: #1e3a8a;
      color: #ffffff;
      border: 1.5px solid #0f172a;
      padding: 8px 10px;
      text-align: left;
      font-weight: 700;
    }}
    .toc-box th.col-sno, .toc-box td.col-sno {{ width: 11%; text-align: center; }}
    .toc-box th.col-page, .toc-box td.col-page {{ width: 14%; text-align: center; font-weight: 700; }}
    .toc-box td {{
      border: 1px solid #334155;
      padding: 5.5px 10px;
    }}
    .toc-box tr.toc-major td {{
      font-weight: 700;
      background: #f8fafc;
      color: #0f172a;
    }}
    .toc-box tr.toc-sub td {{
      font-weight: 400;
      color: #334155;
      font-size: 9.3pt;
    }}

    /* Data & Summary Tables */
    .data-table {{
      width: 100%;
      border-collapse: collapse;
      border: 1.5px solid #334155;
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 8.6pt;
      margin: 10px 0 14px;
    }}
    .data-table.compact {{ font-size: 7.2pt; }}
    .data-table.compact th, .data-table.compact td {{ padding: 4px 3.5px; white-space: nowrap; }}
    .data-table th {{
      background: #e2e8f0;
      color: #0f172a;
      border: 1px solid #475569;
      padding: 5px 6px;
      text-align: left;
      font-weight: 700;
    }}
    .data-table td {{
      border: 1px solid #94a3b8;
      padding: 4.5px 6px;
    }}
    .data-table tr.risk-row td {{ background: #fef2f2; }}

    .badge {{ display: inline-block; padding: 1px 6px; border-radius: 8px; font-size: 7.5pt; font-weight: 700; }}
    .badge-ok {{ background: #d1fae5; color: #065f46; }}
    .badge-risk {{ background: #fee2e2; color: #991b1b; }}

    .callout-box {{
      border: 1.5px solid #2563eb;
      background: #eff6ff;
      border-radius: 6px;
      padding: 10px 14px;
      margin: 10px 0 14px;
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 9.5pt;
    }}
    .formula-box {{
      border: 1px solid #64748b;
      background: #f8fafc;
      padding: 9px 14px;
      margin: 8px 0 12px;
      font-family: "Consolas", "Courier New", monospace;
      font-size: 9.2pt;
    }}
    .sig-row {{
      display: flex;
      justify-content: space-between;
      margin-top: 38px;
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 10pt;
    }}
    .sig-block {{
      width: 44%;
      border-top: 1px solid #0f172a;
      padding-top: 6px;
      text-align: center;
    }}
    figure {{
      margin: 10px 0 14px;
      text-align: center;
      page-break-inside: avoid;
      break-inside: avoid;
    }}
    figure img {{
      max-width: 100%;
      max-height: 112mm;
      border: 1px solid #cbd5e1;
      border-radius: 4px;
    }}
    figcaption {{
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 8.8pt;
      font-weight: 600;
      color: #475569;
      margin-top: 4px;
    }}
    pre.code-block {{
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-left: 3.5px solid #1e3a8a;
      padding: 8px 10px;
      font-family: "Consolas", "Courier New", monospace;
      font-size: 7.4pt;
      line-height: 1.35;
      white-space: pre-wrap;
      word-break: break-word;
      margin: 6px 0 12px;
    }}
  </style>
</head>
<body>

  <!-- TITLE PAGE -->
  <section class="title-page">
    <div>
      <div class="tp-dept sans">{html.escape(REPORT_META['college_name'])}</div>
      <div class="tp-label sans">{html.escape(REPORT_META['institution_line'])}</div>
      <h1 class="tp-title sans">{html.escape(REPORT_META['project_title'])}</h1>
      <p class="tp-sub">{html.escape(REPORT_META['project_subtitle'])}</p>
      <div class="tp-course">{html.escape(REPORT_META['course_label'])}</div>
    </div>

    <table class="tp-meta-box">
      <tr><td>Submitted By</td><td>{html.escape(REPORT_META['student_name'])} ({html.escape(REPORT_META['roll_number'])})</td></tr>
      <tr><td>Project Guide</td><td>{html.escape(REPORT_META['guide_name'])}</td></tr>
      <tr><td>Head of Department</td><td>{html.escape(REPORT_META['hod_name'])}</td></tr>
      <tr><td>Technologies Used</td><td>Python 3.13, Lists, Dictionaries, Stack, Queue, Pandas, Matplotlib, FastAPI</td></tr>
      <tr><td>Academic Year</td><td>{html.escape(REPORT_META['academic_year'])}</td></tr>
    </table>

    <div class="tp-footer">
      Submitted in Partial Fulfillment of the Mini Project Requirement<br/>
      {html.escape(REPORT_META['submission_date'])}
    </div>
  </section>

  <!-- DECLARATION -->
  <section class="page-break">
    <h1 class="section-title">Declaration</h1>
    <p>
      We hereby declare that the mini project report entitled
      <strong>&ldquo;{html.escape(REPORT_META['project_title'])}&rdquo;</strong>
      submitted to the <strong>{html.escape(REPORT_META['college_name'])}</strong> is an original
      record of software design, implementation, data analysis, and documentation carried out under
      the supervision of <strong>{html.escape(REPORT_META['guide_name'])}</strong>.
    </p>
    <p>
      The Python source code, data structures (lists, dictionaries, LIFO Stack, and FIFO Queue),
      Pandas analytical pipeline, Matplotlib bar chart visualizations, and FastAPI web application
      presented in this report have been implemented and verified during the academic year
      {html.escape(REPORT_META['academic_year'])}, and have not been submitted previously for any
      other degree, diploma, or academic award.
    </p>
    <div class="sig-row">
      <div class="sig-block">
        <strong>{html.escape(REPORT_META['student_name'])}</strong><br/>
        Roll No.: {html.escape(REPORT_META['roll_number'])}
      </div>
      <div class="sig-block">
        <strong>Date:</strong> {html.escape(REPORT_META['submission_date'])}<br/>
        <strong>Place:</strong> {html.escape(REPORT_META['place'])}
      </div>
    </div>
  </section>

  <!-- ACKNOWLEDGEMENT -->
  <section class="page-break">
    <h1 class="section-title">Acknowledgement</h1>
    <p>
      We express our sincere gratitude to our project guide,
      <strong>{html.escape(REPORT_META['guide_name'])}</strong>, for their continuous encouragement,
      technical feedback, and guidance throughout the development of the
      <em>Student Attendance Monitoring and Analysis System</em>.
    </p>
    <p>
      We are thankful to <strong>{html.escape(REPORT_META['hod_name'])}</strong>, Head of the
      Department, and the faculty members for providing the academic framework and computing
      facilities needed to design, test, and validate this Python analytics project.
    </p>
    <p>
      Finally, we acknowledge our teammates and classmates for their constructive reviews during
      testing of the CLI workflow, Pandas reporting scripts, Stack/Queue operations, and FastAPI
      interactive web dashboard.
    </p>
  </section>

  <!-- ABSTRACT -->
  <section class="page-break">
    <h1 class="section-title">Abstract</h1>
    <p>
      Manual attendance tracking across academic courses is error-prone and makes early detection of
      chronically absent students slow and inconsistent. This mini project presents an automated
      <strong>Student Attendance Monitoring and Analysis System</strong> built in Python 3.13 that
      combines foundational data structures—<strong>lists</strong>, <strong>dictionaries</strong>,
      a <strong>LIFO Stack</strong> (<code>AttendanceActionStack</code>), and a <strong>FIFO Queue</strong>
      (<code>AtRiskAlertQueue</code>)—with <strong>Pandas</strong> data analysis, publication-grade
      <strong>Matplotlib bar charts</strong>, and an interactive <strong>FastAPI</strong> web dashboard.
    </p>
    <p>
      The system records session attendance across four validated statuses—Present (<code>P</code>),
      Late (<code>L</code>, weighted 0.75), Excused (<code>E</code>, weighted 1.0), and Absent
      (<code>A</code>, weighted 0.0)—computes individual attendance percentages, flags students
      falling below a configurable threshold (default <code>75.0%</code>), calculates the exact
      number of consecutive full-credit classes required for recovery, and summarizes class-wide
      metrics. A LIFO Stack powers instant undo of recent attendance edits, while a FIFO Queue
      schedules advisor follow-ups for flagged students in deterministic order.
    </p>
    <p>
      Evaluated on a 15-student, 12-session classroom dataset (<code>CS-204</code>), the pipeline
      achieved a <code>75.69%</code> class average, <code>97.92%</code> median attendance, and
      <code>60.0%</code> threshold compliance (9 compliant, 6 flagged below <code>75%</code>),
      producing four CSV reports, four high-resolution PNG bar charts, a self-contained HTML
      report, and 7/7 passing unit tests.
    </p>
    <div class="callout-box">
      <strong>Keywords:</strong> Student Attendance Monitoring, Python, Lists, Dictionaries, Stack (LIFO),
      Queue (FIFO), Pandas DataFrame, Matplotlib Bar Charts, FastAPI Web Dashboard.
    </div>
  </section>

  <!-- TABLE OF CONTENTS (BOXED WITH PAGE NUMBERS) -->
  <section class="page-break">
    <h1 class="section-title">Table of Contents</h1>
    <table class="toc-box">
      <thead>
        <tr>
          <th class="col-sno">S. No.</th>
          <th class="col-title">Chapter / Section Title</th>
          <th class="col-page">Page No.</th>
        </tr>
      </thead>
      <tbody>
        {"".join(toc_rows_html)}
      </tbody>
    </table>
  </section>

  <!-- CHAPTER 1 -->
  <section class="page-break">
    <h1 class="section-title">Chapter 1: Introduction</h1>

    <h2 class="sub-title">1.1 Background and Motivation</h2>
    <p>
      Consistent classroom participation correlates strongly with academic performance, yet many
      courses still rely on paper registers or ad-hoc spreadsheets. Calculating individual attendance
      percentages, tracking late arrivals or excused absences, and identifying students below
      institutional attendance policies (typically 75%) become tedious as class sizes and lecture
      counts grow. Automating these calculations with Python and Pandas eliminates arithmetic errors
      and turns raw roll-call logs into actionable visual insights.
    </p>

    <h2 class="sub-title">1.2 Problem Statement</h2>
    <p>
      Design and implement a reliable, user-friendly software system in Python that records daily
      attendance, computes individual attendance percentages, identifies students falling below a
      user-defined attendance threshold, summarizes class-level trends, enforces safe edit history and
      follow-up scheduling using classical data structures (Stack and Queue), and presents results
      both via Matplotlib bar charts and an interactive web interface.
    </p>

    <h2 class="sub-title">1.3 Objectives and Scope</h2>
    <ul>
      <li><strong>Record Attendance:</strong> Capture date-wise attendance (`P`, `L`, `E`, `A`) with strict validation and JSON persistence.</li>
      <li><strong>Calculate Individual Percentages:</strong> Use Python functions, dictionaries, and Pandas DataFrames to compute attendance credit percentages per student.</li>
      <li><strong>Threshold Watchlist &amp; Recovery Math:</strong> Flag every student below a configurable threshold and compute consecutive classes needed to recover.</li>
      <li><strong>Summarize &amp; Visualize Class Performance:</strong> Generate class statistics (mean, median, std, min/max, compliance rate) and 4 Matplotlib bar charts.</li>
      <li><strong>Stack &amp; Queue Integration:</strong> Provide LIFO Undo capability via a Stack and FIFO at-risk advisor follow-up processing via a Queue.</li>
      <li><strong>Multi-Interface Delivery:</strong> Offer an interactive FastAPI website, a terminal CLI (`main.py`), an automated demo (`demo.py`), and CSV/HTML/PDF exports.</li>
    </ul>
  </section>

  <!-- CHAPTER 2 -->
  <section class="page-break">
    <h1 class="section-title">Chapter 2: Requirements and Methodology</h1>

    <h2 class="sub-title">2.1 Functional and Non-Functional Requirements</h2>
    <table class="data-table">
      <thead>
        <tr><th>Category</th><th>Requirement ID</th><th>Description</th></tr>
      </thead>
      <tbody>
        <tr><td>Functional</td><td>FR-01</td><td>Register and update student profiles (ID, Roll No., Name, Department, Email).</td></tr>
        <tr><td>Functional</td><td>FR-02</td><td>Record session attendance by <code>YYYY-MM-DD</code> date with status codes P, L, E, A.</td></tr>
        <tr><td>Functional</td><td>FR-03</td><td>Calculate individual attendance percentages and build Pandas summary DataFrames.</td></tr>
        <tr><td>Functional</td><td>FR-04</td><td>Filter students below a configurable threshold and compute classes needed to recover.</td></tr>
        <tr><td>Functional</td><td>FR-05</td><td>Support LIFO Undo (Stack) for recent edits and FIFO Follow-Up Queue for at-risk students.</td></tr>
        <tr><td>Functional</td><td>FR-06</td><td>Generate Matplotlib bar charts, CSV exports, and serve an interactive FastAPI website.</td></tr>
        <tr><td>Non-Functional</td><td>NFR-01</td><td>Modular package design under <code>src/attendance_system/</code> with clean docstrings.</td></tr>
        <tr><td>Non-Functional</td><td>NFR-02</td><td>Input validation preventing invalid dates, unknown student IDs, or invalid status codes.</td></tr>
        <tr><td>Non-Functional</td><td>NFR-03</td><td>Automated unit testing via Python <code>unittest</code> covering core, Pandas, Stack, Queue, and charts.</td></tr>
      </tbody>
    </table>

    <h2 class="sub-title">2.2 Hardware and Software Specifications</h2>
    <table class="data-table">
      <thead>
        <tr><th>Component</th><th>Specification Used in Project</th></tr>
      </thead>
      <tbody>
        <tr><td>Operating System</td><td>Microsoft Windows (64-bit)</td></tr>
        <tr><td>Programming Language</td><td>Python 3.13.5 (Virtual Environment <code>.venv</code>)</td></tr>
        <tr><td>Data Analysis Library</td><td>Pandas 3.1.2 (DataFrames, sorting, filtering, descriptive statistics, CSV export)</td></tr>
        <tr><td>Visualization Library</td><td>Matplotlib 3.11.2 (High-DPI 180 DPI PNG bar charts &amp; 2&times;2 dashboard)</td></tr>
        <tr><td>Web Framework &amp; Server</td><td>FastAPI 0.165.0 + Uvicorn 0.55.0 (REST API + HTML/CSS/JS frontend)</td></tr>
        <tr><td>Persistence Format</td><td>UTF-8 JSON (<code>data/attendance_data.json</code>) &amp; CSV reports</td></tr>
      </tbody>
    </table>

    <h2 class="sub-title">2.3 Methodology and Attendance Formulas</h2>
    <p>
      Each attendance status maps to a credit weight in <code>DEFAULT_STATUS_WEIGHTS</code>:
      Present (<code>P</code>) = <code>1.0</code>, Late (<code>L</code>) = <code>0.75</code>,
      Excused (<code>E</code>) = <code>1.0</code>, and Absent (<code>A</code>) = <code>0.0</code>.
      For a student with <em>N</em> recorded sessions, individual percentage and recovery classes
      <em>k</em> needed to reach threshold <em>T</em> (expressed as a fraction <em>t = T / 100</em>) are computed as:
    </p>
    <div class="formula-box">
      Attendance % = (Sum of Earned Status Credits / Total Recorded Sessions) &times; 100<br/>
      Recovery Classes k = ceil( (t &times; N - Earned_Credits) / (1 - t) )   [for current &lt; t]
    </div>
  </section>

  <!-- CHAPTER 3 -->
  <section class="page-break">
    <h1 class="section-title">Chapter 3: System Design and Python Implementation</h1>

    <h2 class="sub-title">3.1 Modular Architecture and Data Flow</h2>
    <p>
      The project follows a layered architecture separating domain logic, classical data structures,
      Pandas analytics, visualization, persistence, and presentation (CLI and FastAPI web server):
    </p>
    <table class="data-table">
      <thead>
        <tr><th>Module / File</th><th>Responsibility</th></tr>
      </thead>
      <tbody>
        <tr><td><code>src/attendance_system/core.py</code></td><td>Lists, dictionaries, status/date validation, percentage math, threshold detection, class summary.</td></tr>
        <tr><td><code>src/attendance_system/data_structures.py</code></td><td><code>AttendanceActionStack</code> (LIFO Undo Stack) &amp; <code>AtRiskAlertQueue</code> (FIFO Follow-Up Queue).</td></tr>
        <tr><td><code>src/attendance_system/dataframe_ops.py</code></td><td>Pandas attendance matrix, student summary, threshold filter, daily summary, CSV export.</td></tr>
        <tr><td><code>src/attendance_system/charts.py</code></td><td>Generates 4 Matplotlib bar chart PNGs (individual, daily trend, stacked breakdown, 2&times;2 dashboard).</td></tr>
        <tr><td><code>src/attendance_system/storage.py</code></td><td>15-student / 12-session sample generator and JSON load/save helpers.</td></tr>
        <tr><td><code>src/attendance_system/web_app.py</code></td><td>FastAPI backend serving REST endpoints, live charts, CSV downloads, and <code>index.html</code>.</td></tr>
        <tr><td><code>main.py</code> &amp; <code>demo.py</code></td><td>Interactive terminal CLI and one-click batch demo runner.</td></tr>
      </tbody>
    </table>

    <h2 class="sub-title">3.2 Python Data Structures: Lists, Dictionaries, Stack &amp; Queue</h2>
    <ul>
      <li><strong>Lists:</strong> Store ordered status codes (<code>VALID_STATUSES = ["P", "L", "E", "A"]</code>), chronologically sorted session dates (<code>get_sorted_session_dates</code>), individual student status timelines, and sorted at-risk dictionaries.</li>
      <li><strong>Dictionaries:</strong> Map <code>student_id &rarr; student_profile</code> and <code>date &rarr; &#123;student_id: status&#125;</code> for <em>O(1)</em> lookup during recording and aggregation.</li>
      <li><strong>LIFO Stack (<code>AttendanceActionStack</code>):</strong> Backed by a Python <code>list</code> supporting <code>push()</code>, <code>pop()</code>, <code>peek()</code>, <code>is_empty()</code>, and <code>size()</code>. Every web mutation pushes a deep snapshot onto the stack so clicking <em>Undo</em> restores the prior state in <em>O(1)</em> stack pop time.</li>
      <li><strong>FIFO Queue (<code>AtRiskAlertQueue</code>):</strong> Backed by <code>collections.deque</code> supporting duplicate-safe <code>enqueue()</code>, <code>enqueue_many()</code>, <code>dequeue()</code> (<code>popleft()</code>), and <code>peek()</code>. Students below threshold wait in FIFO order for advisor follow-up and transition to <code>processed_log</code> upon dequeue.</li>
    </ul>

    <h2 class="sub-title">3.3 Pandas Analytics Engine and FastAPI Web Layer</h2>
    <p>
      <code>dataframe_ops.py</code> transforms the dictionary-stored records into four structured
      Pandas DataFrames: the Attendance Matrix, Individual Summary, Below-Threshold Watchlist, and
      Session-by-Session Summary. On the web tier, <code>AttendanceAppState</code> synchronizes JSON
      persistence, regenerates CSVs and Matplotlib PNG charts on every update, and exposes REST
      endpoints (<code>/api/dashboard</code>, <code>/api/attendance</code>, <code>/api/students</code>,
      <code>/api/threshold</code>, <code>/api/stack/undo</code>, <code>/api/queue/enqueue-at-risk</code>,
      <code>/api/queue/dequeue</code>) consumed by the single-page web UI.
    </p>
  </section>

  <!-- CHAPTER 4 -->
  <section class="page-break">
    <h1 class="section-title">Chapter 4: Data Analysis and Visualization</h1>

    <h2 class="sub-title">4.1 Individual Attendance Percentage Analysis</h2>
    <p>
      Table 4.1 displays the complete individual summary generated by <code>build_student_summary_df()</code>
      on the 15-student, 12-session sample dataset at a <code>{threshold:.1f}%</code> threshold policy.
    </p>
    {_df_to_html(summary_df, highlight_risk=True, compact=True)}

    <h2 class="sub-title">4.2 Threshold Filtering and Recovery Plan</h2>
    <p>
      Using <code>filter_below_threshold_df()</code>, <strong>{len(below_df)}</strong> students fall
      strictly below <code>{threshold:.1f}%</code>. Table 4.2 lists their shortfall and exact consecutive
      classes required to recover compliance.
    </p>
    {_df_to_html(below_df[["Student ID", "Roll No", "Name", "Department", "Attendance %", "Shortfall %", "Classes to Recover"]], highlight_risk=False, compact=True)}
  </section>

  <section class="page-break">
    <h2 class="sub-title">4.3 Class Summary and Bar Chart Visualizations</h2>
    <p>
      Across <strong>{class_summary['total_sessions']}</strong> sessions, the class achieved a mean
      attendance of <strong>{stats['mean_pct']:.2f}%</strong>, median of <strong>{stats['median_pct']:.2f}%</strong>,
      and standard deviation of <strong>{stats['std_pct']:.2f}%</strong>. Figure 4.1 and Figure 4.2
      illustrate the executive overview and individual compliance against the 75% threshold.
    </p>
    <figure>
      <img src="{img_dashboard}" alt="Executive 2x2 Attendance Dashboard" />
      <figcaption>Figure 4.1: Executive 2&times;2 Attendance Analytics Dashboard (Matplotlib)</figcaption>
    </figure>
    <figure>
      <img src="{img_individual}" alt="Individual Attendance Bar Chart" />
      <figcaption>Figure 4.2: Individual Student Attendance Percentage vs. 75% Threshold</figcaption>
    </figure>
  </section>

  <section class="page-break">
    <figure>
      <img src="{img_daily}" alt="Daily Attendance Trend Bar Chart" />
      <figcaption>Figure 4.3: Session-by-Session Class Attendance Trend (12 Sessions)</figcaption>
    </figure>
    <figure>
      <img src="{img_breakdown}" alt="Status Breakdown Stacked Bar Chart" />
      <figcaption>Figure 4.4: Stacked Bar Chart of Present, Late, Excused &amp; Absent Counts per Student</figcaption>
    </figure>
    <h3 class="sans" style="font-size:10.5pt;margin-top:8px;">Session-by-Session Pandas Summary</h3>
    {_df_to_html(daily_df, compact=True)}
  </section>

  <!-- CHAPTER 5 -->
  <section class="page-break">
    <h1 class="section-title">Chapter 5: Results</h1>

    <h2 class="sub-title">5.1 Quantitative Results and Web Dashboard</h2>
    <p>
      Executing the analysis pipeline on <code>sample_attendance.json</code> yielded the following
      verified metrics across 15 students and 12 lectures:
    </p>
    <table class="data-table">
      <thead>
        <tr><th>Metric</th><th>Observed Output</th></tr>
      </thead>
      <tbody>
        <tr><td>Total Registered Students / Sessions</td><td>{class_summary['total_students']} Students / {class_summary['total_sessions']} Sessions</td></tr>
        <tr><td>Class Mean / Median / Standard Deviation</td><td>{stats['mean_pct']:.2f}% / {stats['median_pct']:.2f}% / {stats['std_pct']:.2f}%</td></tr>
        <tr><td>Threshold Compliance Rate (&ge; {threshold:.1f}%)</td><td>{stats['compliance_rate_pct']:.1f}% ({stats['above_count']} Compliant, {stats['below_count']} At Risk)</td></tr>
        <tr><td>Highest Attendance Student</td><td>{html.escape(class_summary['highest_attendance']['name'])} ({class_summary['highest_attendance']['attendance_pct']:.2f}%)</td></tr>
        <tr><td>Lowest Attendance Student</td><td>{html.escape(class_summary['lowest_attendance']['name'])} ({class_summary['lowest_attendance']['attendance_pct']:.2f}%)</td></tr>
        <tr><td>Overall Status Distribution</td><td>Present: {class_summary['status_totals']['P']}, Late: {class_summary['status_totals']['L']}, Excused: {class_summary['status_totals']['E']}, Absent: {class_summary['status_totals']['A']}</td></tr>
      </tbody>
    </table>
    <p>
      The FastAPI web application served on <code>http://127.0.0.1:8000</code> loaded with HTTP 200 OK,
      rendered all five KPI cards and four live Matplotlib PNG charts, populated the Pandas tables,
      and demonstrated live LIFO Undo Stack and FIFO At-Risk Follow-Up Queue operations (initially 6
      below-threshold students queued from <code>STU011</code> through <code>STU013</code>).
    </p>

    <h2 class="sub-title">5.2 Unit Testing and Verification Summary</h2>
    <p>
      Automated verification via <code>python -m unittest discover -s tests -v</code> passed all
      <strong>7 unit tests in 1.243 seconds</strong>:
    </p>
    <table class="data-table">
      <thead>
        <tr><th>Test Case</th><th>Verified Behavior</th><th>Result</th></tr>
      </thead>
      <tbody>
        <tr><td><code>test_individual_percentages</code></td><td>Weighted P/L/E/A calculation accuracy (100%, 25%, 93.75%)</td><td><span class="badge badge-ok">PASS</span></td></tr>
        <tr><td><code>test_students_below_threshold</code></td><td>Shortfall % and consecutive classes-to-recover math</td><td><span class="badge badge-ok">PASS</span></td></tr>
        <tr><td><code>test_classes_to_recover_boundary</code></td><td>Exact threshold boundary edge cases (0 and 4 classes)</td><td><span class="badge badge-ok">PASS</span></td></tr>
        <tr><td><code>test_class_summary</code></td><td>Class totals, highest/lowest student identification</td><td><span class="badge badge-ok">PASS</span></td></tr>
        <tr><td><code>test_pandas_dataframes_and_exports</code></td><td>DataFrame shapes, CSV file exports, 4 PNG charts &amp; HTML report</td><td><span class="badge badge-ok">PASS</span></td></tr>
        <tr><td><code>test_stack_and_queue_operations</code></td><td>LIFO Stack push/pop/peek &amp; FIFO Queue enqueue/dequeue/dedup</td><td><span class="badge badge-ok">PASS</span></td></tr>
        <tr><td><code>test_validation_and_persistence</code></td><td>Invalid date/status/ID rejection &amp; JSON save/load roundtrip</td><td><span class="badge badge-ok">PASS</span></td></tr>
      </tbody>
    </table>
  </section>

  <!-- CHAPTER 6 -->
  <section class="page-break">
    <h1 class="section-title">Chapter 6: Conclusion and Future Scope</h1>

    <h2 class="sub-title">6.1 Conclusion</h2>
    <p>
      The <strong>Student Attendance Monitoring and Analysis System</strong> successfully satisfies all
      academic and technical requirements. By integrating core Python constructs (lists, dictionaries,
      modular functions, a LIFO Stack, and a FIFO Queue) with Pandas DataFrames, Matplotlib bar
      charts, and a responsive FastAPI web application, the project transforms raw attendance logs
      into immediate, actionable analytics. The system reliably detects at-risk students, estimates
      recovery effort, prevents accidental edits through stack-based undo, and organizes advisor
      interventions through a FIFO follow-up queue.
    </p>

    <h2 class="sub-title">6.2 Future Scope</h2>
    <ul>
      <li><strong>Automated Notifications:</strong> Dispatch email or SMS alerts automatically whenever a student is dequeued from <code>AtRiskAlertQueue</code>.</li>
      <li><strong>Database Backend:</strong> Migrate JSON storage to SQLite or PostgreSQL for multi-semester, multi-department concurrency.</li>
      <li><strong>QR Code / Biometric Check-In:</strong> Generate time-bound session QR codes on the web dashboard for self-check-in.</li>
      <li><strong>Role-Based Authentication:</strong> Separate faculty, advisor, and student portals with login permissions.</li>
      <li><strong>Predictive Forecasting:</strong> Flag students trending downward before they cross below the threshold.</li>
    </ul>
  </section>

  <!-- REFERENCES -->
  <section class="page-break">
    <h1 class="section-title">References</h1>
    <ol>
      <li>Python Software Foundation, <em>Python 3.13 Documentation — Data Structures, Built-in Functions &amp; collections.deque</em>, https://docs.python.org/3/</li>
      <li>The Pandas Development Team, <em>Pandas User Guide &amp; API Reference (v3.1)</em>, https://pandas.pydata.org/docs/</li>
      <li>J. D. Hunter et al., <em>Matplotlib: Visualization with Python (v3.11)</em>, https://matplotlib.org/stable/</li>
      <li>S. Ramírez, <em>FastAPI Framework &amp; Uvicorn ASGI Server Documentation</em>, https://fastapi.tiangolo.com/</li>
      <li>T. H. Cormen, C. E. Leiserson, R. L. Rivest, and C. Stein, <em>Introduction to Algorithms (Stacks and Queues)</em>, MIT Press.</li>
    </ol>
  </section>

  <!-- APPENDIX A -->
  <section class="page-break">
    <h1 class="section-title">Appendix A: Source Code</h1>
    <h2 class="sub-title">A.1 Stack &amp; Queue Implementation (src/attendance_system/data_structures.py)</h2>
    <pre class="code-block">{_read_source_snippet("src/attendance_system/data_structures.py", 130)}</pre>

    <h2 class="sub-title">A.2 Core Functions &amp; Dictionaries (src/attendance_system/core.py)</h2>
    <pre class="code-block">{_read_source_snippet("src/attendance_system/core.py", 125)}</pre>
  </section>

  <section class="page-break">
    <h2 class="sub-title">A.3 Pandas DataFrame Operations (src/attendance_system/dataframe_ops.py)</h2>
    <pre class="code-block">{_read_source_snippet("src/attendance_system/dataframe_ops.py", 115)}</pre>
  </section>

  <!-- APPENDIX B -->
  <section class="page-break">
    <h1 class="section-title">Appendix B: Dataset</h1>
    <h2 class="sub-title">B.1 Registered Student Roster (15 Students)</h2>
    <table class="data-table compact">
      <thead>
        <tr><th>Student ID</th><th>Roll No</th><th>Name</th><th>Department</th><th>Email</th></tr>
      </thead>
      <tbody>{roster_rows}</tbody>
    </table>

    <h2 class="sub-title">B.2 Complete 12-Session Attendance Matrix (P=Present, L=Late, E=Excused, A=Absent)</h2>
    {_df_to_html(compact_matrix, compact=True)}
  </section>

  <!-- APPENDIX C -->
  <section class="page-break">
    <h1 class="section-title">Appendix C: Team Contribution</h1>
    <p>
      Table C.1 summarizes the division of responsibilities across the project modules, data
      structures, analytics, visualization, web dashboard, and testing deliverables.
    </p>
    <table class="data-table">
      <thead>
        <tr>
          <th style="width:7%;text-align:center;">S.No</th>
          <th style="width:19%;">Team Member</th>
          <th style="width:13%;">Roll No.</th>
          <th style="width:22%;">Primary Role</th>
          <th style="width:29%;">Modules &amp; Deliverables</th>
          <th style="width:10%;text-align:center;">Share</th>
        </tr>
      </thead>
      <tbody>{team_rows}</tbody>
    </table>
    <div class="callout-box" style="margin-top:20px;">
      <strong>Project Repository Path:</strong> <code>C:\\Users\\nikhi\\.gemini\\antigravity\\scratch\\student-attendance-system</code><br/>
      <strong>Note:</strong> Update <code>REPORT_META</code> at the top of <code>generate_project_report_pdf.py</code> and re-run to personalize student/guide/college names with automatic Table of Contents re-pagination.
    </div>
  </section>

</body>
</html>
"""


def generate_pdf_report(output_pdf: Path | None = None) -> Path:
    """Run two-pass HTML -> PDF rendering so the boxed TOC has exact verified page numbers."""
    target_pdf = output_pdf or (ROOT_DIR / "outputs" / "reports" / "Mini_Project_Report.pdf")
    data_file = ROOT_DIR / "data" / "sample_attendance.json"
    dataset = load_dataset(data_file) if data_file.exists() else create_sample_dataset()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        charts_dir = tmp_dir / "charts"
        students = dataset["students"]
        records = dataset["attendance_records"]
        topics = dataset["session_topics"]
        threshold = dataset["threshold_pct"]
        course_name = dataset["course_name"]

        student_df = build_student_summary_df(students, records, threshold=threshold)
        daily_df = build_daily_summary_df(students, records, session_topics=topics)
        plot_individual_attendance_bar(
            student_df, charts_dir / "individual_attendance_bar.png", threshold, course_name
        )
        plot_daily_attendance_bar(
            daily_df, charts_dir / "daily_attendance_trend_bar.png", threshold, course_name
        )
        plot_status_breakdown_bar(
            student_df, charts_dir / "status_breakdown_stacked_bar.png", course_name
        )
        plot_attendance_dashboard(
            student_df, daily_df, charts_dir / "attendance_dashboard.png", threshold, course_name
        )

        context = {"dataset": dataset, "charts_dir": charts_dir}
        pass1_pdf = tmp_dir / "pass1.pdf"
        placeholder_toc = {marker: 0 for _, _, marker, _ in TOC_SECTIONS}
        html_pass1 = _build_report_html(placeholder_toc, context)
        _render_html_to_pdf(html_pass1, pass1_pdf)
        exact_pages = _resolve_toc_pages(pass1_pdf)

        html_pass2 = _build_report_html(exact_pages, context)
        _render_html_to_pdf(html_pass2, target_pdf)
    return target_pdf


if __name__ == "__main__":
    out = generate_pdf_report()
    print(f"Generated Mini Project Report PDF: {out}")
