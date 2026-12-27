"""Shared page size and list envelope for API queries."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from accounting.money import to_cents

DEFAULT_SIZE = 10
LOOKUP_SIZE = 500
MAX_SIZE = 10_000


def parse_page(page: int | None, page_size: int | None, *, lookup: bool = False) -> tuple[int, int, int]:
    number = max(1, int(page or 1))
    size = int(page_size or (LOOKUP_SIZE if lookup else DEFAULT_SIZE))
    if size < 1:
        size = LOOKUP_SIZE if lookup else DEFAULT_SIZE
    size = min(size, MAX_SIZE)
    return number, size, (number - 1) * size


def page_payload(items: list, total: int, page: int, page_size: int, **extra: object) -> dict:
    return {
        "items": items,
        "total": int(total),
        "page": page,
        "page_size": page_size,
        **extra,
    }


def money_cents(value: object) -> int | None:
    text = str(value or "").strip().replace(",", "")
    if not text:
        return None
    try:
        return to_cents(Decimal(text))
    except (InvalidOperation, ValueError, TypeError):
        return None
