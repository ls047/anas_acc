"""Integer money and quantity scales.

Money is stored as cents (2 decimal places).
Quantities are stored as thousandths (3 decimal places).
Unit-cost snapshots are stored as ten-thousandths of a currency unit (4 decimal places).

SQLite then sums real integers, and the stock equation stays exact.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from accounting.config import CURRENCY_SYMBOL

CENT = Decimal("0.01")
THOUSANDTH = Decimal("0.001")
RATE = Decimal("0.0001")


def to_cents(value: Decimal) -> int:
    return int((value.quantize(CENT, rounding=ROUND_HALF_UP) * 100).to_integral_value())


def from_cents(value: int) -> Decimal:
    return (Decimal(int(value)) / Decimal(100)).quantize(CENT)


def to_thousandths(value: Decimal) -> int:
    return int((value.quantize(THOUSANDTH, rounding=ROUND_HALF_UP) * 1000).to_integral_value())


def from_thousandths(value: int) -> Decimal:
    return (Decimal(int(value)) / Decimal(1000)).quantize(THOUSANDTH)


def to_rate(value: Decimal) -> int:
    return int((value.quantize(RATE, rounding=ROUND_HALF_UP) * 10000).to_integral_value())


def from_rate(value: int) -> Decimal:
    return (Decimal(int(value)) / Decimal(10000)).quantize(RATE)


def average_cost(quantity_ths: int, value_cents: int) -> Decimal:
    if quantity_ths == 0:
        return Decimal("0.0000")
    value = Decimal(value_cents) / Decimal(100)
    quantity = Decimal(quantity_ths) / Decimal(1000)
    return (value / quantity).quantize(RATE, rounding=ROUND_HALF_UP)


def format_qty(value: Decimal) -> str:
    text = f"{value:,.3f}".rstrip("0").rstrip(".")
    return text or "0"


def format_money(value: Decimal) -> str:
    amount = Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)
    sign = "-" if amount < 0 else ""
    return f"{sign}{CURRENCY_SYMBOL}{abs(amount):,.2f}"


def format_cost(value: Decimal) -> str:
    amount = Decimal(value).quantize(RATE, rounding=ROUND_HALF_UP)
    text = f"{amount:,.4f}".rstrip("0").rstrip(".")
    if "." not in text:
        text += ".00"
    elif len(text.split(".")[1]) < 2:
        text += "0" * (2 - len(text.split(".")[1]))
    sign = "-" if amount < 0 else ""
    return f"{sign}{CURRENCY_SYMBOL}{text.lstrip('-')}"


def percent(part: Decimal, whole: Decimal) -> Decimal | None:
    if whole == 0:
        return None
    return (part / whole * Decimal(100)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
