"""Turn form text into dates and decimals."""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from accounting.config import CURRENCY_CODE, CURRENCY_SYMBOL
from accounting.errors import LedgerError
from accounting.money import CENT, THOUSANDTH

_MAX_QTY = Decimal("1000000")
_MAX_MONEY = Decimal("100000000")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def clean_number(value: object) -> str:
    text = str(value if value is not None else "").strip().translate(_DIGITS)
    text = text.replace("٫", ".").replace("،", "")
    for token in (CURRENCY_SYMBOL, CURRENCY_CODE, "$", " ", ","):
        text = text.replace(token, "")
    return text


def parse_date(value: object, *, label: str = "التاريخ") -> str:
    try:
        return date.fromisoformat(str(value).strip()).isoformat()
    except ValueError as exc:
        raise LedgerError(f"أدخل {label} بصيغة صحيحة.") from exc


def parse_money(value: object, *, label: str = "المبلغ", allow_zero: bool = True) -> Decimal:
    raw = clean_number(value)
    if raw == "":
        raise LedgerError(f"أدخل {label}.")
    try:
        amount = Decimal(raw)
    except InvalidOperation as exc:
        raise LedgerError(f"أدخل {label} صحيحًا.") from exc
    if not amount.is_finite():
        raise LedgerError(f"أدخل {label} صحيحًا.")
    amount = amount.quantize(CENT, rounding=ROUND_HALF_UP)
    if amount < 0:
        raise LedgerError(f"لا يمكن أن يكون {label} سالبًا.")
    if amount == 0 and not allow_zero:
        raise LedgerError(f"يجب أن يكون {label} أكبر من صفر.")
    if amount > _MAX_MONEY:
        raise LedgerError(f"{label} كبير جدًا.")
    return amount


def parse_qty(value: object, *, label: str = "الكمية", signed: bool = False) -> Decimal:
    raw = clean_number(value)
    if raw == "":
        raise LedgerError(f"أدخل {label}.")
    try:
        quantity = Decimal(raw)
    except InvalidOperation as exc:
        raise LedgerError(f"أدخل {label} صحيحة.") from exc
    if not quantity.is_finite():
        raise LedgerError(f"أدخل {label} صحيحة.")
    quantity = quantity.quantize(THOUSANDTH, rounding=ROUND_HALF_UP)
    if abs(quantity) > _MAX_QTY:
        raise LedgerError(f"{label} كبيرة جدًا.")
    if signed:
        if quantity == 0:
            raise LedgerError(f"لا يمكن أن تكون {label} صفرًا.")
        return quantity
    if quantity <= 0:
        raise LedgerError(f"يجب أن تكون {label} أكبر من صفر.")
    return quantity


def clean_text(value: object, *, limit: int = 200) -> str:
    return " ".join(str(value if value is not None else "").split())[:limit]
