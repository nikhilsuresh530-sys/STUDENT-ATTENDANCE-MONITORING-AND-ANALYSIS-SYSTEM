"""Generate a self-contained HTML executive attendance report with embedded charts."""

from __future__ import annotations

import base64
import html
from pathlib import Path
from typing import Any

import pandas as pd


def _encode_image_base64(image_path: Path) -> str:
    """Read a PNG image file and return a base64 data URI string."""
    if not image_path.exists():
        return ""
    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _df_to_html_table(df: pd.DataFrame, highlight_risk: bool = False) -> str:
    """Render a Pandas DataFrame as a styled HTML table."""
    if df.empty:
        return "<p class='empty'>No records available.</p>"

    headers = "".join(f"<th>{html.escape(str(col))}</th>" for col in df.columns)
    rows_html: list[str] = []

    for _, row in df.iterrows():
        is_risk = highlight_risk and str(row.get("Status", "")) == "AT RISK"
        row_class = " class='risk-row'" if is_risk else ""
        cells: list[str] = []
        for col in df.columns:
            val = row[col]
            text = html.escape(str(val))
            if col == "Status":
                badge_cls = "badge-risk" if val == "AT RISK" else "badge-ok"
                cells.append(f"<td><span class='badge {badge_cls}'>{text}</span></td>")
            elif col == "Attendance %":
                cells.append(f"<td><strong>{val:.2f}%</strong></td>")
            else:
                cells.append(f"<td>{text}</td>")
        rows_html.append(f"<tr{row_class}>{''.join(cells)}</tr>")

    return f"<table><thead><tr>{headers}</tr></thead><tbody>{''.join(rows_html)}</tbody></table>"


def generate_html_report(
    output_path: str | Path,
    course_name: str,
    class_summary: dict[str, Any],
    pandas_stats: dict[str, Any],
    student_summary_df: pd.DataFrame,
    below_threshold_df: pd.DataFrame,
    daily_summary_df: pd.DataFrame,
    chart_paths: dict[str, Path],
) -> Path:
    """Create a polished single-file HTML Executive Attendance Report."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    threshold = class_summary["threshold_pct"]
    highest = class_summary["highest_attendance"]
    lowest = class_summary["lowest_attendance"]

    highest_text = f"{highest['name']} ({highest['attendance_pct']:.1f}%)" if highest else "N/A"
    lowest_text = f"{lowest['name']} ({lowest['attendance_pct']:.1f}%)" if lowest else "N/A"

    dashboard_img = _encode_image_base64(chart_paths.get("dashboard", Path()))
    individual_img = _encode_image_base64(chart_paths.get("individual", Path()))
    daily_img = _encode_image_base64(chart_paths.get("daily", Path()))
    breakdown_img = _encode_image_base64(chart_paths.get("breakdown", Path()))

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(course_name)} — Attendance Report</title>
  <style>
    :root {{
      --bg: #f8fafc;
      --card: #ffffff;
      --text: #0f172a;
      --muted: #475569;
      --border: #e2e8f0;
      --accent: #2563eb;
      --ok: #10b981;
      --risk: #ef4444;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    .container {{ max-width: 1220px; margin: 0 auto; padding: 28px 20px 56px; }}
    header {{
      background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
      color: #ffffff;
      padding: 28px 32px;
      border-radius: 16px;
      margin-bottom: 24px;
      box-shadow: 0 10px 25px rgba(15, 23, 42, 0.12);
    }}
    header h1 {{ margin: 0 0 6px; font-size: 1.75rem; }}
    header p {{ margin: 0; color: #cbd5e1; font-size: 0.96rem; }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 16px;
      margin-bottom: 24px;
    }}
    .kpi {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px 20px;
      box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
    }}
    .kpi .label {{ font-size: 0.82rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
    .kpi .value {{ font-size: 1.65rem; font-weight: 700; margin-top: 4px; }}
    .kpi .sub {{ font-size: 0.85rem; color: var(--muted); margin-top: 2px; }}
    .section {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 22px 24px;
      margin-bottom: 22px;
      box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
    }}
    .section h2 {{ margin: 0 0 14px; font-size: 1.2rem; border-bottom: 1px solid var(--border); padding-bottom: 10px; }}
    .chart-grid {{ display: grid; grid-template-columns: 1fr; gap: 20px; }}
    .chart-box img {{ width: 100%; height: auto; border-radius: 10px; border: 1px solid var(--border); }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: left; white-space: nowrap; }}
    th {{ background: #f1f5f9; font-weight: 600; color: #334155; }}
    tr:hover {{ background: #f8fafc; }}
    tr.risk-row {{ background: #fef2f2; }}
    .badge {{ display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 0.76rem; font-weight: 700; }}
    .badge-ok {{ background: #d1fae5; color: #065f46; }}
    .badge-risk {{ background: #fee2e2; color: #991b1b; }}
    .empty {{ color: var(--muted); font-style: italic; }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>{html.escape(course_name)}</h1>
      <p>Student Attendance Monitoring &amp; Analysis Report &bull; Threshold Policy: {threshold:.1f}%</p>
    </header>

    <div class="kpi-grid">
      <div class="kpi">
        <div class="label">Total Students</div>
        <div class="value">{class_summary['total_students']}</div>
        <div class="sub">{class_summary['total_sessions']} recorded sessions</div>
      </div>
      <div class="kpi">
        <div class="label">Class Average</div>
        <div class="value">{pandas_stats['mean_pct']:.2f}%</div>
        <div class="sub">Median: {pandas_stats['median_pct']:.2f}% | Std: {pandas_stats['std_pct']:.2f}%</div>
      </div>
      <div class="kpi">
        <div class="label">Compliance Rate</div>
        <div class="value">{pandas_stats['compliance_rate_pct']:.1f}%</div>
        <div class="sub">{pandas_stats['above_count']} meeting &ge; {threshold:.0f}% target</div>
      </div>
      <div class="kpi">
        <div class="label">Students Below Threshold</div>
        <div class="value" style="color: var(--risk);">{pandas_stats['below_count']}</div>
        <div class="sub">Top: {html.escape(highest_text)}<br/>Lowest: {html.escape(lowest_text)}</div>
      </div>
    </div>

    <div class="section">
      <h2>Executive Visual Dashboard</h2>
      <div class="chart-grid">
        {f'<div class="chart-box"><img src="{dashboard_img}" alt="Executive Attendance Dashboard" /></div>' if dashboard_img else ''}
        {f'<div class="chart-box"><img src="{individual_img}" alt="Individual Student Attendance Bar Chart" /></div>' if individual_img else ''}
        {f'<div class="chart-box"><img src="{daily_img}" alt="Daily Attendance Trend Bar Chart" /></div>' if daily_img else ''}
        {f'<div class="chart-box"><img src="{breakdown_img}" alt="Status Breakdown Stacked Bar Chart" /></div>' if breakdown_img else ''}
      </div>
    </div>

    <div class="section">
      <h2>Students Below {threshold:.1f}% Threshold (At-Risk Watchlist)</h2>
      <div class="table-wrap">{_df_to_html_table(below_threshold_df, highlight_risk=True)}</div>
    </div>

    <div class="section">
      <h2>Individual Student Attendance Summary</h2>
      <div class="table-wrap">{_df_to_html_table(student_summary_df, highlight_risk=True)}</div>
    </div>

    <div class="section">
      <h2>Session-by-Session Class Summary</h2>
      <div class="table-wrap">{_df_to_html_table(daily_summary_df)}</div>
    </div>
  </div>
</body>
</html>
"""
    target.write_text(html_doc, encoding="utf-8")
    return target
