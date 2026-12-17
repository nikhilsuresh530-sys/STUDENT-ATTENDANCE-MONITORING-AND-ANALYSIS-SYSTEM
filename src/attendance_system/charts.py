"""Publication-grade Matplotlib bar charts for student attendance analysis."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import pandas as pd

# Cohesive executive color palette
COLOR_OK = "#10B981"        # Emerald green (meeting threshold)
COLOR_RISK = "#EF4444"      # Coral red (below threshold)
COLOR_THRESHOLD = "#B91C1C" # Deep crimson threshold line
COLOR_AVG = "#1D4ED8"       # Royal blue average line
COLOR_PRESENT = "#10B981"
COLOR_LATE = "#F59E0B"
COLOR_EXCUSED = "#3B82F6"
COLOR_ABSENT = "#EF4444"
COLOR_BG = "#FFFFFF"
COLOR_GRID = "#E5E7EB"
COLOR_TEXT = "#111827"
COLOR_MUTED = "#4B5563"


def _style_axis(ax: plt.Axes, grid_axis: str = "x") -> None:
    """Apply clean modern styling to a Matplotlib axis."""
    ax.set_facecolor(COLOR_BG)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#D1D5DB")
    ax.spines["bottom"].set_color("#D1D5DB")
    ax.grid(axis=grid_axis, linestyle="--", linewidth=0.7, color=COLOR_GRID, alpha=0.9)
    ax.set_axisbelow(True)
    ax.tick_params(colors=COLOR_TEXT, labelsize=9.5)


def plot_individual_attendance_bar(
    student_summary_df: pd.DataFrame,
    output_path: str | Path,
    threshold: float = 75.0,
    course_name: str = "Class Attendance",
) -> Path:
    """Generate a sorted horizontal bar chart of individual student attendance percentages."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    df = student_summary_df.sort_values(by=["Attendance %", "Name"], ascending=[True, True])
    fig_height = max(5.2, 0.42 * max(len(df), 1) + 1.8)
    fig, ax = plt.subplots(figsize=(11, fig_height), dpi=180)
    fig.patch.set_facecolor(COLOR_BG)

    if df.empty:
        ax.text(0.5, 0.5, "No student attendance data recorded yet.", ha="center", va="center")
        ax.axis("off")
        fig.savefig(target, bbox_inches="tight")
        plt.close(fig)
        return target

    labels = [f"{row['Name']} ({row['Roll No']})" for _, row in df.iterrows()]
    values = df["Attendance %"].tolist()
    colors = [COLOR_RISK if val < threshold else COLOR_OK for val in values]

    bars = ax.barh(labels, values, color=colors, height=0.66, edgecolor="none", alpha=0.92)
    ax.axvline(threshold, color=COLOR_THRESHOLD, linestyle="--", linewidth=1.8, zorder=4)

    class_avg = float(df["Attendance %"].mean())
    ax.axvline(class_avg, color=COLOR_AVG, linestyle=":", linewidth=1.6, zorder=4)

    for bar, val in zip(bars, values):
        if val >= 22.0:
            ax.text(
                val - 1.5,
                bar.get_y() + bar.get_height() / 2,
                f"{val:.1f}%",
                va="center",
                ha="right",
                fontsize=8.8,
                fontweight="bold",
                color="#FFFFFF",
                zorder=5,
            )
        else:
            ax.text(
                val + 1.2,
                bar.get_y() + bar.get_height() / 2,
                f"{val:.1f}%",
                va="center",
                ha="left",
                fontsize=8.8,
                fontweight="bold",
                color=COLOR_RISK if val < threshold else "#065F46",
                zorder=5,
            )

    _style_axis(ax, grid_axis="x")
    ax.set_xlim(0, 112)
    ax.set_xlabel("Attendance Percentage (%)", fontsize=10.5, fontweight="bold", color=COLOR_TEXT)
    ax.set_title(
        f"{course_name} — Individual Student Attendance vs. {threshold:.0f}% Threshold",
        fontsize=13,
        fontweight="bold",
        color=COLOR_TEXT,
        pad=16,
        loc="left",
    )

    below_count = sum(1 for v in values if v < threshold)
    legend_handles = [
        Patch(facecolor=COLOR_OK, label=f"Meets Threshold (>= {threshold:.0f}%) [{len(values) - below_count}]"),
        Patch(facecolor=COLOR_RISK, label=f"Below Threshold (< {threshold:.0f}%) [{below_count}]"),
        plt.Line2D([0], [0], color=COLOR_THRESHOLD, lw=1.8, ls="--", label=f"Threshold ({threshold:.0f}%)"),
        plt.Line2D([0], [0], color=COLOR_AVG, lw=1.6, ls=":", label=f"Class Average ({class_avg:.1f}%)"),
    ]
    ax.legend(handles=legend_handles, loc="lower right", frameon=True, facecolor="white", edgecolor="#E5E7EB", fontsize=8.8)

    plt.tight_layout()
    fig.savefig(target, bbox_inches="tight")
    plt.close(fig)
    return target


