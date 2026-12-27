"""Suppliers, products, and the supplier price book."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from accounting.database import transaction
from accounting.errors import LedgerError
from accounting.money import (
    THOUSANDTH,
    average_cost,
    from_cents,
    from_thousandths,
    to_cents,
    to_thousandths,
)
from accounting.validate import clean_number, clean_text, parse_date, parse_money

_LATEST_PRICES = """
    SELECT sp.supplier_id, sp.product_id, sp.unit_cost, sp.effective_from
    FROM supplier_prices sp
    JOIN (
        SELECT supplier_id, product_id, MAX(id) AS id
        FROM supplier_prices
        GROUP BY supplier_id, product_id
    ) latest ON latest.id = sp.id
"""


def _now() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def _clean_sku(value: object) -> str:
    sku = clean_text(value, limit=32).upper()
    if not sku:
        raise LedgerError("أدخل رمز الصنف.")
    return sku


def _clean_barcode(value: object, sku: str) -> str:
    barcode = clean_text(value, limit=64).upper().replace(" ", "")
    return barcode or sku


def require_supplier(conn: sqlite3.Connection, supplier_id: int, *, must_be_active: bool = False) -> dict:
    row = conn.execute(
        "SELECT id, name, active FROM suppliers WHERE id = ?",
        (supplier_id,),
    ).fetchone()
    if row is None:
        raise LedgerError("اختر موردًا موجودًا.")
    if must_be_active and not row["active"]:
        raise LedgerError(f"{row['name']} غير نشط. اختر موردًا آخر.")
    return {"id": row["id"], "name": row["name"], "active": bool(row["active"])}


def product_label(row) -> str:
    parts = [row["name"]]
    for key in ("color", "size"):
        value = row[key] if not isinstance(row, dict) else row.get(key, "")
        if value:
            parts.append(str(value))
    return " · ".join(parts)


def require_store(conn: sqlite3.Connection, store_id: int, *, must_be_active: bool = False) -> dict:
    row = conn.execute("SELECT * FROM stores WHERE id = ?", (store_id,)).fetchone()
    if row is None:
        raise LedgerError("اختر فرعًا أو مستودعًا.")
    if must_be_active and not row["active"]:
        raise LedgerError(f"{row['name']} غير نشط.")
    return _store_dict(row)


def default_store_id(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT id FROM stores WHERE active = 1 ORDER BY kind = 'warehouse' DESC, id LIMIT 1").fetchone()
    if row is None:
        raise LedgerError("أضف فرعًا أو مستودعًا أولًا.")
    return int(row["id"])


def create_store(conn: sqlite3.Connection, *, name: object, code: object, address: object = "", kind: object = "shop") -> int:
    clean_name = clean_text(name, limit=80)
    clean_code = clean_text(code, limit=12).upper()
    if not clean_name:
        raise LedgerError("أدخل اسم الفرع.")
    if not clean_code:
        raise LedgerError("أدخل رمز الفرع.")
    kind_text = clean_text(kind, limit=20) or "shop"
    if kind_text not in {"shop", "warehouse"}:
        raise LedgerError("نوع الموقع فرع أو مستودع.")
    try:
        with transaction(conn):
            cursor = conn.execute(
                """
                INSERT INTO stores (code, name, address, kind, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean_code, clean_name, clean_text(address, limit=200), kind_text, _now()),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise LedgerError(f"رمز الفرع {clean_code} مستخدم من قبل.") from exc


def update_store(
    conn: sqlite3.Connection,
    store_id: int,
    *,
    name: object,
    code: object,
    address: object = "",
    kind: object = "shop",
    active: bool = True,
) -> None:
    require_store(conn, store_id)
    clean_name = clean_text(name, limit=80)
    clean_code = clean_text(code, limit=12).upper()
    if not clean_name or not clean_code:
        raise LedgerError("أدخل اسم الفرع ورمزه.")
    kind_text = clean_text(kind, limit=20) or "shop"
    with transaction(conn):
        conn.execute(
            "UPDATE stores SET code = ?, name = ?, address = ?, kind = ?, active = ? WHERE id = ?",
            (clean_code, clean_name, clean_text(address, limit=200), kind_text, 1 if active else 0, store_id),
        )


