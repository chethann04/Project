"""CSV and PDF operational analytics export service."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import io
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_analytics_csv(report_data: Dict[str, Any]) -> str:
    """Serialize operational analytics summary + department breakdown into CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["BedFlow AI - Hospital Bed Turnover & Analytics Report"])
    writer.writerow(["Generated UTC", datetime.now(timezone.utc).isoformat()])
    writer.writerow([])
    writer.writerow(["Metric", "Value"])
    summary = report_data.get("summary", {})
    for k, v in summary.items():
        writer.writerow([k, v])

    writer.writerow([])
    writer.writerow(["Department Utilization"])
    writer.writerow(["Department", "Total Beds", "Occupied", "Available", "Occupancy %", "Avg Cleaning (min)", "Discharges"])
    for row in report_data.get("department_utilization", []):
        writer.writerow(
            [
                row.get("department_name"),
                row.get("total_beds"),
                row.get("occupied_beds"),
                row.get("available_beds"),
                row.get("occupancy_pct"),
                row.get("avg_cleaning_minutes"),
                row.get("discharges_count"),
            ]
        )

    writer.writerow([])
    writer.writerow(["Predicted vs Actual Discharges"])
    writer.writerow(["Patient MRN", "Department", "Predicted Discharge UTC", "Actual Discharge UTC", "Variance (Hours)"])
    for item in report_data.get("predicted_vs_actual", []):
        writer.writerow(
            [
                item.get("mrn"),
                item.get("department_name"),
                item.get("predicted_discharge_at"),
                item.get("actual_discharge_at"),
                item.get("variance_hours"),
            ]
        )
    return output.getvalue()


def generate_analytics_pdf(report_data: Dict[str, Any]) -> bytes:
    """Generate a clean formatted PDF report using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    elements: List[Any] = []

    elements.append(Paragraph("BedFlow AI - Operational Bed Turnover Report", styles["Title"]))
    elements.append(Paragraph(f"Generated (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"]))
    elements.append(Spacer(1, 14))

    elements.append(Paragraph("Hospital Summary KPIs", styles["Heading2"]))
    summary = report_data.get("summary", {})
    summary_rows = [["Metric", "Value"]] + [[str(k).replace("_", " ").title(), str(v)] for k, v in summary.items()]
    t_sum = Table(summary_rows, colWidths=[260, 220])
    t_sum.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(t_sum)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Department-Wise Utilization", styles["Heading2"]))
    dept_rows = [["Department", "Total", "Occupied", "Available", "Occ %", "Avg Clean (m)"]]
    for d in report_data.get("department_utilization", []):
        dept_rows.append(
            [
                str(d.get("department_name", "")),
                str(d.get("total_beds", 0)),
                str(d.get("occupied_beds", 0)),
                str(d.get("available_beds", 0)),
                f"{d.get('occupancy_pct', 0)}%",
                str(d.get("avg_cleaning_minutes", 0)),
            ]
        )
    t_dept = Table(dept_rows, colWidths=[150, 55, 65, 65, 65, 80])
    t_dept.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(t_dept)
    elements.append(Spacer(1, 12))
    elements.append(
        Paragraph(
            "Disclaimer: All ML predictions represent operational planning estimates on synthetic demonstration data. Clinical discharge decisions remain exclusively with authorized physicians.",
            styles["Italic"],
        )
    )

    doc.build(elements)
    return buffer.getvalue()
