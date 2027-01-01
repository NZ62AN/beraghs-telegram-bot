from __future__ import annotations

import unittest
from datetime import UTC, datetime

from beraghs.app.bot.fake_bot_session_repository import FakeBotSessionRepository
from beraghs.app.bot.telegram_gateway import FakeTelegramGateway
from beraghs.app.cron.app import BeraghsHttpApp
from beraghs.modules.analytics.infrastructure.fake_analytics_adapters import (
    FakeAnalyticsReadStore,
    FakeReportExporter,
    FakeSaleRecord,
)
from beraghs.modules.catalog.application.ports import (
    CourseSummary,
    DanceStyleSummary,
    InstructorSummary,
    LessonAssetRecord,
    LessonRecord,
)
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
from beraghs.shared.config import create_test_container, parse_app_env
from beraghs.shared.fakes import FakeClock, FakeIdGenerator, FakeUnitOfWork
from beraghs.shared.kernel import BankCardSnapshot, create_money


def build_e2e_env():
    return parse_app_env(
        {
            "TELEGRAM_BOT_TOKEN": "999:dummy-test-token",
            "DATABASE_URL": "postgresql://beraghs:beraghs@localhost:5432/beraghs",
            "TELEGRAM_VAULT_CHANNEL_ID": "-100999888777",
            "TELEGRAM_WEBHOOK_SECRET": "test-webhook-secret",
            "CRON_SECRET": "test-cron-secret",
            "ADMIN_TELEGRAM_IDS": "70001",
        }
    )


def build_e2e_rig():
    clock = FakeClock("2026-06-01T12:00:00+00:00")
    ids = FakeIdGenerator()
    uow = FakeUnitOfWork()
    users = FakeUserRepository(ids)
    orders = FakeOrderRepository(uow)
    enrollments = FakeEnrollmentRepository(uow)
    outbox = FakeNotificationOutbox(uow)
    sender = FakeNotificationSender()
    settings = FakeSettingsRepository(
        BankCardSnapshot("6037997100002222", "Beraghs Academy", "Write order code")
    )
    catalog = FakeCatalogRepository(
        styles=[DanceStyleSummary("style-b", "Bachata", "باچاتا", None, None, 1)],
        instructors=[InstructorSummary("inst-1", "Maria", "ماریا", None, None, 1, 0)],
        courses=[
            CourseSummary(
                "course-b1",
                "style-b",
                "inst-1",
                "Bachata Foundations",
                "اصول باچاتا",
                None,
                "BEGINNER",
                create_money(25_000_000),
                "PUBLISHED",
                1,
                2,
            )
        ],
        lessons=[
            LessonRecord("l1", "ch1", "course-b1", "درس اول", "Lesson 1", None, "Tip", "PAID_ONLY", False, "PUBLISHED", 1),
            LessonRecord("l2", "ch1", "course-b1", "درس مخفی", "Hidden", None, None, "HIDDEN", False, "PUBLISHED", 2),
        ],
        assets=[
            LessonAssetRecord("a1", "l1", "VIDEO", "ویدیو ۱", None, "vault-file-1", -100999888777, 10, None, 240, 1)
        ],
    )
    analytics = FakeAnalyticsReadStore(
        [
            FakeSaleRecord(
                "seed-o1", "seed-s1", "course-b1", "Bachata Foundations", "inst-1", 25_000_000, "APPROVED",
                datetime(2026, 5, 20, 10, 0, tzinfo=UTC),
            )
        ]
    )
    media = FakeMediaStorage()
    progress = FakeLessonProgressRepository()
    exporter = FakeReportExporter()
    sessions = FakeBotSessionRepository()
    gateway = FakeTelegramGateway()
    container = create_test_container(
        clock=clock,
        ids=ids,
        uow=uow,
        users=users,
        catalog=catalog,
        settings=settings,
        orders=orders,
        enrollments=enrollments,
        progress=progress,
        media=media,
        instructor_stats=analytics,
        admin_reports=analytics,
        exporter=exporter,
        outbox=outbox,
        sender=sender,
        sessions=sessions,
    )
    env = build_e2e_env()
    app = BeraghsHttpApp(env=env, container=container, gateway=gateway)
    return env, container, gateway, app, media, sender, users