def plot_daily_attendance_bar(
    daily_summary_df: pd.DataFrame,
    output_path: str | Path,
    threshold: float = 75.0,
    course_name: str = "Class Attendance",
) -> Path:
    """Generate a vertical bar chart of daily class attendance percentage across sessions."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(11.5, 5.2), dpi=180)
    fig.patch.set_facecolor(COLOR_BG)

    if daily_summary_df.empty:
        ax.text(0.5, 0.5, "No session data recorded yet.", ha="center", va="center")
        ax.axis("off")
        fig.savefig(target, bbox_inches="tight")
        plt.close(fig)
        return target

    dates = daily_summary_df["Date"].tolist()
    values = daily_summary_df["Class Attendance %"].tolist()
    colors = ["#2563EB" if v >= threshold else "#F97316" for v in values]

    bars = ax.bar(dates, values, color=colors, width=0.58, alpha=0.9)
    ax.axhline(threshold, color=COLOR_THRESHOLD, linestyle="--", linewidth=1.6, label=f"Target ({threshold:.0f}%)")
    avg_val = float(daily_summary_df["Class Attendance %"].mean())
    ax.axhline(avg_val, color=COLOR_OK, linestyle=":", linewidth=1.8, label=f"Session Mean ({avg_val:.1f}%)")

    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val - 3.5 if val >= 15 else val + 1.5,
            f"{val:.1f}%",
            ha="center",
            va="top" if val >= 15 else "bottom",
            fontsize=8.3,
            fontweight="bold",
            color="#FFFFFF" if val >= 15 else COLOR_TEXT,
            zorder=5,
        )

    _style_axis(ax, grid_axis="y")
    ax.set_ylim(0, 112)
    ax.set_ylabel("Class Attendance (%)", fontsize=10.5, fontweight="bold", color=COLOR_TEXT)
    ax.set_xlabel("Session Date", fontsize=10.5, fontweight="bold", color=COLOR_TEXT)
    plt.xticks(rotation=30, ha="right")
    ax.set_title(
        f"{course_name} — Session-by-Session Class Attendance Trend",
        fontsize=13,
        fontweight="bold",
        color=COLOR_TEXT,
        pad=14,
        loc="left",
    )
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#E5E7EB", fontsize=9)

    plt.tight_layout()
    fig.savefig(target, bbox_inches="tight")
    plt.close(fig)
    return target


def plot_status_breakdown_bar(
    student_summary_df: pd.DataFrame,
    output_path: str | Path,
    course_name: str = "Class Attendance",
) -> Path:
    """Generate a stacked bar chart showing Present, Late, Excused, and Absent counts per student."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    df = student_summary_df.sort_values(by=["Attendance %", "Name"], ascending=[False, True])
    fig, ax = plt.subplots(figsize=(12, 5.8), dpi=180)
    fig.patch.set_facecolor(COLOR_BG)

    if df.empty:
        ax.text(0.5, 0.5, "No student data recorded yet.", ha="center", va="center")
        ax.axis("off")
        fig.savefig(target, bbox_inches="tight")
        plt.close(fig)
        return target

    names = df["Name"].tolist()
    present = df["Present"].to_numpy()
    late = df["Late"].to_numpy()
    excused = df["Excused"].to_numpy()
    absent = df["Absent"].to_numpy()

    ax.bar(names, present, label="Present", color=COLOR_PRESENT, width=0.62)
    ax.bar(names, late, bottom=present, label="Late", color=COLOR_LATE, width=0.62)
    ax.bar(names, excused, bottom=present + late, label="Excused", color=COLOR_EXCUSED, width=0.62)
    ax.bar(names, absent, bottom=present + late + excused, label="Absent", color=COLOR_ABSENT, width=0.62)

    _style_axis(ax, grid_axis="y")
    ax.set_ylabel("Number of Sessions", fontsize=10.5, fontweight="bold", color=COLOR_TEXT)
    max_sessions = int((present + late + excused + absent).max()) if len(df) > 0 else 10
    ax.set_ylim(0, max(max_sessions + 2, int(max_sessions * 1.15)))
    plt.xticks(rotation=35, ha="right")
    ax.set_title(
        f"{course_name} — Attendance Status Breakdown per Student",
        fontsize=13,
        fontweight="bold",
        color=COLOR_TEXT,
        pad=26,
        loc="left",
    )
    ax.legend(
        loc="lower right",
        bbox_to_anchor=(1.0, 1.01),
        ncol=4,
        frameon=True,
        facecolor="white",
        edgecolor="#E5E7EB",
        fontsize=9,
    )

    plt.tight_layout()
    fig.savefig(target, bbox_inches="tight")
    plt.close(fig)
    return target