def list_stores(conn: sqlite3.Connection, *, active_only: bool = False) -> list[dict]:
    sql = "SELECT * FROM stores"
    if active_only:
        sql += " WHERE active = 1"
    sql += " ORDER BY kind DESC, name"
    return [_store_dict(row) for row in conn.execute(sql)]


def _store_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "code": row["code"],
        "name": row["name"],
        "address": row["address"],
        "kind": row["kind"],
        "active": bool(row["active"]),
    }


def require_product(conn: sqlite3.Connection, product_id: int, *, must_be_active: bool = False) -> dict:
    row = conn.execute(
        "SELECT id, sku, name, unit, size, color, brand, active FROM products WHERE id = ?",
        (product_id,),
    ).fetchone()
    if row is None:
        raise LedgerError("اختر صنفًا موجودًا.")
    if must_be_active and not row["active"]:
        raise LedgerError(f"{product_label(row)} غير نشط. اختر صنفًا آخر.")
    return {
        "id": row["id"],
        "sku": row["sku"],
        "name": row["name"],
        "label": product_label(row),
        "unit": row["unit"],
        "size": row["size"],
        "color": row["color"],
        "brand": row["brand"],
        "active": bool(row["active"]),
    }


def create_supplier(
    conn: sqlite3.Connection,
    *,
    name: object,
    contact_name: object = "",
    phone: object = "",
    email: object = "",
    address: object = "",
    notes: object = "",
) -> int:
    clean_name = clean_text(name, limit=120)
    if not clean_name:
        raise LedgerError("أدخل اسم المورد.")
    email_text = clean_text(email, limit=120)
    if email_text and "@" not in email_text:
        raise LedgerError("أدخل بريدًا يحتوي على @، أو اتركه فارغًا.")
    with transaction(conn):
        cursor = conn.execute(
            """
            INSERT INTO suppliers (name, contact_name, phone, email, address, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                clean_name,
                clean_text(contact_name, limit=120),
                clean_text(phone, limit=40),
                email_text,
                clean_text(address, limit=200),
                clean_text(notes, limit=300),
                _now(),
            ),
        )
        return int(cursor.lastrowid)


def update_supplier(
    conn: sqlite3.Connection,
    supplier_id: int,
    *,
    name: object,
    contact_name: object = "",
    phone: object = "",
    email: object = "",
    address: object = "",
    notes: object = "",
    active: bool = True,
) -> None:
    require_supplier(conn, supplier_id)
    clean_name = clean_text(name, limit=120)
    if not clean_name:
        raise LedgerError("أدخل اسم المورد.")
    email_text = clean_text(email, limit=120)
    if email_text and "@" not in email_text:
        raise LedgerError("أدخل بريدًا يحتوي على @، أو اتركه فارغًا.")
    with transaction(conn):
        conn.execute(
            """
            UPDATE suppliers
            SET name = ?, contact_name = ?, phone = ?, email = ?, address = ?, notes = ?, active = ?
            WHERE id = ?
            """,
            (
                clean_name,
                clean_text(contact_name, limit=120),
                clean_text(phone, limit=40),
                email_text,
                clean_text(address, limit=200),
                clean_text(notes, limit=300),
                1 if active else 0,
                supplier_id,
            ),
        )


def list_suppliers(
    conn: sqlite3.Connection,
    *,
    active_only: bool = False,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    sql = "SELECT * FROM suppliers"
    params: list[object] = []
    if active_only:
        sql += " WHERE active = 1"
    sql += " ORDER BY name, id"
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend((limit, offset))
    return [_supplier_dict(row) for row in conn.execute(sql, params)]


def count_suppliers(conn: sqlite3.Connection, *, active_only: bool = False) -> int:
    sql = "SELECT COUNT(*) AS n FROM suppliers"
    if active_only:
        sql += " WHERE active = 1"
    return int(conn.execute(sql).fetchone()["n"])


def get_supplier(conn: sqlite3.Connection, supplier_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM suppliers WHERE id = ?", (supplier_id,)).fetchone()
    return _supplier_dict(row) if row else None


def _supplier_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "contact_name": row["contact_name"],
        "phone": row["phone"],
        "email": row["email"],
        "address": row["address"],
        "notes": row["notes"],
        "active": bool(row["active"]),
    }


def create_product(
    conn: sqlite3.Connection,
    *,
    sku: object,
    name: object,
    unit: object = "pcs",
    category: object = "",
    reorder_level: object = 0,
    selling_price: object = 0,
    barcode: object = "",
    brand: object = "",
    gender: object = "",
    season: object = "",
    size: object = "",
    color: object = "",
) -> int:
    clean_sku = _clean_sku(sku)
    clean_barcode = _clean_barcode(barcode, clean_sku)
    clean_name = clean_text(name, limit=120)
    if not clean_name:
        raise LedgerError("أدخل اسم الصنف.")
    clean_unit = clean_text(unit, limit=20) or "زوج"
    reorder = _parse_reorder(reorder_level)
    price = parse_money(selling_price, label="سعر البيع", allow_zero=True)
    try:
        with transaction(conn):
            cursor = conn.execute(
                """
                INSERT INTO products (
                    sku, name, unit, category, reorder_level, selling_price, barcode,
                    brand, gender, season, size, color, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_sku,
                    clean_name,
                    clean_unit,
                    clean_text(category, limit=60),
                    to_thousandths(reorder),
                    to_cents(price),
                    clean_barcode,
                    clean_text(brand, limit=60),
                    clean_text(gender, limit=40),
                    clean_text(season, limit=40),
                    clean_text(size, limit=16),
                    clean_text(color, limit=40),
                    _now(),
                ),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise LedgerError(f"رمز أو باركود {clean_sku} مستخدم من قبل.") from exc


def _parse_reorder(value: object) -> Decimal:
    raw = clean_number(value)
    if raw == "":
        return Decimal("0.000")
    try:
        quantity = Decimal(raw)
    except InvalidOperation as exc:
        raise LedgerError("أدخل حد إعادة طلب صحيحًا.") from exc
    if not quantity.is_finite():
        raise LedgerError("أدخل حد إعادة طلب صحيحًا.")
    quantity = quantity.quantize(THOUSANDTH, rounding=ROUND_HALF_UP)
    if quantity < 0:
        raise LedgerError("لا يمكن أن يكون حد إعادة الطلب سالبًا.")
    if quantity > Decimal("1000000"):
        raise LedgerError("حد إعادة الطلب كبير جدًا.")
    return quantity


def update_product(
    conn: sqlite3.Connection,
    product_id: int,
    *,
    sku: object,
    name: object,
    unit: object,
    category: object = "",
    reorder_level: object = 0,
    selling_price: object = 0,
    active: bool = True,
    barcode: object = "",
    brand: object = "",
    gender: object = "",
    season: object = "",
    size: object = "",
    color: object = "",
) -> None:
    require_product(conn, product_id)
    clean_sku = _clean_sku(sku)
    clean_barcode = _clean_barcode(barcode, clean_sku)
    clean_name = clean_text(name, limit=120)
    if not clean_name:
        raise LedgerError("أدخل اسم الصنف.")
    clean_unit = clean_text(unit, limit=20) or "زوج"
    reorder = _parse_reorder(reorder_level)
    price = parse_money(selling_price, label="سعر البيع", allow_zero=True)
    try:
        with transaction(conn):
            conn.execute(
                """
                UPDATE products
                SET sku = ?, name = ?, unit = ?, category = ?, reorder_level = ?, selling_price = ?,
                    active = ?, barcode = ?, brand = ?, gender = ?, season = ?, size = ?, color = ?
                WHERE id = ?
                """,
                (
                    clean_sku,
                    clean_name,
                    clean_unit,
                    clean_text(category, limit=60),
                    to_thousandths(reorder),
                    to_cents(price),
                    1 if active else 0,
                    clean_barcode,
                    clean_text(brand, limit=60),
                    clean_text(gender, limit=40),
                    clean_text(season, limit=40),
                    clean_text(size, limit=16),
                    clean_text(color, limit=40),
                    product_id,
                ),
            )
    except sqlite3.IntegrityError as exc:
        raise LedgerError(f"رمز أو باركود {clean_sku} مستخدم من قبل.") from exc


def _product_where(
    *,
    active_only: bool = False,
    search: str = "",
) -> tuple[str, list[object]]:
    sql = " WHERE 1 = 1"
    params: list[object] = []
    if active_only:
        sql += " AND p.active = 1"
    term = search.strip()
    if term:
        sql += """ AND (
            p.name LIKE ? OR p.sku LIKE ? OR p.category LIKE ? OR p.barcode LIKE ?
            OR p.brand LIKE ? OR p.size LIKE ? OR p.color LIKE ?
        )"""
        like = f"%{term}%"
        params.extend((like, like, like, like, like, like, like))
    return sql, params


def count_products(
    conn: sqlite3.Connection,
    *,
    active_only: bool = False,
    search: str = "",
) -> int:
    where, params = _product_where(active_only=active_only, search=search)
    row = conn.execute(f"SELECT COUNT(*) AS n FROM products p{where}", params).fetchone()
    return int(row["n"])


def list_products(
    conn: sqlite3.Connection,
    *,
    active_only: bool = False,
    search: str = "",
    store_id: int | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    join = "LEFT JOIN stock_balances b ON b.product_id = p.id"
    params: list[object] = []
    if store_id is not None:
        join = "LEFT JOIN stock_balances b ON b.product_id = p.id AND b.store_id = ?"
        params.append(store_id)
    sql = f"""
        SELECT p.*,
               COALESCE(SUM(b.quantity), 0) AS quantity,
               COALESCE(SUM(b.total_value), 0) AS total_value
        FROM products p
        {join}
    """
    where, where_params = _product_where(active_only=active_only, search=search)
    sql += where
    params.extend(where_params)
    sql += " GROUP BY p.id ORDER BY p.brand, p.name, p.color, p.size, p.sku"
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend((limit, offset))
    return [_product_dict(row) for row in conn.execute(sql, params)]


def get_product(conn: sqlite3.Connection, product_id: int, store_id: int | None = None) -> dict | None:
    join = "LEFT JOIN stock_balances b ON b.product_id = p.id"
    params: list[object] = []
    if store_id is not None:
        join = "LEFT JOIN stock_balances b ON b.product_id = p.id AND b.store_id = ?"
        params.append(store_id)
    sql = f"""
        SELECT p.*,
               COALESCE(SUM(b.quantity), 0) AS quantity,
               COALESCE(SUM(b.total_value), 0) AS total_value
        FROM products p
        {join}
        WHERE p.id = ?
        GROUP BY p.id
    """
    params.append(product_id)
    row = conn.execute(sql, params).fetchone()
    return _product_dict(row) if row else None


def _product_dict(row: sqlite3.Row) -> dict:
    quantity = from_thousandths(row["quantity"])
    value = from_cents(row["total_value"])
    reorder = from_thousandths(row["reorder_level"])
    active = bool(row["active"])
    if not active:
        status = "inactive"
    elif row["quantity"] == 0:
        status = "out"
    elif row["quantity"] <= row["reorder_level"]:
        status = "low"
    else:
        status = "ok"
    keys = row.keys()
    barcode = row["barcode"] if "barcode" in keys else row["sku"]
    brand = row["brand"] if "brand" in keys else ""
    gender = row["gender"] if "gender" in keys else ""
    season = row["season"] if "season" in keys else ""
    size = row["size"] if "size" in keys else ""
    color = row["color"] if "color" in keys else ""
    return {
        "id": row["id"],
        "sku": row["sku"],
        "barcode": barcode or row["sku"],
        "name": row["name"],
        "label": product_label({"name": row["name"], "color": color, "size": size}),
        "unit": row["unit"],
        "category": row["category"],
        "brand": brand,
        "gender": gender,
        "season": season,
        "size": size,
        "color": color,
        "reorder_level": reorder,
        "selling_price": from_cents(row["selling_price"]),
        "active": active,
        "on_hand": quantity,
        "avg_cost": average_cost(row["quantity"], row["total_value"]),
        "stock_value": value,
        "status": status,
    }


def find_product_by_code(conn: sqlite3.Connection, code: object, store_id: int | None = None) -> dict:
    needle = clean_text(code, limit=64).upper().replace(" ", "")
    if not needle:
        raise LedgerError("امسح الباركود أو أدخل الرمز.")
    product = conn.execute(
        "SELECT id FROM products WHERE barcode = ? OR sku = ? ORDER BY id LIMIT 1",
        (needle, needle),
    ).fetchone()
    if product is None:
        raise LedgerError(f"لا يوجد صنف بهذا الرمز {needle}.")
    found = get_product(conn, product["id"], store_id)
    if found is None:
        raise LedgerError(f"لا يوجد صنف بهذا الرمز {needle}.")
    return found


def set_supplier_price(
    conn: sqlite3.Connection,
    *,
    supplier_id: int,
    product_id: int,
    unit_cost: object,
    effective_from: object,
) -> int:
    require_supplier(conn, supplier_id)
    require_product(conn, product_id)
    cost = parse_money(unit_cost, label="تكلفة الوحدة", allow_zero=False)
    effective = parse_date(effective_from, label="تاريخ السريان")
    with transaction(conn):
        cursor = conn.execute(
            """
            INSERT INTO supplier_prices (supplier_id, product_id, unit_cost, effective_from, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (supplier_id, product_id, to_cents(cost), effective, _now()),
        )
        return int(cursor.lastrowid)


def price_lookup(conn: sqlite3.Connection) -> dict[int, dict[int, Decimal]]:
    found: dict[int, dict[int, Decimal]] = {}
    for row in conn.execute(_LATEST_PRICES):
        found.setdefault(row["product_id"], {})[row["supplier_id"]] = from_cents(row["unit_cost"])
    return found


def price_matrix(conn: sqlite3.Connection, *, limit: int | None = None, offset: int = 0) -> dict:
    products = list_products(conn, active_only=True, limit=limit, offset=offset)
    total = count_products(conn, active_only=True)
    latest: dict[tuple[int, int], sqlite3.Row] = {}
    for row in conn.execute(_LATEST_PRICES):
        latest[(row["supplier_id"], row["product_id"])] = row
    quoted = {supplier_id for supplier_id, _product_id in latest}
    suppliers = [item for item in list_suppliers(conn, active_only=True) if item["id"] in quoted]
    if not suppliers:
        suppliers = list_suppliers(conn, active_only=True)
    rows = []
    for product in products:
        cells = []
        for supplier in suppliers:
            quote = latest.get((supplier["id"], product["id"]))
            cells.append(
                {
                    "cost": from_cents(quote["unit_cost"]) if quote else None,
                    "effective": quote["effective_from"] if quote else None,
                }
            )
        offered = [cell["cost"] for cell in cells if cell["cost"] is not None]
        best = min(offered) if len(offered) >= 2 else None
        for cell in cells:
            cell["cheapest"] = best is not None and cell["cost"] == best
        rows.append(
            {
                "id": product["id"],
                "sku": product["sku"],
                "name": product["name"],
                "label": product.get("label") or product["name"],
                "color": product.get("color") or "",
                "size": product.get("size") or "",
                "unit": product["unit"],
                "cells": cells,
            }
        )
    return {"suppliers": suppliers, "rows": rows, "total": total}


def count_recent_prices(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) AS n FROM supplier_prices").fetchone()["n"])


def recent_prices(conn: sqlite3.Connection, *, limit: int | None = 12, offset: int = 0) -> list[dict]:
    sql = """
        SELECT sp.effective_from, sp.unit_cost, s.name AS supplier_name,
               p.name, p.sku, p.color, p.size
        FROM supplier_prices sp
        JOIN suppliers s ON s.id = sp.supplier_id
        JOIN products p ON p.id = sp.product_id
        ORDER BY sp.id DESC
    """
    params: list[object] = []
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend((limit, offset))
    rows = conn.execute(sql, params)
    return [
        {
            "effective_from": row["effective_from"],
            "unit_cost": from_cents(row["unit_cost"]),
            "supplier_name": row["supplier_name"],
            "product_name": product_label(row),
            "sku": row["sku"],
        }
        for row in rows
    ]
