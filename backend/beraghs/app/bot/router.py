from __future__ import annotations

import html
from datetime import UTC, timedelta
from typing import Any

from beraghs.modules.analytics.application.ports import DateRange
from beraghs.modules.analytics.application.use_cases import (
    ExportInstructorStatsUseCase,
    GetAdminFinancialReportUseCase,
    GetInstructorStatsUseCase,
)
from beraghs.modules.catalog.application.use_cases import (
    ListActiveStylesUseCase,
    ListInstructorCoursesUseCase,
    ListInstructorsForStyleUseCase,
    SetLessonVisibilityUseCase,
)
from beraghs.modules.enrollments.application.use_cases import (
    HasActiveEnrollmentUseCase,
    ListMyCoursesUseCase,
)
from beraghs.modules.identity.application.ports import UserRecord
from beraghs.modules.identity.application.use_cases import AuthenticateTelegramUserUseCase
from beraghs.modules.learning.application.use_cases import (
    DeliverLessonAssetsUseCase,
    GetCourseProgressUseCase,
)
from beraghs.modules.orders.application.use_cases import (
    ApproveOrderUseCase,
    AttachReceiptUseCase,
    CreateOrderUseCase,
    RejectOrderUseCase,
)
from beraghs.shared.config.container import AppContainer
from beraghs.shared.kernel.errors import DomainError
from beraghs.shared.kernel.money import format_rial

from . import keyboards
from .ports import BotSessionRecord
from .telegram_gateway import InlineKeyboard, TelegramGatewayPort

EFFECT_CONFETTI = "5046509860389126442"


