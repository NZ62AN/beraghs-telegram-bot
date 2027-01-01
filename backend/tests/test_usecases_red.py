from __future__ import annotations

import importlib
import unittest
from datetime import UTC, datetime

from beraghs.modules.analytics.application.ports import DateRange
from beraghs.modules.analytics.infrastructure.fake_analytics_adapters import FakeReportExporter
from beraghs.modules.catalog.application.ports import LessonAssetRecord, LessonRecord
from beraghs.modules.catalog.infrastructure.fake_catalog_repository import FakeCatalogRepository
from beraghs.modules.enrollments.infrastructure.fake_enrollment_repository import (
    FakeEnrollmentRepository,
)
from beraghs.modules.identity.infrastructure.fake_user_repository import FakeUserRepository
from beraghs.modules.learning.infrastructure.fake_learning_adapters import (
    FakeLessonProgressRepository,
    FakeMediaStorage,
)
from beraghs.modules.notifications.infrastructure.fake_notification_outbox import (
    FakeNotificationOutbox,
    FakeNotificationSender,
)
from beraghs.modules.orders.infrastructure.fake_order_repository import FakeOrderRepository
from beraghs.modules.settings.infrastructure.fake_settings_repository import FakeSettingsRepository
from beraghs.shared.fakes import FakeClock, FakeIdGenerator, FakeUnitOfWork
from beraghs.shared.kernel import (
    AccessDeniedError,
    BankCardSnapshot,
    DuplicateActiveOrderError,
    ValidationError,
)
from tests.test_contracts import seed_analytics, seed_catalog


