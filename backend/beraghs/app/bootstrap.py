from __future__ import annotations

from collections.abc import Mapping

from beraghs.app.bot.http_telegram_gateway import TelegramBotApiClient
from beraghs.app.bot.postgres_bot_session_repository import PostgresBotSessionRepository
from beraghs.app.cron.app import BeraghsHttpApp
from beraghs.modules.analytics.infrastructure.excel_report_exporter import OpenPyxlReportExporter
from beraghs.modules.analytics.infrastructure.postgres_analytics_store import (
    PostgresAdminReportReadStore,
    PostgresInstructorStatsReadStore,
)
from beraghs.modules.catalog.infrastructure.postgres_catalog_repository import (
    PostgresCatalogRepository,
)
from beraghs.modules.enrollments.infrastructure.postgres_enrollment_repository import (
    PostgresEnrollmentRepository,
)
from beraghs.modules.identity.infrastructure.postgres_user_repository import (
    PostgresUserRepository,
)
from beraghs.modules.learning.infrastructure.postgres_progress_repository import (
    PostgresLessonProgressRepository,
)
from beraghs.modules.notifications.infrastructure.postgres_notification_outbox import (
    PostgresNotificationOutbox,
)
from beraghs.modules.orders.infrastructure.postgres_order_repository import PostgresOrderRepository
from beraghs.modules.settings.infrastructure.postgres_settings_repository import (
    PostgresSettingsRepository,
)
from beraghs.shared.config.container import create_production_container
from beraghs.shared.db.postgres_uow import PostgresUnitOfWork


def build_production_app(raw_env: Mapping[str, str | None]) -> BeraghsHttpApp:
    """Manual composition root wiring real Neon Postgres & Telegram Bot API 10.5 adapters."""
    database_url = (raw_env.get("DATABASE_URL") or "").strip()
    bot_token = (raw_env.get("TELEGRAM_BOT_TOKEN") or "").strip()

    uow = PostgresUnitOfWork(database_url)
    telegram = TelegramBotApiClient(bot_token=bot_token)

    env, container = create_production_container(
        raw_env,
        uow=uow,
        users=PostgresUserRepository(uow),
        catalog=PostgresCatalogRepository(uow),
        settings=PostgresSettingsRepository(uow),
        orders=PostgresOrderRepository(uow),
        enrollments=PostgresEnrollmentRepository(uow),
        progress=PostgresLessonProgressRepository(uow),
        media=telegram,
        instructor_stats=PostgresInstructorStatsReadStore(uow),
        admin_reports=PostgresAdminReportReadStore(uow),
        exporter=OpenPyxlReportExporter(),
        outbox=PostgresNotificationOutbox(uow),
        sender=telegram,
        sessions=PostgresBotSessionRepository(uow),
    )
    return BeraghsHttpApp(env=env, container=container, gateway=telegram)
