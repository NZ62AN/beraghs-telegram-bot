from __future__ import annotations

from beraghs.modules.catalog.application.ports import (
    CourseSummary,
    DanceStyleSummary,
    InstructorSummary,
)
from beraghs.modules.orders.application.ports import OrderRecord

from .telegram_gateway import InlineButton, InlineKeyboard


def home_keyboard() -> InlineKeyboard:
    return [
        [InlineButton(text="💃 سبک‌های رقص", callback_data="styles", style="primary")],
        [
            InlineButton(text="📚 دوره‌های من", callback_data="my_courses"),
            InlineButton(text="🧾 سفارش‌های من", callback_data="my_orders"),
        ],
    ]


def styles_keyboard(styles: list[DanceStyleSummary]) -> InlineKeyboard:
    rows: InlineKeyboard = [
        [InlineButton(text=f"🎵 {s.title_fa} ({s.title_en})", callback_data=f"style:{s.id}")]
        for s in styles
    ]
    rows.append([InlineButton(text="🏠 منوی اصلی", callback_data="home")])
    return rows


def instructors_keyboard(style_id: str, instructors: list[InstructorSummary]) -> InlineKeyboard:
    rows: InlineKeyboard = [
        [
            InlineButton(
                text=f"👤 {i.name_fa} — {i.published_course_count} دوره",
                callback_data=f"inst:{i.id}:1",
            )
        ]
        for i in instructors
    ]
    rows.append([InlineButton(text="⬅️ سبک‌ها", callback_data="styles")])
    return rows


def courses_keyboard(
    instructor_id: str, courses: list[CourseSummary], page: int, has_next: bool
) -> InlineKeyboard:
    rows: InlineKeyboard = [
        [InlineButton(text=f"🎓 {c.title_fa}", callback_data=f"course:{c.id}")]
        for c in courses
    ]
    nav: list[InlineButton] = []
    if page > 1:
        nav.append(InlineButton(text="◀️ قبلی", callback_data=f"inst:{instructor_id}:{page - 1}"))
    if has_next:
        nav.append(InlineButton(text="بعدی ▶️", callback_data=f"inst:{instructor_id}:{page + 1}"))
    if nav:
        rows.append(nav)
    rows.append([InlineButton(text="🏠 منوی اصلی", callback_data="home")])
    return rows


def course_detail_keyboard(course_id: str, enrolled: bool) -> InlineKeyboard:
    rows: InlineKeyboard = []
    if enrolled:
        rows.append([InlineButton(text="▶️ شروع / ادامه یادگیری", callback_data=f"learn:{course_id}", style="success")])
    else:
        rows.append([InlineButton(text="🛒 خرید دوره (کارت به کارت)", callback_data=f"buy:{course_id}", style="primary")])
    rows.append([InlineButton(text="🏠 منوی اصلی", callback_data="home")])
    return rows


def payment_keyboard(order: OrderRecord) -> InlineKeyboard:
    return [
        [
            InlineButton(text="📋 کپی شماره کارت", copy_text=order.card_snapshot.card_number),
            InlineButton(text="📋 کپی مبلغ (ریال)", copy_text=str(order.amount_snapshot.amount)),
        ],
        [InlineButton(text="📤 ارسال عکس رسید", callback_data=f"receipt:{order.id}", style="success")],
        [InlineButton(text="🏠 منوی اصلی", callback_data="home")],
    ]


def admin_home_keyboard(pending_count: int) -> InlineKeyboard:
    return [
        [InlineButton(text=f"🧾 صف بررسی رسید ({pending_count})", callback_data="admin:queue", style="primary")],
        [InlineButton(text="📊 گزارش مالی (ریال)", callback_data="admin:report")],
    ]


def admin_order_review_keyboard(order_id: str) -> InlineKeyboard:
    return [
        [
            InlineButton(text="✅ تأیید پرداخت", callback_data=f"admin:approve:{order_id}", style="success"),
            InlineButton(text="❌ رد با دلیل", callback_data=f"admin:reject:{order_id}", style="danger"),
        ],
        [InlineButton(text="⬅️ بازگشت به صف", callback_data="admin:queue")],
    ]


def instructor_home_keyboard() -> InlineKeyboard:
    return [
        [InlineButton(text="📈 خروجی Excel (تعداد فروش)", callback_data="inst_panel:export:XLSX", style="primary")],
        [InlineButton(text="📄 خروجی PDF (تعداد فروش)", callback_data="inst_panel:export:PDF")],
    ]