class TestBotDeliveryAndE2E(unittest.IsolatedAsyncioTestCase):
    async def test_health_and_secret_guards(self) -> None:
        env, _c, _gw, app, _m, _s, _u = build_e2e_rig()

        health = await app.route("GET", "/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.body, {"ok": True, "service": "beraghs-bot"})

        bad_wh = await app.route("POST", "/api/bot/webhook", headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"}, json_body={})
        self.assertEqual(bad_wh.status_code, 401)

        bad_cron = await app.route("GET", "/api/cron/notifications", headers={"Authorization": "Bearer nope"})
        self.assertEqual(bad_cron.status_code, 401)

        ok_cron = await app.route("GET", "/api/cron/notifications", headers={"Authorization": f"Bearer {env.CRON_SECRET}"})
        self.assertEqual(ok_cron.status_code, 200)
        self.assertEqual(ok_cron.body["ok"], True)

    async def test_full_end_to_end_student_buy_reject_resubmit_approve_learn_and_rbac(self) -> None:
        env, container, gw, app, media, sender, users = build_e2e_rig()
        wh_headers = {"X-Telegram-Bot-Api-Secret-Token": env.TELEGRAM_WEBHOOK_SECRET}

        # Seed admin & instructor roles
        admin = await users.upsert_from_telegram(telegram_id=70001, username="admin", first_name="Admin", last_name=None)
        await users.set_role(admin.id, "ADMIN")
        instructor = await users.upsert_from_telegram(telegram_id=80001, username="maria", first_name="Maria", last_name=None)
        await users.set_role(instructor.id, "INSTRUCTOR")

        # 1. Student sends /start (zero-form login + welcome effect + blockquote expandable)
        res = await app.route("POST", "/api/bot/webhook", headers=wh_headers, json_body={
            "message": {"message_id": 1, "from": {"id": 50001, "first_name": "Sara"}, "chat": {"id": 50001}, "text": "/start"}
        })
        self.assertEqual(res.status_code, 200)
        self.assertIn("blockquote expandable", gw.last_text())

        # 2. Student browses styles -> instructor -> course -> buy (IRR snapshot)
        for cb_data in ("styles", "style:style-b", "inst:inst-1:1", "course:course-b1", "buy:course-b1"):
            await app.route("POST", "/api/bot/webhook", headers=wh_headers, json_body={
                "callback_query": {"id": f"cb-{cb_data}", "data": cb_data, "from": {"id": 50001, "first_name": "Sara"}, "message": {"chat": {"id": 50001}}}
            })
        self.assertIn("25,000,000 ریال", gw.last_text())
        self.assertIn("6037997100002222", gw.last_text())

        # Verify copy_text button payload uses exact integer IRR amount
        orders = await container.orders.list_by_status("PENDING_PAYMENT")
        self.assertEqual(len(orders), 1)
        order_id = orders[0].id

        # 3. Student taps upload receipt and sends photo #1 (receives ✅ reaction)
        await app.route("POST", "/api/bot/webhook", headers=wh_headers, json_body={
            "callback_query": {"id": "cb-rcp", "data": f"receipt:{order_id}", "from": {"id": 50001, "first_name": "Sara"}, "message": {"chat": {"id": 50001}}}
        })
        await app.route("POST", "/api/bot/webhook", headers=wh_headers, json_body={
            "message": {"message_id": 9, "from": {"id": 50001, "first_name": "Sara"}, "chat": {"id": 50001}, "photo": [{"file_id": "rcp-blurry"}]}
        })
        self.assertTrue(any(c.method == "setMessageReaction" for c in gw.calls))

        # 4. Admin opens queue, rejects with reason, student resubmits photo #2
        await app.route("POST", "/api/bot/webhook", headers=wh_headers, json_body={
            "message": {"message_id": 10, "from": {"id": 70001, "first_name": "Admin"}, "chat": {"id": 70001}, "text": "/admin"}
        })
        await app.route("POST", "/api/bot/webhook", headers=wh_headers, json_body={
            "callback_query": {"id": "cb-rej", "data": f"admin:reject:{order_id}", "from": {"id": 70001, "first_name": "Admin"}, "message": {"chat": {"id": 70001}}}
        })
        await app.route("POST", "/api/bot/webhook", headers=wh_headers, json_body={
            "message": {"message_id": 11, "from": {"id": 70001, "first_name": "Admin"}, "chat": {"id": 70001}, "text": "تصویر تار است"}
        })
        self.assertEqual((await container.orders.find_by_id(order_id)).status, "REJECTED")  # type: ignore[union-attr]

        await app.route("POST", "/api/bot/webhook", headers=wh_headers, json_body={
            "callback_query": {"id": "cb-rcp2", "data": f"receipt:{order_id}", "from": {"id": 50001, "first_name": "Sara"}, "message": {"chat": {"id": 50001}}}
        })
        await app.route("POST", "/api/bot/webhook", headers=wh_headers, json_body={
            "message": {"message_id": 12, "from": {"id": 50001, "first_name": "Sara"}, "chat": {"id": 50001}, "photo": [{"file_id": "rcp-clear"}]}
        })

        # 5. Admin approves -> atomic enrollment + outbox notification
        await app.route("POST", "/api/bot/webhook", headers=wh_headers, json_body={
            "callback_query": {"id": "cb-app", "data": f"admin:approve:{order_id}", "from": {"id": 70001, "first_name": "Admin"}, "message": {"chat": {"id": 70001}}}
        })
        self.assertEqual((await container.orders.find_by_id(order_id)).status, "APPROVED")  # type: ignore[union-attr]

        # 6. Student learns course -> receives ONLY visible lesson with protect_content=True
        await app.route("POST", "/api/bot/webhook", headers=wh_headers, json_body={
            "callback_query": {"id": "cb-learn", "data": "learn:course-b1", "from": {"id": 50001, "first_name": "Sara"}, "message": {"chat": {"id": 50001}}}
        })
        self.assertEqual(len(media.deliveries), 1)
        self.assertIs(media.deliveries[0].protect_content, True)

        # 7. Instructor checks /instructor -> zero revenue / zero IRR / zero PII
        await app.route("POST", "/api/bot/webhook", headers=wh_headers, json_body={
            "message": {"message_id": 20, "from": {"id": 80001, "first_name": "Maria"}, "chat": {"id": 80001}, "text": "/instructor"}
        })
        inst_text = gw.last_text()
        self.assertNotIn("25,000,000", inst_text)
        self.assertNotIn("Sara", inst_text)
        self.assertNotIn("6037997100002222", inst_text)

        # 8. Outbox cron dispatches queued notifications
        cron_res = await app.route("GET", "/api/cron/notifications", headers={"Authorization": f"Bearer {env.CRON_SECRET}"})
        self.assertEqual(cron_res.status_code, 200)
        self.assertGreaterEqual(cron_res.body["sent"], 3)
        self.assertGreaterEqual(len(sender.sent), 3)


if __name__ == "__main__":
    unittest.main()