class BotUpdateRouter:
    """Thin chat-only Telegram Bot API 10.5 router wired strictly to AppContainer."""

    def __init__(self, container: AppContainer, gateway: TelegramGatewayPort) -> None:
        self._c = container
        self._gw = gateway
        self._order_seq = 0

    async def handle_update(self, update: dict[str, Any]) -> None:
        if "callback_query" in update:
            await self._handle_callback(update["callback_query"])
            return
        if "message" in update:
            await self._handle_message(update["message"])

    async def _get_or_init_session(self, telegram_id: int) -> BotSessionRecord:
        existing = await self._c.sessions.get(telegram_id)
        if existing is not None:
            return existing
        return BotSessionRecord(
            telegram_id=telegram_id,
            last_menu_message_id=None,
            last_topic_thread_id=None,
            awaiting_receipt_order_id=None,
            awaiting_reject_order_id=None,
            step_key=None,
            step_payload_json=None,
            updated_at=self._c.clock.now(),
        )

    async def _render_menu(
        self,
        *,
        chat_id: int,
        session: BotSessionRecord,
        text_html: str,
        keyboard: InlineKeyboard,
        prefer_new: bool = False,
        protect_content: bool = False,
        effect_id: str | None = None,
    ) -> None:
        if not prefer_new and session.last_menu_message_id is not None:
            await self._gw.edit_message_text(
                chat_id=chat_id,
                message_id=session.last_menu_message_id,
                text_html=text_html,
                keyboard=keyboard,
            )
            session.updated_at = self._c.clock.now()
            await self._c.sessions.save(session)
            return

        msg_id = await self._gw.send_message(
            chat_id=chat_id,
            text_html=text_html,
            keyboard=keyboard,
            protect_content=protect_content,
            message_effect_id=effect_id,
            message_thread_id=session.last_topic_thread_id,
        )
        session.last_menu_message_id = msg_id
        session.updated_at = self._c.clock.now()
        await self._c.sessions.save(session)

    async def _auth(self, from_user: dict[str, Any]) -> UserRecord:
        use_case = AuthenticateTelegramUserUseCase(self._c.users)
        return await use_case.execute(
            telegram_id=int(from_user["id"]),
            username=from_user.get("username"),
            first_name=str(from_user.get("first_name", "کاربر")),
            last_name=from_user.get("last_name"),
        )

    async def _handle_message(self, message: dict[str, Any]) -> None:
        from_user = message["from"]
        chat_id = int(message["chat"]["id"])
        message_id = int(message["message_id"])
        text = str(message.get("text", "")).strip()

        user = await self._auth(from_user)
        session = await self._get_or_init_session(user.telegram_id)
        if message.get("message_thread_id") is not None:
            session.last_topic_thread_id = int(message["message_thread_id"])

        # State 1: student sending a receipt photo
        if session.awaiting_receipt_order_id and message.get("photo"):
            largest_photo = message["photo"][-1]
            attach = AttachReceiptUseCase(
                orders=self._c.orders,
                outbox=self._c.outbox,
                clock=self._c.clock,
                ids=self._c.ids,
            )
            try:
                receipt = await attach.execute(
                    order_id=session.awaiting_receipt_order_id,
                    student_id=user.id,
                    telegram_file_id=str(largest_photo["file_id"]),
                    student_note=message.get("caption"),
                )
            except DomainError as exc:
                await self._gw.send_message(chat_id=chat_id, text_html=f"⚠️ {html.escape(exc.message)}")
                return

            session.awaiting_receipt_order_id = None
            await self._gw.set_message_reaction(chat_id, message_id, "✅")
            await self._render_menu(
                chat_id=chat_id,
                session=session,
                text_html=(
                    f"✅ <b>رسید شماره {receipt.attempt_no} با موفقیت ثبت شد.</b>\n"
                    "پس از بررسی مدیر، دسترسی دائمی دوره فوراً فعال خواهد شد."
                ),
                keyboard=keyboards.home_keyboard(),
                prefer_new=True,
            )
            return

        # State 2: admin typing rejection reason
        if session.awaiting_reject_order_id and text and not text.startswith("/"):
            reject = RejectOrderUseCase(
                orders=self._c.orders,
                outbox=self._c.outbox,
                uow=self._c.uow,
                clock=self._c.clock,
                ids=self._c.ids,
            )
            try:
                await reject.execute(
                    actor_role=user.role,
                    actor_user_id=user.id,
                    order_id=session.awaiting_reject_order_id,
                    reason=text,
                )
            except DomainError as exc:
                await self._gw.send_message(chat_id=chat_id, text_html=f"⚠️ {html.escape(exc.message)}")
                return

            session.awaiting_reject_order_id = None
            pending = await self._c.orders.list_by_status("PENDING_REVIEW")
            await self._render_menu(
                chat_id=chat_id,
                session=session,
                text_html="❌ <b>رسید با ثبت دلیل رد شد</b> و به هنرجو اطلاع‌رسانی می‌گردد.",
                keyboard=keyboards.admin_home_keyboard(len(pending)),
                prefer_new=True,
            )
            return

        # Slash commands
        if text.startswith("/start"):
            await self._gw.send_chat_action(chat_id, "typing")
            name = html.escape(user.first_name)
            await self._render_menu(
                chat_id=chat_id,
                session=session,
                text_html=(
                    f"✨ سلام <b>{name}</b>، به آکادمی رقص <b>beraghs (برقص)</b> خوش آمدید.\n"
                    "<blockquote expandable>تمامی ویدیوها داخل همین چت با محافظت محتوا (protect_content) "
                    "ارائه می‌شوند و با یک‌بار خرید، دسترسی دائمی به دوره و آپدیت‌های آینده خواهید داشت.</blockquote>"
                ),
                keyboard=keyboards.home_keyboard(),
                prefer_new=True,
                effect_id=EFFECT_CONFETTI,
            )
            return

        if text.startswith("/instructor"):
            try:
                stats = await GetInstructorStatsUseCase(self._c.instructor_stats).execute(
                    actor_role=user.role,
                    actor_user_id=user.id,
                    target_instructor_id=user.id,
                    date_range=self._last_30_days(),
                )
            except DomainError as exc:
                await self._gw.send_message(chat_id=chat_id, text_html=f"⛔ {html.escape(exc.message)}")
                return

            lines = [
                "📊 <b>پنل استاد (صرفاً تعداد فروش — بدون مبلغ و بدون اطلاعات خریدار)</b>",
                f"• مجموع فروش: <b>{stats.total_sales_count}</b>",
                f"• تعداد هنرجویان یکتا: <b>{stats.unique_buying_students_count}</b>",
            ]
            for row in stats.by_course:
                lines.append(f"  — {html.escape(row.course_title_en)}: {row.sales_count}")
            await self._render_menu(
                chat_id=chat_id,
                session=session,
                text_html="\n".join(lines),
                keyboard=keyboards.instructor_home_keyboard(),
                prefer_new=True,
            )
            return

        if text.startswith("/admin"):
            if user.role != "ADMIN":
                await self._gw.send_message(chat_id=chat_id, text_html="⛔ دسترسی فقط برای مدیر سیستم مجاز است.")
                return
            pending = await self._c.orders.list_by_status("PENDING_REVIEW")
            await self._render_menu(
                chat_id=chat_id,
                session=session,
                text_html=f"🛡 <b>پنل مدیریت برقص</b>\nتعداد رسیدهای در انتظار بررسی: <b>{len(pending)}</b>",
                keyboard=keyboards.admin_home_keyboard(len(pending)),
                prefer_new=True,
            )

    async def _handle_callback(self, cb: dict[str, Any]) -> None:
        cb_id = str(cb["id"])
        data = str(cb.get("data", ""))
        from_user = cb["from"]
        chat_id = int(cb["message"]["chat"]["id"])
        user = await self._auth(from_user)
        session = await self._get_or_init_session(user.telegram_id)

        try:
            if data == "home":
                await self._render_menu(
                    chat_id=chat_id,
                    session=session,
                    text_html="🏠 <b>منوی اصلی برقص</b>\nیک گزینه را انتخاب کنید:",
                    keyboard=keyboards.home_keyboard(),
                )
            elif data == "styles":
                styles = await ListActiveStylesUseCase(self._c.catalog).execute()
                await self._render_menu(
                    chat_id=chat_id,
                    session=session,
                    text_html="💃 <b>سبک‌های رقص فعال</b>\nسبک مورد نظر را انتخاب کنید:",
                    keyboard=keyboards.styles_keyboard(styles),
                )
            elif data.startswith("style:"):
                style_id = data.split(":", 1)[1]
                instructors = await ListInstructorsForStyleUseCase(self._c.catalog).execute(
                    style_id=style_id, page=1, limit=5
                )
                await self._render_menu(
                    chat_id=chat_id,
                    session=session,
                    text_html="👤 <b>اساتید این سبک</b>\nاستاد را انتخاب کنید:",
                    keyboard=keyboards.instructors_keyboard(style_id, instructors),
                )
            elif data.startswith("inst:"):
                _, instructor_id, page_str = data.split(":", 2)
                page = int(page_str)
                res = await ListInstructorCoursesUseCase(self._c.catalog).execute(
                    instructor_id=instructor_id, page=page
                )
                await self._render_menu(
                    chat_id=chat_id,
                    session=session,
                    text_html=f"🎓 <b>دوره‌های منتشرشده (صفحه {res.page})</b>:",
                    keyboard=keyboards.courses_keyboard(instructor_id, res.items, res.page, res.has_next_page),
                )
            elif data.startswith("course:"):
                course_id = data.split(":", 1)[1]
                course = await self._c.catalog.get_course_by_id(course_id)
                if course is None:
                    await self._gw.answer_callback_query(cb_id, "دوره پیدا نشد.", show_alert=True)
                    return
                enrolled = await HasActiveEnrollmentUseCase(self._c.enrollments).execute(user.id, course_id)
                lessons = await self._c.catalog.list_chapters_and_lessons(course_id)
                visible_lessons = [l for l in lessons if not l.chapter_hidden and l.visibility != "HIDDEN"]
                syllabus = "\n".join(f"• {html.escape(l.title_fa)}" for l in visible_lessons) or "به‌زودی..."
                await self._render_menu(
                    chat_id=chat_id,
                    session=session,
                    text_html=(
                        f"🎓 <b>{html.escape(course.title_fa)}</b> ({html.escape(course.title_en)})\n"
                        f"سطح: <b>{course.level}</b> | مبلغ: <b>{format_rial(course.price)}</b>\n"
                        f"<blockquote expandable>{syllabus}</blockquote>"
                    ),
                    keyboard=keyboards.course_detail_keyboard(course_id, enrolled),
                )
            elif data.startswith("buy:"):
                course_id = data.split(":", 1)[1]
                self._order_seq += 1
                order = await CreateOrderUseCase(
                    orders=self._c.orders,
                    catalog=self._c.catalog,
                    settings=self._c.settings,
                    clock=self._c.clock,
                    ids=self._c.ids,
                ).execute(
                    student_id=user.id,
                    course_id=course_id,
                    jalali_year=1404,
                    sequence=self._order_seq,
                )
                await self._render_menu(
                    chat_id=chat_id,
                    session=session,
                    text_html=(
                        f"🧾 <b>سفارش {html.escape(order.order_number)}</b>\n"
                        f"مبلغ دقیق: <code>{order.amount_snapshot.amount}</code> ({format_rial(order.amount_snapshot)})\n"
                        f"شماره کارت: <code>{html.escape(order.card_snapshot.card_number)}</code>\n"
                        f"به نام: <b>{html.escape(order.card_snapshot.card_holder)}</b>\n"
                        f"{html.escape(order.card_snapshot.payment_note)}"
                    ),
                    keyboard=keyboards.payment_keyboard(order),
                )
            elif data.startswith("receipt:"):
                order_id = data.split(":", 1)[1]
                session.awaiting_receipt_order_id = order_id
                await self._c.sessions.save(session)
                await self._render_menu(
                    chat_id=chat_id,
                    session=session,
                    text_html="📤 لطفاً هم‌اکنون <b>عکس رسید کارت به کارت</b> را در همین چت ارسال کنید.",
                    keyboard=keyboards.home_keyboard(),
                )
            elif data == "my_courses":
                my_enrollments = await ListMyCoursesUseCase(self._c.enrollments).execute(user.id)
                text = (
                    "📚 <b>دوره‌های فعال شما:</b>\n"
                    + "\n".join(f"• {html.escape(e.course_id)}" for e in my_enrollments)
                    if my_enrollments
                    else "📚 هنوز در هیچ دوره‌ای ثبت‌نام نکرده‌اید."
                )
                await self._render_menu(chat_id=chat_id, session=session, text_html=text, keyboard=keyboards.home_keyboard())
            elif data == "my_orders":
                orders = await self._c.orders.list_by_student(user.id)
                text = (
                    "🧾 <b>سفارش‌های شما:</b>\n"
                    + "\n".join(
                        f"• <code>{html.escape(o.order_number)}</code> — {o.status} — {format_rial(o.amount_snapshot)}"
                        for o in orders
                    )
                    if orders
                    else "🧾 سفارشی ثبت نشده است."
                )
                await self._render_menu(chat_id=chat_id, session=session, text_html=text, keyboard=keyboards.home_keyboard())
            elif data.startswith("learn:"):
                course_id = data.split(":", 1)[1]
                await self._gw.send_chat_action(chat_id, "upload_video")
                lessons = await self._c.catalog.list_chapters_and_lessons(course_id)
                visible = [l for l in lessons if not l.chapter_hidden and l.visibility != "HIDDEN"]
                if not visible:
                    await self._gw.answer_callback_query(cb_id, "درس فعالی موجود نیست.", show_alert=True)
                    return
                first_lesson = visible[0]
                await DeliverLessonAssetsUseCase(
                    self._c.catalog, self._c.enrollments, self._c.media
                ).execute(student_id=user.id, chat_id=chat_id, lesson_id=first_lesson.id)
                prog = await GetCourseProgressUseCase(self._c.catalog, self._c.progress).execute(
                    student_id=user.id, course_id=course_id, current_lesson_id=first_lesson.id
                )
                await self._render_menu(
                    chat_id=chat_id,
                    session=session,
                    text_html=f"🎬 <b>{html.escape(first_lesson.title_fa)}</b>\nپیشرفت دوره: <b>{prog.percent}%</b>",
                    keyboard=keyboards.home_keyboard(),
                    protect_content=True,
                )
            elif data == "admin:queue" and user.role == "ADMIN":
                pending = await self._c.orders.list_by_status("PENDING_REVIEW")
                if not pending:
                    await self._render_menu(
                        chat_id=chat_id,
                        session=session,
                        text_html="✅ صف بررسی رسید خالی است.",
                        keyboard=keyboards.admin_home_keyboard(0),
                    )
                else:
                    order = pending[0]
                    await self._render_menu(
                        chat_id=chat_id,
                        session=session,
                        text_html=(
                            f"🧾 <b>سفارش {html.escape(order.order_number)}</b>\n"
                            f"مبلغ: <b>{format_rial(order.amount_snapshot)}</b> | تلاش‌ها: {len(order.receipts)}"
                        ),
                        keyboard=keyboards.admin_order_review_keyboard(order.id),
                    )
            elif data.startswith("admin:approve:"):
                order_id = data.split(":", 2)[2]
                await ApproveOrderUseCase(
                    orders=self._c.orders,
                    enrollments=self._c.enrollments,
                    outbox=self._c.outbox,
                    uow=self._c.uow,
                    clock=self._c.clock,
                    ids=self._c.ids,
                ).execute(actor_role=user.role, actor_user_id=user.id, order_id=order_id)
                pending = await self._c.orders.list_by_status("PENDING_REVIEW")
                await self._render_menu(
                    chat_id=chat_id,
                    session=session,
                    text_html="✅ <b>پرداخت تأیید و دسترسی دائمی فعال شد.</b>",
                    keyboard=keyboards.admin_home_keyboard(len(pending)),
                    effect_id=EFFECT_CONFETTI,
                )
            elif data.startswith("admin:reject:") and user.role == "ADMIN":
                order_id = data.split(":", 2)[2]
                session.awaiting_reject_order_id = order_id
                await self._c.sessions.save(session)
                await self._render_menu(
                    chat_id=chat_id,
                    session=session,
                    text_html="✏️ لطفاً <b>دلیل رد رسید</b> را در یک پیام متنی ارسال کنید:",
                    keyboard=keyboards.admin_home_keyboard(0),
                )
            elif data == "admin:report":
                report = await GetAdminFinancialReportUseCase(self._c.admin_reports).execute(
                    actor_role=user.role, date_range=self._last_30_days()
                )
                await self._render_menu(
                    chat_id=chat_id,
                    session=session,
                    text_html=(
                        "📊 <b>گزارش مالی مدیر (ریال)</b>\n"
                        f"• فروش تأییدشده: <b>{report.approved_count}</b>\n"
                        f"• ردشده: <b>{report.rejected_count}</b>\n"
                        f"• مجموع درآمد: <b>{format_rial(report.total_revenue)}</b>"
                    ),
                    keyboard=keyboards.admin_home_keyboard(0),
                )
            elif data.startswith("admin:hide_lesson:"):
                lesson_id = data.split(":", 2)[2]
                await SetLessonVisibilityUseCase(self._c.catalog).execute(
                    actor_role=user.role, lesson_id=lesson_id, visibility="HIDDEN"
                )
                await self._gw.answer_callback_query(cb_id, "درس مخفی شد.")
                return
            elif data.startswith("inst_panel:export:"):
                fmt = data.split(":", 2)[2]
                if fmt not in ("XLSX", "PDF"):
                    return
                content = await ExportInstructorStatsUseCase(
                    self._c.instructor_stats, self._c.exporter
                ).execute(
                    actor_role=user.role,
                    actor_user_id=user.id,
                    target_instructor_id=user.id,
                    date_range=self._last_30_days(),
                    fmt=fmt,  # type: ignore[arg-type]
                )
                ext = "xlsx" if fmt == "XLSX" else "pdf"
                await self._gw.send_document(
                    chat_id=chat_id,
                    filename=f"beraghs-instructor-stats.{ext}",
                    data=content,
                    caption_html="📊 گزارش تعداد فروش (بدون مبلغ و بدون اطلاعات خریدار)",
                )
        except DomainError as exc:
            await self._gw.answer_callback_query(cb_id, exc.message, show_alert=True)
            return

        await self._gw.answer_callback_query(cb_id)

    def _last_30_days(self) -> DateRange:
        now = self._c.clock.now()
        if now.tzinfo is None:
            now = now.replace(tzinfo=UTC)
        return DateRange(from_dt=now - timedelta(days=30), to_dt=now, granularity="MONTH")
