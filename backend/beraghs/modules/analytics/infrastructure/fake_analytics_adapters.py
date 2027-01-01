from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Literal

from beraghs.shared.kernel.money import Money, add_money, create_money

from ..application.ports import (
    AdminCourseFinancialRow,
    AdminFinancialReportDTO,
    AdminReportReadPort,
    DateRange,
    InstructorCourseSalesRow,
    InstructorStatsDTO,
    InstructorStatsReadPort,
    InstructorTrendPoint,
    ReportExporterPort,
)


@dataclass(frozen=True, slots=True)
class FakeSaleRecord:
    order_id: str
    student_id: str
    course_id: str
    course_title_en: str
    instructor_id: str
    amount_irr: int
    status: Literal["APPROVED", "REJECTED"]
    occurred_at: datetime


class FakeAnalyticsReadStore(InstructorStatsReadPort, AdminReportReadPort):
    def __init__(self, sales: list[FakeSaleRecord] | None = None) -> None:
        self._sales = list(sales or [])

    async def get_stats_for_instructor(
        self, instructor_id: str, date_range: DateRange
    ) -> InstructorStatsDTO:
        filtered = [
            s
            for s in self._sales
            if s.instructor_id == instructor_id
            and s.status == "APPROVED"
            and date_range.from_dt <= s.occurred_at <= date_range.to_dt
        ]
        unique_students = {s.student_id for s in filtered}
        by_course: dict[str, tuple[str, int]] = {}
        trend: dict[str, int] = {}
        for s in filtered:
            title, cnt = by_course.get(s.course_id, (s.course_title_en, 0))
            by_course[s.course_id] = (title, cnt + 1)
            bucket = s.occurred_at.date().isoformat()
            trend[bucket] = trend.get(bucket, 0) + 1

        return InstructorStatsDTO(
            total_sales_count=len(filtered),
            unique_buying_students_count=len(unique_students),
            by_course=tuple(
                InstructorCourseSalesRow(course_id=cid, course_title_en=title, sales_count=cnt)
                for cid, (title, cnt) in by_course.items()
            ),
            trend=tuple(
                InstructorTrendPoint(bucket_date_iso=day, sales_count=cnt)
                for day, cnt in sorted(trend.items())
            ),
        )

    async def get_financial_report(self, date_range: DateRange) -> AdminFinancialReportDTO:
        in_range = [
            s for s in self._sales if date_range.from_dt <= s.occurred_at <= date_range.to_dt
        ]
        approved = [s for s in in_range if s.status == "APPROVED"]
        rejected_count = sum(1 for s in in_range if s.status == "REJECTED")
        total_revenue = create_money(0)
        by_course: dict[str, tuple[str, int, Money]] = {}

        for s in approved:
            money = create_money(s.amount_irr)
            total_revenue = add_money(total_revenue, money)
            title, cnt, rev = by_course.get(s.course_id, (s.course_title_en, 0, create_money(0)))
            by_course[s.course_id] = (title, cnt + 1, add_money(rev, money))

        return AdminFinancialReportDTO(
            total_sales_count=len(approved),
            total_revenue=total_revenue,
            approved_count=len(approved),
            rejected_count=rejected_count,
            by_course=tuple(
                AdminCourseFinancialRow(
                    course_id=cid, course_title_en=title, sales_count=cnt, revenue=rev
                )
                for cid, (title, cnt, rev) in by_course.items()
            ),
        )


class FakeReportExporter(ReportExporterPort):
    def __init__(self) -> None:
        self.exported_formats: list[tuple[str, str]] = []

    async def export_instructor_stats(
        self, stats: InstructorStatsDTO, fmt: Literal["XLSX", "PDF"]
    ) -> bytes:
        self.exported_formats.append(("INSTRUCTOR", fmt))
        return json.dumps({"scope": "INSTRUCTOR", "format": fmt, "stats": asdict(stats)}).encode("utf-8")

    async def export_admin_report(
        self, report: AdminFinancialReportDTO, fmt: Literal["XLSX", "PDF"]
    ) -> bytes:
        self.exported_formats.append(("ADMIN", fmt))
        return json.dumps(
            {
                "scope": "ADMIN",
                "format": fmt,
                "total_sales_count": report.total_sales_count,
                "total_revenue_irr": report.total_revenue.amount,
            }
        ).encode("utf-8")
