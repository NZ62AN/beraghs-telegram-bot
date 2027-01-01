from __future__ import annotations

from dataclasses import dataclass

from .errors import ValidationError
from .types import CurrencyCode


@dataclass(frozen=True, slots=True)
class Money:
    """Immutable monetary value strictly in non-negative integer Iranian Rials (IRR).

    Never stores floats, never stores Toman/IRT.
    """

    amount: int
    currency: CurrencyCode = "IRR"

    def __post_init__(self) -> None:
        if self.currency != "IRR":
            raise ValidationError(f'Unsupported currency "{self.currency}". Only "IRR" is allowed.')
        if isinstance(self.amount, bool) or not isinstance(self.amount, int):
            raise ValidationError("Money amount must be a whole integer in IRR (Rial).")
        if self.amount < 0:
            raise ValidationError("Money amount cannot be negative.")


def create_money(amount: int | str) -> Money:
    if isinstance(amount, bool):
        raise ValidationError("Money amount must be an integer, not bool.")
    if isinstance(amount, int):
        return Money(amount=amount, currency="IRR")
    if isinstance(amount, str):
        trimmed = amount.strip()
        if not trimmed.isascii() or not trimmed.isdigit():
            raise ValidationError("Money amount string must contain only ASCII digits (integer IRR).")
        return Money(amount=int(trimmed), currency="IRR")
    raise ValidationError("Unsupported Money amount type; floats are forbidden.")


def add_money(a: Money, b: Money) -> Money:
    if a.currency != "IRR" or b.currency != "IRR":
        raise ValidationError("Only IRR Money values can be added.")
    return Money(amount=a.amount + b.amount, currency="IRR")


def is_zero_money(money: Money) -> bool:
    return money.amount == 0


def format_rial(money: Money) -> str:
    """Format integer IRR with ASCII comma grouping and Persian unit label."""
    return f"{money.amount:,} ریال"
