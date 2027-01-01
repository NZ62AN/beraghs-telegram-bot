from __future__ import annotations

from beraghs.shared.db.postgres_uow import PostgresUnitOfWork
from beraghs.shared.kernel.money import create_money

from ..application.ports import (
    AdminCourseFinancialRow,
    AdminFinancialReportDTO,
    AdminReportReadPort,
    DateRange,
    InstructorCourseSalesRow,
    InstructorStatsDTO,
    InstructorStatsReadPort,
    InstructorTrendPoint,
)


class PostgresInstructorStatsReadStore(InstructorStatsReadPort):
    """Segregated read-only SQL query: NEVER selects amount_irr, price_irr, card data, or buyer PII."""

    def __init__(self, uow: PostgresUnitOfWork) -> None:
        self._uow = uow

    async def get_stats_for_instructor(
        self, instructor_id: str, date_range: DateRange
    ) -> InstructorStatsDTO:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT COUNT(o.id)::int AS total_sales_count,
                       COUNT(DISTINCT o.student_id)::int AS unique_buying_students_count
                FROM orders o
                JOIN courses c ON c.id = o.course_id
                WHERE c.instructor_id = %s
                  AND o.status = 'APPROVED'
                  AND o.updated_at >= %s
                  AND o.updated_at <= %s
                """,
                (instructor_id, date_range.from_dt, date_range.to_dt),
            )
            totals = await cur.fetchone() or {"total_sales_count": 0, "unique_buying_students_count": 0}

            await cur.execute(
                """
                SELECT c.id AS course_id, c.title_en AS course_title_en,
                       COUNT(o.id)::int AS sales_count
                FROM orders o
                JOIN courses c ON c.id = o.course_id
                WHERE c.instructor_id = %s
                  AND o.status = 'APPROVED'
                  AND o.updated_at >= %s
                  AND o.updated_at <= %s
                GROUP BY c.id, c.title_en
                ORDER BY sales_count DESC, c.title_en ASC
                """,
                (instructor_id, date_range.from_dt, date_range.to_dt),
            )
            by_course = tuple(
                InstructorCourseSalesRow(
                    course_id=str(r["course_id"]),
                    course_title_en=str(r["course_title_en"]),
                    sales_count=int(r["sales_count"]),
                )
                for r in await cur.fetchall()
            )

            await cur.execute(
                """
                SELECT DATE(o.updated_at AT TIME ZONE 'UTC')::text AS bucket_date_iso,
                       COUNT(o.id)::int AS sales_count
                FROM orders o
                JOIN courses c ON c.id = o.course_id
                WHERE c.instructor_id = %s
                  AND o.status = 'APPROVED'
                  AND o.updated_at >= %s
                  AND o.updated_at <= %s
                GROUP BY bucket_date_iso
                ORDER BY bucket_date_iso ASC
                """,
                (instructor_id, date_range.from_dt, date_range.to_dt),
            )
            trend = tuple(
                InstructorTrendPoint(
                    bucket_date_iso=str(r["bucket_date_iso"]),
                    sales_count=int(r["sales_count"]),
                )
                for r in await cur.fetchall()
            )

            return InstructorStatsDTO(
                total_sales_count=int(totals["total_sales_count"]),
                unique_buying_students_count=int(totals["unique_buying_students_count"]),
                by_course=by_course,
                trend=trend,
            )


class PostgresAdminReportReadStore(AdminReportReadPort):
    """ADMIN-only financial reporting in exact integer IRR (BIGINT)."""

    def __init__(self, uow: PostgresUnitOfWork) -> None:
        self._uow = uow

    async def get_financial_report(self, date_range: DateRange) -> AdminFinancialReportDTO:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT
                    COUNT(*) FILTER (WHERE status = 'APPROVED')::int AS approved_count,
                    COUNT(*) FILTER (WHERE status = 'REJECTED')::int AS rejected_count,
                    COALESCE(SUM(amount_irr) FILTER (WHERE status = 'APPROVED'), 0)::bigint AS total_revenue_irr
                FROM orders
                WHERE updated_at >= %s AND updated_at <= %s
                """,
                (date_range.from_dt, date_range.to_dt),
            )
            summary = await cur.fetchone() or {
                "approved_count": 0,
                "rejected_count": 0,
                "total_revenue_irr": 0,
            }

            await cur.execute(
                """
                SELECT c.id AS course_id, c.title_en AS course_title_en,
                       COUNT(o.id)::int AS sales_count,
                       COALESCE(SUM(o.amount_irr), 0)::bigint AS revenue_irr
                FROM orders o
                JOIN courses c ON c.id = o.course_id
                WHERE o.status = 'APPROVED'
                  AND o.updated_at >= %s
                  AND o.updated_at <= %s
                GROUP BY c.id, c.title_en
                ORDER BY revenue_irr DESC
                """,
                (date_range.from_dt, date_range.to_dt),
            )
            by_course = tuple(
                AdminCourseFinancialRow(
                    course_id=str(r["course_id"]),
                    course_title_en=str(r["course_title_en"]),
                    sales_count=int(r["sales_count"]),
                    revenue=create_money(int(r["revenue_irr"])),
                )
                for r in await cur.fetchall()
            )

            return AdminFinancialReportDTO(
                total_sales_count=int(summary["approved_count"]),
                total_revenue=create_money(int(summary["total_revenue_irr"])),
                approved_count=int(summary["approved_count"]),
                rejected_count=int(summary["rejected_count"]),
                by_course=by_course,
            )
