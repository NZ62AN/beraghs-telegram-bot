from __future__ import annotations

from typing import Literal

from beraghs.shared.kernel.errors import AccessDeniedError, ValidationError
from beraghs.shared.kernel.types import Role

from .ports import (
    AdminFinancialReportDTO,
    AdminReportReadPort,
    DateRange,
    InstructorStatsDTO,
    InstructorStatsReadPort,
    ReportExporterPort,
)


def _assert_valid_range(date_range: DateRange) -> None:
    if date_range.from_dt > date_range.to_dt:
        raise ValidationError("DateRange from_dt must be earlier than or equal to to_dt.")


class GetInstructorStatsUseCase:
    """Returns strictly count-only zero-PII InstructorStatsDTO to owner instructor or ADMIN."""

    def __init__(self, stats_reader: InstructorStatsReadPort) -> None:
        self._stats_reader = stats_reader

    async def execute(
        self,
        *,
        actor_role: Role,
        actor_user_id: str,
        target_instructor_id: str,
        date_range: DateRange,
    ) -> InstructorStatsDTO:
        if actor_role == "STUDENT":
            raise AccessDeniedError("FORBIDDEN", "Students cannot access instructor statistics.")
        if actor_role == "INSTRUCTOR" and actor_user_id != target_instructor_id:
            raise AccessDeniedError(
                "OTHER_INSTRUCTOR_STATS",
                "Instructors can only view statistics for their own courses.",
            )
        _assert_valid_range(date_range)
        return await self._stats_reader.get_stats_for_instructor(target_instructor_id, date_range)


class GetAdminFinancialReportUseCase:
    """ADMIN-only financial report containing exact integer IRR totals."""

    def __init__(self, report_reader: AdminReportReadPort) -> None:
        self._report_reader = report_reader

    async def execute(
        self, *, actor_role: Role, date_range: DateRange
    ) -> AdminFinancialReportDTO:
        if actor_role != "ADMIN":
            raise AccessDeniedError("ADMIN_ONLY", "Only administrators can view financial reports.")
        _assert_valid_range(date_range)
        return await self._report_reader.get_financial_report(date_range)


class ExportInstructorStatsUseCase:
    def __init__(
        self, stats_reader: InstructorStatsReadPort, exporter: ReportExporterPort
    ) -> None:
        self._getter = GetInstructorStatsUseCase(stats_reader)
        self._exporter = exporter

    async def execute(
        self,
        *,
        actor_role: Role,
        actor_user_id: str,
        target_instructor_id: str,
        date_range: DateRange,
        fmt: Literal["XLSX", "PDF"],
    ) -> bytes:
        stats = await self._getter.execute(
            actor_role=actor_role,
            actor_user_id=actor_user_id,
            target_instructor_id=target_instructor_id,
            date_range=date_range,
        )
        return await self._exporter.export_instructor_stats(stats, fmt)


class ExportAdminReportUseCase:
    def __init__(
        self, report_reader: AdminReportReadPort, exporter: ReportExporterPort
    ) -> None:
        self._getter = GetAdminFinancialReportUseCase(report_reader)
        self._exporter = exporter

    async def execute(
        self,
        *,
        actor_role: Role,
        date_range: DateRange,
        fmt: Literal["XLSX", "PDF"],
    ) -> bytes:
        report = await self._getter.execute(actor_role=actor_role, date_range=date_range)
        return await self._exporter.export_admin_report(report, fmt)
