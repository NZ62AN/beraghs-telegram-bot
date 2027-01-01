from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from beraghs.shared.kernel.money import Money

DateGranularity = Literal["DAY", "WEEK", "MONTH", "CUSTOM"]


@dataclass(frozen=True, slots=True)
class DateRange:
    from_dt: datetime
    to_dt: datetime
    granularity: DateGranularity


@dataclass(frozen=True, slots=True)
class InstructorCourseSalesRow:
    course_id: str
    course_title_en: str
    sales_count: int


@dataclass(frozen=True, slots=True)
class InstructorTrendPoint:
    bucket_date_iso: str
    sales_count: int


@dataclass(frozen=True, slots=True)
class InstructorStatsDTO:
    """STRICT Zero-Revenue, Zero-PII DTO for instructors."""

    total_sales_count: int
    unique_buying_students_count: int
    by_course: tuple[InstructorCourseSalesRow, ...]
    trend: tuple[InstructorTrendPoint, ...]


class InstructorStatsReadPort(Protocol):
    async def get_stats_for_instructor(
        self, instructor_id: str, date_range: DateRange
    ) -> InstructorStatsDTO: ...


@dataclass(frozen=True, slots=True)
class AdminCourseFinancialRow:
    course_id: str
    course_title_en: str
    sales_count: int
    revenue: Money


@dataclass(frozen=True, slots=True)
class AdminFinancialReportDTO:
    total_sales_count: int
    total_revenue: Money
    approved_count: int
    rejected_count: int
    by_course: tuple[AdminCourseFinancialRow, ...]


class AdminReportReadPort(Protocol):
    async def get_financial_report(self, date_range: DateRange) -> AdminFinancialReportDTO: ...


class ReportExporterPort(Protocol):
    async def export_instructor_stats(
        self, stats: InstructorStatsDTO, fmt: Literal["XLSX", "PDF"]
    ) -> bytes: ...
    async def export_admin_report(
        self, report: AdminFinancialReportDTO, fmt: Literal["XLSX", "PDF"]
    ) -> bytes: ...