def plot_attendance_dashboard(
    student_summary_df: pd.DataFrame,
    daily_summary_df: pd.DataFrame,
    output_path: str | Path,
    threshold: float = 75.0,
    course_name: str = "Class Attendance",
) -> Path:
    """Generate a 2x2 executive dashboard image combining key attendance bar charts."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(2, 2, figsize=(15, 10), dpi=180)
    fig.patch.set_facecolor(COLOR_BG)
    fig.suptitle(
        f"{course_name} — Executive Attendance Analytics Dashboard",
        fontsize=16,
        fontweight="bold",
        color=COLOR_TEXT,
        y=0.98,
    )

    # Panel 1: Individual Attendance %
    ax1 = axes[0, 0]
    df_sorted = student_summary_df.sort_values(by=["Attendance %", "Name"], ascending=[True, True])
    if not df_sorted.empty:
        vals = df_sorted["Attendance %"].tolist()
        cols = [COLOR_RISK if v < threshold else COLOR_OK for v in vals]
        bars = ax1.barh(df_sorted["Name"].tolist(), vals, color=cols, height=0.65)
        ax1.axvline(threshold, color=COLOR_THRESHOLD, ls="--", lw=1.5)
        for b, v in zip(bars, vals):
            if v >= 22.0:
                ax1.text(
                    v - 1.5,
                    b.get_y() + b.get_height() / 2,
                    f"{v:.0f}%",
                    va="center",
                    ha="right",
                    fontsize=8,
                    fontweight="bold",
                    color="#FFFFFF",
                    zorder=5,
                )
            else:
                ax1.text(
                    v + 1.2,
                    b.get_y() + b.get_height() / 2,
                    f"{v:.0f}%",
                    va="center",
                    ha="left",
                    fontsize=8,
                    fontweight="bold",
                    color=COLOR_RISK if v < threshold else "#065F46",
                    zorder=5,
                )
        ax1.set_xlim(0, 108)
    _style_axis(ax1, "x")
    ax1.set_title(f"Individual Attendance % (Threshold: {threshold:.0f}%)", fontsize=11, fontweight="bold", loc="left")

    # Panel 2: Daily Class Attendance Trend
    ax2 = axes[0, 1]
    if not daily_summary_df.empty:
        dts = daily_summary_df["Date"].tolist()
        dvals = daily_summary_df["Class Attendance %"].tolist()
        dcols = ["#2563EB" if v >= threshold else "#F97316" for v in dvals]
        ax2.bar(dts, dvals, color=dcols, width=0.58)
        ax2.axhline(threshold, color=COLOR_THRESHOLD, ls="--", lw=1.4)
        ax2.set_ylim(0, 110)
        ax2.tick_params(axis="x", rotation=35, labelsize=8)
    _style_axis(ax2, "y")
    ax2.set_title("Daily Class Attendance %", fontsize=11, fontweight="bold", loc="left")

    # Panel 3: Class Overall Status Distribution Bar
    ax3 = axes[1, 0]
    if not student_summary_df.empty:
        totals = [
            int(student_summary_df["Present"].sum()),
            int(student_summary_df["Late"].sum()),
            int(student_summary_df["Excused"].sum()),
            int(student_summary_df["Absent"].sum()),
        ]
        labels = ["Present", "Late", "Excused", "Absent"]
        bar_cols = [COLOR_PRESENT, COLOR_LATE, COLOR_EXCUSED, COLOR_ABSENT]
        bars3 = ax3.bar(labels, totals, color=bar_cols, width=0.52)
        for b, t in zip(bars3, totals):
            ax3.text(b.get_x() + b.get_width() / 2, t + max(totals) * 0.02, str(t), ha="center", fontweight="bold", fontsize=9.5)
        ax3.set_ylim(0, max(totals) * 1.18 if max(totals) > 0 else 10)
    _style_axis(ax3, "y")
    ax3.set_title("Overall Class Status Counts", fontsize=11, fontweight="bold", loc="left")

    # Panel 4: Threshold Compliance Summary Bar
    ax4 = axes[1, 1]
    if not student_summary_df.empty:
        above = int((student_summary_df["Attendance %"] >= threshold).sum())
        below = int((student_summary_df["Attendance %"] < threshold).sum())
        bars4 = ax4.bar(
            [f"Meets Target\n(>= {threshold:.0f}%)", f"At Risk\n(< {threshold:.0f}%)"],
            [above, below],
            color=[COLOR_OK, COLOR_RISK],
            width=0.45,
        )
        for b, cnt in zip(bars4, [above, below]):
            ax4.text(b.get_x() + b.get_width() / 2, cnt + 0.3, f"{cnt} students", ha="center", fontweight="bold", fontsize=10)
        ax4.set_ylim(0, max(above, below, 1) * 1.25)
    _style_axis(ax4, "y")
    ax4.set_title("Threshold Compliance Headcount", fontsize=11, fontweight="bold", loc="left")

    plt.tight_layout(rect=[0, 0.02, 1, 0.94])
    fig.savefig(target, bbox_inches="tight")
    plt.close(fig)
    return target
