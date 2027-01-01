from __future__ import annotations

import json
import unittest
from dataclasses import asdict
from datetime import UTC, datetime

from beraghs.modules.analytics.application.ports import DateRange
from beraghs.modules.analytics.infrastructure.fake_analytics_adapters import (
    FakeAnalyticsReadStore,
    FakeSaleRecord,
)
from beraghs.modules.catalog.application.ports import (
    CourseSummary,
    DanceStyleSummary,
    InstructorSummary,
    LessonRecord,
)
from beraghs.modules.catalog.infrastructure.fake_catalog_repository import FakeCatalogRepository
from beraghs.modules.enrollments.infrastructure.fake_enrollment_repository import (
    FakeEnrollmentRepository,
)
from beraghs.modules.identity.infrastructure.fake_user_repository import FakeUserRepository
from beraghs.modules.learning.application.ports import LessonProgressRecord
from beraghs.modules.learning.infrastructure.fake_learning_adapters import (
    FakeLessonProgressRepository,
)
from beraghs.modules.notifications.infrastructure.fake_notification_outbox import (
    FakeNotificationOutbox,
)
from beraghs.modules.orders.application.ports import OrderRecord, PaymentReceiptRecord
from beraghs.modules.orders.infrastructure.fake_order_repository import FakeOrderRepository
from beraghs.modules.settings.infrastructure.fake_settings_repository import FakeSettingsRepository
from beraghs.shared.fakes import FakeIdGenerator, FakeUnitOfWork
from beraghs.shared.kernel import BankCardSnapshot, DuplicateActiveOrderError, create_money

FORBIDDEN_INSTRUCTOR_KEYS = (
    "revenue",
    "price",
    "amount",
    "total_revenue",
    "card_number",
    "phone",
    "username",
    "telegram_id",
    "student_id",
    "first_name",
)


def seed_catalog() -> FakeCatalogRepository:
    return FakeCatalogRepository(
        styles=[
            DanceStyleSummary("style-salsa", "Salsa", "سالسا", None, None, 2),
            DanceStyleSummary("style-bachata", "Bachata", "باچاتا", None, None, 1),
            DanceStyleSummary("style-empty", "Kizomba", "کیزومبا", None, None, 0),
        ],
        instructors=[
            InstructorSummary("inst-maria", "Maria", "ماریا", None, None, 1, 0),
            InstructorSummary("inst-draft", "Drafty", "پیش‌نویس", None, None, 0, 0),
        ],
        courses=[
            *[
                CourseSummary(
                    f"course-{i}",
                    "style-bachata",
                    "inst-maria",
                    f"Bachata {i}",
                    f"باچاتا {i}",
                    None,
                    "BEGINNER",
                    create_money(25_000_000),
                    "PUBLISHED",
                    1,
                    1,
                )
                for i in range(1, 7)
            ],
            CourseSummary(
                "course-salsa-1",
                "style-salsa",
                "inst-maria",
                "Salsa Intro",
                "مقدمات سالسا",
                None,
                "BEGINNER",
                create_money(29_000_000),
                "PUBLISHED",
                1,
                1,
            ),
            CourseSummary(
                "course-draft-only",
                "style-empty",
                "inst-draft",
                "Kizomba Draft",
                "پیش‌نویس",
                None,
                "BEGINNER",
                create_money(32_000_000),
                "DRAFT",
                1,
                0,
            ),
        ],
        lessons=[
            LessonRecord(
                "lesson-1",
                "ch-1",
                "course-1",
                "درس اول",
                "Lesson 1",
                None,
                None,
                "FREE_PREVIEW",
                False,
                "PUBLISHED",
                1,
            )
        ],
    )


