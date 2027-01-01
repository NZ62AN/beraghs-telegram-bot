from __future__ import annotations

import re
from typing import NewType

from .errors import ValidationError
from .types import BankCardSnapshot

_ORDER_NUMBER_PATTERN = re.compile(r"^DA-\d{4}-\d{6}$")

OrderNumber = NewType("OrderNumber", str)
TelegramId = NewType("TelegramId", int)


def format_order_number(jalali_year: int, sequence: int) -> OrderNumber:
    if isinstance(jalali_year, bool) or not isinstance(jalali_year, int) or not (1300 <= jalali_year <= 1600):
        raise ValidationError(f'Invalid Jalali year "{jalali_year}". Expected integer between 1300 and 1600.')
    if isinstance(sequence, bool) or not isinstance(sequence, int) or not (1 <= sequence <= 999999):
        raise ValidationError(f'Invalid order sequence "{sequence}". Expected integer between 1 and 999999.')
    return OrderNumber(f"DA-{jalali_year}-{sequence:06d}")


def parse_order_number(raw: str) -> OrderNumber:
    trimmed = raw.strip().upper()
    if not _ORDER_NUMBER_PATTERN.match(trimmed):
        raise ValidationError(f'Invalid order number format "{raw}". Expected DA-YYYY-NNNNNN.')
    return OrderNumber(trimmed)


def parse_telegram_id(raw: int | str) -> TelegramId:
    if isinstance(raw, bool):
        raise ValidationError("TelegramId cannot be bool.")
    if isinstance(raw, int):
        value = raw
    elif isinstance(raw, str):
        trimmed = raw.strip()
        if not trimmed.isascii() or not trimmed.isdigit():
            raise ValidationError("TelegramId string must contain only ASCII digits.")
        value = int(trimmed)
    else:
        raise ValidationError("Unsupported TelegramId input.")

    if value <= 0:
        raise ValidationError("TelegramId must be a positive integer.")
    return TelegramId(value)


def validate_bank_card_snapshot(snapshot: BankCardSnapshot) -> BankCardSnapshot:
    digits_only = re.sub(r"[\s-]", "", snapshot.card_number)
    if not re.fullmatch(r"\d{16}", digits_only):
        raise ValidationError("Bank card number must contain exactly 16 digits.")
    card_holder = snapshot.card_holder.strip()
    if len(card_holder) < 2:
        raise ValidationError("Bank card holder name is required.")
    return BankCardSnapshot(
        card_number=digits_only,
        card_holder=card_holder,
        payment_note=snapshot.payment_note.strip(),
    )