class TestPhase1TddRedUseCases(unittest.IsolatedAsyncioTestCase):
    """BRG-004..BRG-011 TDD Red specs. Expected to fail until Phase 2 adds use_cases.py."""

    async def test_brg_004_identity_usecases(self) -> None:
        mod = importlib.import_module("beraghs.modules.identity.application.use_cases")
        repo = FakeUserRepository(FakeIdGenerator())
        auth = mod.AuthenticateTelegramUserUseCase(repo)
        user = await auth.execute(telegram_id=10101, username="mina", first_name="Mina", last_name=None)
        self.assertEqual(user.role, "STUDENT")
        repeat = await auth.execute(telegram_id=10101, username="mina2", first_name="Mina", last_name="A")
        self.assertEqual(repeat.id, user.id)

        await repo.set_active(user.id, False)
        with self.assertRaises(AccessDeniedError):
            await auth.execute(telegram_id=10101, username="mina2", first_name="Mina", last_name="A")

    async def test_brg_005_catalog_usecases(self) -> None:
        mod = importlib.import_module("beraghs.modules.catalog.application.use_cases")
        repo = seed_catalog()
        lister = mod.ListInstructorCoursesUseCase(repo)
        result = await lister.execute(instructor_id="inst-maria", page=1, requested_limit=50)
        self.assertEqual(len(result.items), 5)
        self.assertTrue(result.has_next_page)

        toggle = mod.SetLessonVisibilityUseCase(repo)
        with self.assertRaises(AccessDeniedError):
            await toggle.execute(actor_role="INSTRUCTOR", lesson_id="lesson-1", visibility="HIDDEN")

    async def test_brg_006_settings_usecases(self) -> None:
        mod = importlib.import_module("beraghs.modules.settings.application.use_cases")
        repo = FakeSettingsRepository()
        update = mod.UpdateBankCardSettingsUseCase(repo)
        with self.assertRaises(AccessDeniedError):
            await update.execute(
                actor_role="INSTRUCTOR",
                actor_user_id="i1",
                card_number="6219861012345678",
                card_holder="No",
                payment_note="",
            )
        await update.execute(
            actor_role="ADMIN",
            actor_user_id="a1",
            card_number="6219-8610-9999-8888",
            card_holder="Beraghs Academy",
            payment_note="Write order code",
        )
        current = await mod.GetPaymentSettingsUseCase(repo).execute()
        self.assertEqual(current.card_number, "6219861099998888")

    async def test_brg_007_orders_usecases(self) -> None:
        mod = importlib.import_module("beraghs.modules.orders.application.use_cases")
        clock = FakeClock("2026-02-01T12:00:00+00:00")
        ids = FakeIdGenerator()
        uow = FakeUnitOfWork()
        orders = FakeOrderRepository(uow)
        enrollments = FakeEnrollmentRepository(uow)
        outbox = FakeNotificationOutbox(uow)
        settings = FakeSettingsRepository(BankCardSnapshot("6037997100001111", "Original", "Note"))
        catalog = seed_catalog()

        create = mod.CreateOrderUseCase(orders=orders, catalog=catalog, settings=settings, clock=clock, ids=ids)
        attach = mod.AttachReceiptUseCase(orders=orders, outbox=outbox, clock=clock, ids=ids)
        reject = mod.RejectOrderUseCase(orders=orders, outbox=outbox, uow=uow, clock=clock, ids=ids)
        approve = mod.ApproveOrderUseCase(
            orders=orders, enrollments=enrollments, outbox=outbox, uow=uow, clock=clock, ids=ids
        )

        order = await create.execute(student_id="s1", course_id="course-1", jalali_year=1404, sequence=1)
        self.assertEqual(order.amount_snapshot.currency, "IRR")
        with self.assertRaises(DuplicateActiveOrderError):
            await create.execute(student_id="s1", course_id="course-1", jalali_year=1404, sequence=2)

        await attach.execute(order_id=order.id, student_id="s1", telegram_file_id="p1", student_note=None)
        with self.assertRaises(ValidationError):
            await reject.execute(actor_role="ADMIN", actor_user_id="a1", order_id=order.id, reason="   ")
        await reject.execute(actor_role="ADMIN", actor_user_id="a1", order_id=order.id, reason="Unreadable")
        await attach.execute(order_id=order.id, student_id="s1", telegram_file_id="p2", student_note="fixed")
        await approve.execute(actor_role="ADMIN", actor_user_id="a1", order_id=order.id)

        self.assertEqual((await orders.find_by_id(order.id)).status, "APPROVED")  # type: ignore[union-attr]
        self.assertEqual((await enrollments.find_by_student_and_course("s1", "course-1")).status, "ACTIVE")  # type: ignore[union-attr]

    async def test_brg_008_enrollments_usecases(self) -> None:
        mod = importlib.import_module("beraghs.modules.enrollments.application.use_cases")
        uow = FakeUnitOfWork()
        clock = FakeClock("2026-03-01T00:00:00+00:00")
        ids = FakeIdGenerator()
        enrollments = FakeEnrollmentRepository(uow)
        outbox = FakeNotificationOutbox(uow)
        await uow.run(
            lambda tx: enrollments.grant_or_reactivate(
                enrollment_id=ids.next_uuid(),
                student_id="s1",
                course_id="c1",
                order_id="o1",
                granted_at=clock.now(),
                tx=tx,
            )
        )
        clock.advance_days(365 * 5)
        self.assertTrue(await mod.HasActiveEnrollmentUseCase(enrollments).execute("s1", "c1"))

        revoke = mod.RevokeEnrollmentUseCase(enrollments=enrollments, outbox=outbox, uow=uow, clock=clock, ids=ids)
        with self.assertRaises(ValidationError):
            await revoke.execute(actor_role="ADMIN", student_id="s1", course_id="c1", reason="  ")
        await revoke.execute(actor_role="ADMIN", student_id="s1", course_id="c1", reason="Refund")
        self.assertEqual((await enrollments.find_by_student_and_course("s1", "c1")).status, "REVOKED")  # type: ignore[union-attr]

    async def test_brg_009_learning_usecases(self) -> None:
        mod = importlib.import_module("beraghs.modules.learning.application.use_cases")
        uow = FakeUnitOfWork()
        clock = FakeClock("2026-04-01T10:00:00+00:00")
        catalog = FakeCatalogRepository(
            lessons=[
                LessonRecord("l-free", "ch-1", "c-1", "پیش‌نمایش", "Preview", None, "Tip", "FREE_PREVIEW", False, "PUBLISHED", 1),
                LessonRecord("l-paid", "ch-1", "c-1", "اصلی", "Paid", None, None, "PAID_ONLY", False, "PUBLISHED", 2),
                LessonRecord("l-hidden", "ch-1", "c-1", "مخفی", "Hidden", None, None, "HIDDEN", False, "PUBLISHED", 3),
            ],
            assets=[
                LessonAssetRecord("a1", "l-paid", "VIDEO", "ویدیو", None, "tg-vault-1", -1001234567890, 42, None, 320, 1)
            ],
        )
        enrollments = FakeEnrollmentRepository(uow)
        await uow.run(
            lambda tx: enrollments.grant_or_reactivate(
                enrollment_id="enr-1", student_id="buyer", course_id="c-1", order_id="o1", granted_at=clock.now(), tx=tx
            )
        )
        media = FakeMediaStorage()
        policy = mod.EvaluateLessonAccessUseCase(catalog, enrollments)
        self.assertTrue((await policy.execute(student_id="guest", lesson_id="l-free")).allowed)
        self.assertFalse((await policy.execute(student_id="guest", lesson_id="l-paid")).allowed)
        self.assertFalse((await policy.execute(student_id="buyer", lesson_id="l-hidden")).allowed)

        await mod.DeliverLessonAssetsUseCase(catalog, enrollments, media).execute(
            student_id="buyer", chat_id=555666, lesson_id="l-paid"
        )
        self.assertEqual(media.deliveries[0].protect_content, True)

        progress = FakeLessonProgressRepository()
        summary = await mod.GetCourseProgressUseCase(catalog, progress).execute(
            student_id="buyer", course_id="c-1", current_lesson_id="l-free"
        )
        self.assertEqual(summary.visible_total, 2)
        self.assertEqual(summary.next_lesson_id, "l-paid")

    async def test_brg_010_analytics_usecases(self) -> None:
        mod = importlib.import_module("beraghs.modules.analytics.application.use_cases")
        store = seed_analytics()
        dr = DateRange(
            datetime(2026, 1, 1, tzinfo=UTC),
            datetime(2026, 1, 31, 23, 59, tzinfo=UTC),
            "MONTH",
        )
        with self.assertRaises(AccessDeniedError):
            await mod.GetAdminFinancialReportUseCase(store).execute(actor_role="INSTRUCTOR", date_range=dr)
        exporter = FakeReportExporter()
        data = await mod.ExportInstructorStatsUseCase(store, exporter).execute(
            actor_role="INSTRUCTOR",
            actor_user_id="inst-maria",
            target_instructor_id="inst-maria",
            date_range=dr,
            fmt="XLSX",
        )
        self.assertGreater(len(data), 0)

    async def test_brg_011_notifications_usecases(self) -> None:
        mod = importlib.import_module("beraghs.modules.notifications.application.use_cases")
        uow = FakeUnitOfWork()
        clock = FakeClock("2026-05-01T12:00:00+00:00")
        users = FakeUserRepository(FakeIdGenerator())
        outbox = FakeNotificationOutbox(uow)
        sender = FakeNotificationSender()
        sender.fail_next_count = 1
        student = await users.upsert_from_telegram(telegram_id=1001, username="stu", first_name="S", last_name=None)
        instructor = await users.upsert_from_telegram(telegram_id=2002, username="inst", first_name="I", last_name=None)
        await users.set_role(instructor.id, "INSTRUCTOR")

        await outbox.enqueue(event_id="e1", event_type="PAYMENT_APPROVED", recipient_user_id=student.id, payload_json={}, created_at=clock.now())
        await outbox.enqueue(event_id="e2", event_type="PAYMENT_APPROVED", recipient_user_id=instructor.id, payload_json={}, created_at=clock.now())

        dispatch = mod.DispatchPendingNotificationsUseCase(outbox=outbox, users=users, sender=sender, clock=clock)
        run1 = await dispatch.execute(10)
        self.assertEqual(run1.failed_count, 1)
        self.assertEqual(run1.skipped_count, 1)
        run2 = await dispatch.execute(10)
        self.assertEqual(run2.sent_count, 1)


if __name__ == "__main__":
    unittest.main()