def seed_analytics() -> FakeAnalyticsReadStore:
    return FakeAnalyticsReadStore(
        [
            FakeSaleRecord(
                "o1", "s1", "c1", "Bachata 1", "inst-maria", 25_000_000, "APPROVED",
                datetime(2026, 1, 10, 10, 0, tzinfo=UTC),
            ),
            FakeSaleRecord(
                "o2", "s2", "c2", "Salsa 1", "inst-maria", 32_000_000, "APPROVED",
                datetime(2026, 1, 15, 10, 0, tzinfo=UTC),
            ),
            FakeSaleRecord(
                "o3", "s3", "c1", "Bachata 1", "inst-maria", 25_000_000, "REJECTED",
                datetime(2026, 1, 18, 10, 0, tzinfo=UTC),
            ),
        ]
    )


class TestModuleContractsAgainstFakes(unittest.IsolatedAsyncioTestCase):
    """Reusable contract checks verifying all 8 Fake repositories obey locked ports."""

    async def test_user_repository_contract(self) -> None:
        repo = FakeUserRepository(FakeIdGenerator())
        first = await repo.upsert_from_telegram(
            telegram_id=9001001, username="sara", first_name="Sara", last_name=None
        )
        self.assertEqual(first.role, "STUDENT")
        second = await repo.upsert_from_telegram(
            telegram_id=9001001, username="sara_new", first_name="Sara", last_name="K"
        )
        self.assertEqual(second.id, first.id)
        await repo.set_role(first.id, "INSTRUCTOR")
        relogin = await repo.upsert_from_telegram(
            telegram_id=9001001, username="sara_3", first_name="Sara", last_name="K"
        )
        self.assertEqual(relogin.role, "INSTRUCTOR")
        await repo.set_active(first.id, False)
        self.assertFalse((await repo.find_by_id(first.id)).is_active)  # type: ignore[union-attr]

    async def test_catalog_repository_contract(self) -> None:
        repo = seed_catalog()
        styles = await repo.list_active_styles_with_published_courses()
        self.assertEqual([s.id for s in styles], ["style-bachata", "style-salsa"])
        instructors = await repo.list_instructors_for_style("style-bachata", 1, 10)
        self.assertEqual(len(instructors), 1)
        self.assertEqual(instructors[0].published_course_count, 6)
        self.assertEqual(len(await repo.list_published_courses_by_instructor("inst-maria", 1, 5)), 5)
        self.assertEqual(len(await repo.list_published_courses_by_instructor("inst-maria", 2, 5)), 2)
        await repo.set_lesson_visibility("lesson-1", "HIDDEN")
        self.assertEqual((await repo.get_lesson_by_id("lesson-1")).visibility, "HIDDEN")  # type: ignore[union-attr]

    async def test_settings_repository_contract(self) -> None:
        repo = FakeSettingsRepository()
        before = await repo.get_bank_card_settings()
        await repo.update_bank_card_settings(
            BankCardSnapshot("6219-8610-1234-5678", "Beraghs Studio", "Include order code"),
            "admin-1",
        )
        after = await repo.get_bank_card_settings()
        self.assertEqual(after.card_number, "6219861012345678")
        self.assertNotEqual(before.card_number, after.card_number)

    async def test_order_repository_contract(self) -> None:
        uow = FakeUnitOfWork()
        orders = FakeOrderRepository(uow)
        now = datetime(2026, 1, 1, 10, 0, tzinfo=UTC)
        card = BankCardSnapshot("6037997100000001", "Academy", "note")
        await orders.save(
            OrderRecord("ord-1", "DA-1404-000001", "stu-1", "c-1", create_money(25_000_000), card, "PENDING_PAYMENT", now, now)
        )
        with self.assertRaises(DuplicateActiveOrderError):
            await orders.save(
                OrderRecord("ord-2", "DA-1404-000002", "stu-1", "c-1", create_money(25_000_000), card, "PENDING_REVIEW", now, now)
            )
        await orders.save(
            OrderRecord("ord-1", "DA-1404-000001", "stu-1", "c-1", create_money(25_000_000), card, "REJECTED", now, now)
        )
        self.assertIsNone(await orders.find_active_for_student_and_course("stu-1", "c-1"))
        await orders.append_receipt(
            PaymentReceiptRecord("rcp-1", "ord-1", 1, "tg-1", "try 1", "PENDING", None, None, None, now)
        )
        await uow.run(
            lambda tx: orders.update_receipt_status(
                receipt_id="rcp-1",
                status="REJECTED",
                rejection_reason="Blurry photo",
                reviewed_by="admin-1",
                reviewed_at=now,
                tx=tx,
            )
        )
        reloaded = await orders.find_by_id("ord-1")
        self.assertEqual(reloaded.receipts[0].rejection_reason, "Blurry photo")  # type: ignore[union-attr]

    async def test_enrollment_repository_contract(self) -> None:
        uow = FakeUnitOfWork()
        enrollments = FakeEnrollmentRepository(uow)
        t1 = datetime(2026, 1, 1, tzinfo=UTC)
        t2 = datetime(2026, 2, 1, tzinfo=UTC)
        first = await uow.run(
            lambda tx: enrollments.grant_or_reactivate(
                enrollment_id="enr-1", student_id="s1", course_id="c1", order_id="o1", granted_at=t1, tx=tx
            )
        )
        self.assertEqual(first.status, "ACTIVE")
        same = await uow.run(
            lambda tx: enrollments.grant_or_reactivate(
                enrollment_id="enr-2", student_id="s1", course_id="c1", order_id="o1", granted_at=t1, tx=tx
            )
        )
        self.assertEqual(same.id, "enr-1")
        await uow.run(
            lambda tx: enrollments.revoke(student_id="s1", course_id="c1", revoked_at=t2, reason="Refund", tx=tx)
        )
        self.assertEqual((await enrollments.find_by_student_and_course("s1", "c1")).status, "REVOKED")  # type: ignore[union-attr]

    async def test_lesson_progress_contract(self) -> None:
        repo = FakeLessonProgressRepository()
        await repo.upsert(LessonProgressRecord("s1", "l1", "c1", 45, False, datetime(2026, 1, 1, 10, 0, tzinfo=UTC)))
        await repo.upsert(LessonProgressRecord("s1", "l2", "c1", 120, True, datetime(2026, 1, 1, 10, 10, tzinfo=UTC)))
        self.assertEqual(len(await repo.list_by_student_and_course("s1", "c1")), 2)
        self.assertEqual((await repo.find_last_viewed_for_course("s1", "c1")).lesson_id, "l2")  # type: ignore[union-attr]

    async def test_analytics_zero_pii_contract(self) -> None:
        store = seed_analytics()
        dr = DateRange(
            datetime(2026, 1, 1, tzinfo=UTC),
            datetime(2026, 1, 31, 23, 59, tzinfo=UTC),
            "MONTH",
        )
        inst_dto = await store.get_stats_for_instructor("inst-maria", dr)
        serialized = json.dumps(asdict(inst_dto))
        for forbidden in FORBIDDEN_INSTRUCTOR_KEYS:
            self.assertNotIn(f'"{forbidden}"', serialized)
        self.assertEqual(inst_dto.total_sales_count, 2)
        self.assertEqual(inst_dto.unique_buying_students_count, 2)

        admin_dto = await store.get_financial_report(dr)
        self.assertEqual(admin_dto.total_revenue.currency, "IRR")
        self.assertEqual(admin_dto.total_revenue.amount, 57_000_000)
        self.assertEqual(admin_dto.rejected_count, 1)

    async def test_notification_outbox_contract(self) -> None:
        uow = FakeUnitOfWork()
        outbox = FakeNotificationOutbox(uow)
        now = datetime(2026, 1, 1, tzinfo=UTC)
        await uow.run(
            lambda tx: outbox.enqueue(
                event_id="evt-1",
                event_type="PAYMENT_APPROVED",
                recipient_user_id="s1",
                payload_json={"order_number": "DA-1404-000001"},
                created_at=now,
                tx=tx,
            )
        )
        self.assertEqual(len(await outbox.list_pending(10)), 1)
        await outbox.mark_failed("evt-1", "timeout")
        self.assertEqual((await outbox.list_pending(10))[0].attempts, 1)
        await outbox.mark_sent("evt-1", now)
        self.assertEqual(len(await outbox.list_pending(10)), 0)


if __name__ == "__main__":
    unittest.main()
