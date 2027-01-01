from __future__ import annotations

import io
import os
from typing import Literal

from beraghs.shared.kernel.money import format_rial

from ..application.ports import AdminFinancialReportDTO, InstructorStatsDTO, ReportExporterPort


def build_instructor_report_rows(stats: InstructorStatsDTO) -> list[list[str | int]]:
    """Pure-Python count-only table rows (zero revenue, zero prices, zero buyer PII)."""
    rows: list[list[str | int]] = [["Course ID", "Course", "Sales Count"]]
    for row in stats.by_course:
        rows.append([row.course_id, row.course_title_en, row.sales_count])
    rows.append([])
    rows.append(["Total Sales", stats.total_sales_count])
    rows.append(["Unique Buying Students", stats.unique_buying_students_count])
    return rows


def build_admin_report_rows(report: AdminFinancialReportDTO) -> list[list[str | int]]:
    """Pure-Python ADMIN financial report table rows in exact integer IRR."""
    rows: list[list[str | int]] = [["Course ID", "Course", "Sales Count", "Revenue (IRR)"]]
    for row in report.by_course:
        rows.append([row.course_id, row.course_title_en, row.sales_count, row.revenue.amount])
    rows.append([])
    rows.append(["Approved Orders", report.approved_count])
    rows.append(["Rejected Orders", report.rejected_count])
    rows.append(["Total Revenue (IRR)", report.total_revenue.amount])
    rows.append(["Formatted Total", format_rial(report.total_revenue)])
    return rows


def _render_xlsx(sheet_title: str, rows: list[list[str | int]]) -> bytes:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _shape_rtl(text: str) -> str:
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        return str(get_display(arabic_reshaper.reshape(text)))
    except ImportError:
        return text


def _render_pdf(title: str, rows: list[list[str | int]]) -> bytes:
    """Lazy-imported reportlab PDF renderer with optional Vazirmatn RTL font support."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    font_name = "Helvetica"
    font_path = os.environ.get("VAZIRMATN_FONT_PATH", "").strip()
    if font_path and os.path.exists(font_path):
        pdfmetrics.registerFont(TTFont("Vazirmatn", font_path))
        font_name = "Vazirmatn"

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    _width, height = A4
    y = height - 48

    c.setFont(font_name, 14)
    c.drawString(40, y, _shape_rtl(title))
    y -= 28

    c.setFont(font_name, 10)
    for row in rows:
        if y < 48:
            c.showPage()
            c.setFont(font_name, 10)
            y = height - 48
        line = "  |  ".join(str(cell) for cell in row) if row else ""
        c.drawString(40, y, _shape_rtl(line))
        y -= 16

    c.save()
    return buf.getvalue()


class OpenPyxlReportExporter(ReportExporterPort):
    """Exports Excel (.xlsx) and Vazirmatn-ready RTL PDF reports (lazy-imported)."""

    async def export_instructor_stats(
        self, stats: InstructorStatsDTO, fmt: Literal["XLSX", "PDF"]
    ) -> bytes:
        rows = build_instructor_report_rows(stats)
        if fmt == "XLSX":
            return _render_xlsx("Instructor Sales Counts", rows)
        return _render_pdf("beraghs — Instructor Sales Counts (No Revenue / No PII)", rows)

    async def export_admin_report(
        self, report: AdminFinancialReportDTO, fmt: Literal["XLSX", "PDF"]
    ) -> bytes:
        rows = build_admin_report_rows(report)
        if fmt == "XLSX":
            return _render_xlsx("Admin Financial Report (IRR)", rows)
        return _render_pdf("beraghs — Admin Financial Report (IRR)", rows)
