from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

CurrencyCode = Literal["IRR"]
Role = Literal["STUDENT", "INSTRUCTOR", "ADMIN"]
CourseLevel = Literal["BEGINNER", "INTERMEDIATE", "ADVANCED"]
CourseStatus = Literal["DRAFT", "PUBLISHED", "HIDDEN"]
LessonVisibility = Literal["FREE_PREVIEW", "PAID_ONLY", "HIDDEN"]
AssetType = Literal["VIDEO", "AUDIO", "IMAGE", "PDF", "TEXT", "EXERCISE"]
OrderStatus = Literal[
    "PENDING_PAYMENT",
    "PENDING_REVIEW",
    "APPROVED",
    "REJECTED",
    "CANCELLED",
]
ReceiptStatus = Literal["PENDING", "APPROVED", "REJECTED"]
EnrollmentStatus = Literal["ACTIVE", "REVOKED"]


@dataclass(frozen=True, slots=True)
class BankCardSnapshot:
    card_number: str
    card_holder: str
    payment_note: str
