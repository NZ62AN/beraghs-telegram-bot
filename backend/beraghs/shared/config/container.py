from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from ...app.bot.ports import BotSessionRepositoryPort
from ...modules.analytics.application.ports import (
    AdminReportReadPort,
    InstructorStatsReadPort,
    ReportExporterPort,
)
from ...modules.catalog.application.ports import CatalogRepositoryPort
from ...modules.enrollments.application.ports import EnrollmentRepositoryPort
from ...modules.identity.application.ports import UserRepositoryPort
from ...modules.learning.application.ports import LessonProgressRepositoryPort, MediaStoragePort
from ...modules.notifications.application.ports import (
    NotificationOutboxPort,
    NotificationSenderPort,
)
from ...modules.orders.application.ports import OrderRepositoryPort
from ...modules.settings.application.ports import SettingsRepositoryPort
from ..fakes import FakeClock, FakeIdGenerator, FakeUnitOfWork
from ..kernel.ports import ClockPort, IdGeneratorPort, UnitOfWorkPort
from ..kernel.value_objects import format_order_number
from .env import AppEnv, parse_app_env


class _SystemClock(ClockPort):
    def now(self) -> datetime:
        return datetime.now(UTC)


class _UuidIdGenerator(IdGeneratorPort):
    def next_uuid(self) -> str:
        return str(uuid.uuid4())

    def next_order_number(self, jalali_year: int, sequence: int) -> str:
        return str(format_order_number(jalali_year, sequence))


class _UnwiredPort:
    def __init__(self, port_name: str) -> None:
        self._port_name = port_name

    def __getattr__(self, attr: str) -> Any:
        def _fail(*_args: Any, **_kwargs: Any) -> Any:
            raise RuntimeError(
                f'AppContainer port "{self._port_name}" is not wired (attempted "{attr}"). '
                "Supply an adapter in create_test_container(...)."
            )

        return _fail


def _unwired(port_name: str) -> Any:
    return _UnwiredPort(port_name)


@dataclass(frozen=True, slots=True)
class AppContainer:
    """Manual Dependency Injection composition root (zero reflection, zero global singletons)."""

    clock: ClockPort
    ids: IdGeneratorPort
    uow: UnitOfWorkPort
    users: UserRepositoryPort
    catalog: CatalogRepositoryPort
    settings: SettingsRepositoryPort
    orders: OrderRepositoryPort
    enrollments: EnrollmentRepositoryPort
    progress: LessonProgressRepositoryPort
    media: MediaStoragePort
    instructor_stats: InstructorStatsReadPort
    admin_reports: AdminReportReadPort
    exporter: ReportExporterPort
    outbox: NotificationOutboxPort
    sender: NotificationSenderPort
    sessions: BotSessionRepositoryPort


def create_test_container(
    *,
    clock: ClockPort | None = None,
    ids: IdGeneratorPort | None = None,
    uow: UnitOfWorkPort | None = None,
    users: UserRepositoryPort | None = None,
    catalog: CatalogRepositoryPort | None = None,
    settings: SettingsRepositoryPort | None = None,
    orders: OrderRepositoryPort | None = None,
    enrollments: EnrollmentRepositoryPort | None = None,
    progress: LessonProgressRepositoryPort | None = None,
    media: MediaStoragePort | None = None,
    instructor_stats: InstructorStatsReadPort | None = None,
    admin_reports: AdminReportReadPort | None = None,
    exporter: ReportExporterPort | None = None,
    outbox: NotificationOutboxPort | None = None,
    sender: NotificationSenderPort | None = None,
    sessions: BotSessionRepositoryPort | None = None,
) -> AppContainer:
    """Build an isolated container for tests; omitted module ports fail fast by name."""
    return AppContainer(
        clock=clock if clock is not None else FakeClock(),
        ids=ids if ids is not None else FakeIdGenerator(),
        uow=uow if uow is not None else FakeUnitOfWork(),
        users=users if users is not None else _unwired("users"),
        catalog=catalog if catalog is not None else _unwired("catalog"),
        settings=settings if settings is not None else _unwired("settings"),
        orders=orders if orders is not None else _unwired("orders"),
        enrollments=enrollments if enrollments is not None else _unwired("enrollments"),
        progress=progress if progress is not None else _unwired("progress"),
        media=media if media is not None else _unwired("media"),
        instructor_stats=(
            instructor_stats if instructor_stats is not None else _unwired("instructor_stats")
        ),
        admin_reports=admin_reports if admin_reports is not None else _unwired("admin_reports"),
        exporter=exporter if exporter is not None else _unwired("exporter"),
        outbox=outbox if outbox is not None else _unwired("outbox"),
        sender=sender if sender is not None else _unwired("sender"),
        sessions=sessions if sessions is not None else _unwired("sessions"),
    )


def create_production_container(
    raw_env: Mapping[str, str | None],
    *,
    uow: UnitOfWorkPort,
    users: UserRepositoryPort,
    catalog: CatalogRepositoryPort,
    settings: SettingsRepositoryPort,
    orders: OrderRepositoryPort,
    enrollments: EnrollmentRepositoryPort,
    progress: LessonProgressRepositoryPort,
    media: MediaStoragePort,
    instructor_stats: InstructorStatsReadPort,
    admin_reports: AdminReportReadPort,
    exporter: ReportExporterPort,
    outbox: NotificationOutboxPort,
    sender: NotificationSenderPort,
    sessions: BotSessionRepositoryPort,
    clock: ClockPort | None = None,
    ids: IdGeneratorPort | None = None,
) -> tuple[AppEnv, AppContainer]:
    env = parse_app_env(raw_env)
    container = AppContainer(
        clock=clock if clock is not None else _SystemClock(),
        ids=ids if ids is not None else _UuidIdGenerator(),
        uow=uow,
        users=users,
        catalog=catalog,
        settings=settings,
        orders=orders,
        enrollments=enrollments,
        progress=progress,
        media=media,
        instructor_stats=instructor_stats,
        admin_reports=admin_reports,
        exporter=exporter,
        outbox=outbox,
        sender=sender,
        sessions=sessions,
    )
    return env, container
