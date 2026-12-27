"""Purchases, sales, stock counts, and operating expenses.

Stock uses a perpetual weighted average. A purchase adds quantity and cost.
A sale removes quantity and moves that cost into cost of goods sold.
The average does not change when you sell.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from decimal import Decimal

from accounting.catalog import default_store_id, product_label, require_product, require_store, require_supplier
from accounting.database import transaction
from accounting.errors import LedgerError
from accounting.money import (
    format_qty,
    from_cents,
    from_rate,
    from_thousandths,
    to_cents,
    to_rate,
    to_thousandths,
)
from accounting.paging import money_cents
from accounting.validate import clean_text, parse_date, parse_money, parse_qty

ADJUSTMENT_REASONS = (
    "بضاعة تالفة",
    "تصحيح جرد",
    "رصيد افتتاحي",
    "مرتجع عميل",
    "مرتجع للمورد",
    "أخرى",
)

EXPENSE_CATEGORIES = (
    "إيجار",
    "خدمات",
    "أجور",
    "نقل",
    "مستلزمات",
    "أخرى",
)


def _now() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def _next_reference(conn: sqlite3.Connection, table: str, prefix: str) -> str:
    if table not in {"purchases", "sales", "stock_transfers"}:
        raise RuntimeError(f"Unknown document table: {table}")
    current = conn.execute(f"SELECT COALESCE(MAX(id), 0) AS n FROM {table}").fetchone()["n"]
    return f"{prefix}-{current + 1:04d}"


def _ensure_balance(conn: sqlite3.Connection, product_id: int, store_id: int) -> None:
    conn.execute(
        """
        INSERT INTO stock_balances (product_id, store_id, quantity, total_value, updated_at)
        VALUES (?, ?, 0, 0, ?)
        ON CONFLICT(product_id, store_id) DO NOTHING
        """,
        (product_id, store_id, _now()),
    )


def _balance(conn: sqlite3.Connection, product_id: int, store_id: int) -> sqlite3.Row:
    _ensure_balance(conn, product_id, store_id)
    row = conn.execute(
        "SELECT quantity, total_value FROM stock_balances WHERE product_id = ? AND store_id = ?",
        (product_id, store_id),
    ).fetchone()
    if row is None:
        raise LedgerError("لا يوجد سجل مخزون لهذا الصنف في هذا الفرع.")
    return row


def _apply_inbound(
    conn: sqlite3.Connection, product_id: int, store_id: int, quantity_ths: int, value_cents: int
) -> None:
    row = _balance(conn, product_id, store_id)
    conn.execute(
        """
        UPDATE stock_balances
        SET quantity = ?, total_value = ?, updated_at = ?
        WHERE product_id = ? AND store_id = ?
        """,
        (row["quantity"] + quantity_ths, row["total_value"] + value_cents, _now(), product_id, store_id),
    )


def _apply_outbound(
    conn: sqlite3.Connection, product: dict, store_id: int, quantity_ths: int, store_name: str = ""
) -> tuple[int, int]:
    """Remove stock. Returns (cost in cents, average-cost rate)."""
    row = _balance(conn, product["id"], store_id)
    have = int(row["quantity"])
    value = int(row["total_value"])
    if quantity_ths > have:
        owned = format_qty(from_thousandths(have))
        place = f" في {store_name}" if store_name else ""
        raise LedgerError(
            f"الكمية غير كافية من {product.get('label') or product['name']}{place}. المتوفر {owned} {product['unit']}."
        )
    if have == 0:
        average = Decimal("0")
    else:
        average = (Decimal(value) / Decimal(100)) / (Decimal(have) / Decimal(1000))
    rate = to_rate(average)
    if quantity_ths == have:
        cost = value
        new_qty = 0
        new_value = 0
    else:
        sold_units = Decimal(quantity_ths) / Decimal(1000)
        cost = to_cents(sold_units * average)
        if cost > value:
            cost = value
        new_qty = have - quantity_ths
        new_value = value - cost
    conn.execute(
        """
        UPDATE stock_balances
        SET quantity = ?, total_value = ?, updated_at = ?
        WHERE product_id = ? AND store_id = ?
        """,
        (new_qty, new_value, _now(), product["id"], store_id),
    )
    return cost, rate


def _document_lines(lines: list[dict], amount_key: str | None = None) -> list[dict]:
    if not lines:
        raise LedgerError("أضف سطرًا واحدًا على الأقل.")
    parsed = []
    seen: set[int] = set()
    for index, line in enumerate(lines, start=1):
        try:
            product_id = int(line["product_id"])
        except (KeyError, TypeError, ValueError) as exc:
            raise LedgerError(f"السطر {index}: اختر صنفًا.") from exc
        if product_id in seen:
            raise LedgerError(f"السطر {index}: هذا الصنف مكرر. استخدم سطرًا واحدًا.")
        seen.add(product_id)
        item = {"product_id": product_id, "quantity": line.get("quantity", "")}
        if amount_key:
            if amount_key not in line:
                raise LedgerError(f"السطر {index}: أدخل المبلغ.")
            item[amount_key] = line[amount_key]
        parsed.append(item)
    return parsed


def receive_purchase(
    conn: sqlite3.Connection,
    *,
    supplier_id: int,
    purchased_at: object,
    lines: list[dict],
    reference: object = "",
    notes: object = "",
    store_id: int | None = None,
) -> int:
    when = parse_date(purchased_at, label="تاريخ الشراء")
    note_text = clean_text(notes, limit=300)
    ref = clean_text(reference, limit=40)
    parsed = _document_lines(lines, "unit_cost")
    with transaction(conn):
        store = require_store(conn, store_id or default_store_id(conn), must_be_active=True)
        supplier = require_supplier(conn, supplier_id, must_be_active=True)
        if not ref:
            ref = _next_reference(conn, "purchases", "PUR")
        prepared = []
        total = 0
        for line in parsed:
            product = require_product(conn, line["product_id"], must_be_active=True)
            quantity = parse_qty(line["quantity"])
            unit_cost = parse_money(line["unit_cost"], label="تكلفة الوحدة", allow_zero=True)
            line_total = to_cents(quantity * unit_cost)
            prepared.append(
                {
                    "product": product,
                    "quantity": to_thousandths(quantity),
                    "unit_cost": to_cents(unit_cost),
                    "line_total": line_total,
                }
            )
            total += line_total
        cursor = conn.execute(
            """
            INSERT INTO purchases (supplier_id, store_id, purchased_at, reference, notes, total_cost, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (supplier["id"], store["id"], when, ref, note_text, total, _now()),
        )
        purchase_id = int(cursor.lastrowid)
        for line in prepared:
            conn.execute(
                """
                INSERT INTO purchase_lines (purchase_id, product_id, quantity, unit_cost, line_total)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    purchase_id,
                    line["product"]["id"],
                    line["quantity"],
                    line["unit_cost"],
                    line["line_total"],
                ),
            )
            _apply_inbound(conn, line["product"]["id"], store["id"], line["quantity"], line["line_total"])
            conn.execute(
                """
                INSERT INTO supplier_prices (supplier_id, product_id, unit_cost, effective_from, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (supplier["id"], line["product"]["id"], line["unit_cost"], when, _now()),
            )
        return purchase_id


def _store_ids_sql(column: str, store_ids: list[int] | None) -> tuple[str, list[object]]:
    if store_ids is None:
        return "", []
    if not store_ids:
        return " AND 1 = 0", []
    placeholders = ",".join("?" * len(store_ids))
    return f" AND {column} IN ({placeholders})", list(store_ids)


def _purchase_filters(
    *,
    store_ids: list[int] | None = None,
    q: str = "",
    store: str = "",
    supplier: str = "",
    start: str = "",
    end: str = "",
    min_amount: str = "",
    max_amount: str = "",
    min_lines: str = "",
) -> tuple[str, list[object]]:
    extra, params = _store_ids_sql("p.store_id", store_ids)
    term = q.strip()
    if term:
        extra += " AND (p.reference LIKE ? OR s.name LIKE ? OR COALESCE(st.name, '') LIKE ?)"
        like = f"%{term}%"
        params.extend((like, like, like))
    if store:
        extra += " AND COALESCE(st.name, '—') = ?"
        params.append(store)
    if supplier:
        extra += " AND s.name = ?"
        params.append(supplier)
    if start.strip():
        extra += " AND p.purchased_at >= ?"
        params.append(start.strip())
    if end.strip():
        extra += " AND p.purchased_at <= ?"
        params.append(end.strip())
    low = money_cents(min_amount)
    high = money_cents(max_amount)
    if low is not None:
        extra += " AND p.total_cost >= ?"
        params.append(low)
    if high is not None:
        extra += " AND p.total_cost <= ?"
        params.append(high)
    if min_lines.strip():
        try:
            extra += " AND (SELECT COUNT(*) FROM purchase_lines pl WHERE pl.purchase_id = p.id) >= ?"
            params.append(int(float(min_lines)))
        except ValueError:
            pass
    return extra, params


def count_purchases(
    conn: sqlite3.Connection,
    *,
    store_ids: list[int] | None = None,
    q: str = "",
    store: str = "",
    supplier: str = "",
    start: str = "",
    end: str = "",
    min_amount: str = "",
    max_amount: str = "",
    min_lines: str = "",
) -> int:
    extra, params = _purchase_filters(
        store_ids=store_ids,
        q=q,
        store=store,
        supplier=supplier,
        start=start,
        end=end,
        min_amount=min_amount,
        max_amount=max_amount,
        min_lines=min_lines,
    )
    row = conn.execute(
        f"""
        SELECT COUNT(*) AS n
        FROM purchases p
        JOIN suppliers s ON s.id = p.supplier_id
        LEFT JOIN stores st ON st.id = p.store_id
        WHERE 1 = 1 {extra}
        """,
        params,
    ).fetchone()
    return int(row["n"])


def purchase_facets(conn: sqlite3.Connection, *, store_ids: list[int] | None = None) -> dict:
    extra, params = _store_ids_sql("p.store_id", store_ids)
    stores = [
        row["name"]
        for row in conn.execute(
            f"""
            SELECT DISTINCT COALESCE(st.name, '—') AS name
            FROM purchases p
            LEFT JOIN stores st ON st.id = p.store_id
            WHERE 1 = 1 {extra}
            ORDER BY name
            """,
            params,
        )
    ]
    suppliers = [
        row["name"]
        for row in conn.execute(
            f"""
            SELECT DISTINCT s.name AS name
            FROM purchases p
            JOIN suppliers s ON s.id = p.supplier_id
            WHERE 1 = 1 {extra}
            ORDER BY name
            """,
            params,
        )
    ]
    return {"stores": stores, "suppliers": suppliers}


def list_purchases(
    conn: sqlite3.Connection,
    *,
    limit: int | None = None,
    offset: int = 0,
    store_ids: list[int] | None = None,
    q: str = "",
    store: str = "",
    supplier: str = "",
    start: str = "",
    end: str = "",
    min_amount: str = "",
    max_amount: str = "",
    min_lines: str = "",
) -> list[dict]:
    extra, extra_params = _purchase_filters(
        store_ids=store_ids,
        q=q,
        store=store,
        supplier=supplier,
        start=start,
        end=end,
        min_amount=min_amount,
        max_amount=max_amount,
        min_lines=min_lines,
    )
    sql = f"""
        SELECT p.*, s.name AS supplier_name, st.name AS store_name,
               (SELECT COUNT(*) FROM purchase_lines pl WHERE pl.purchase_id = p.id) AS line_count
        FROM purchases p
        JOIN suppliers s ON s.id = p.supplier_id
        LEFT JOIN stores st ON st.id = p.store_id
        WHERE 1 = 1 {extra}
        ORDER BY p.purchased_at DESC, p.id DESC
    """
    params: list[object] = list(extra_params)
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend((limit, offset))
    rows = conn.execute(sql, params)
    return [
        {
            "id": row["id"],
            "store_id": row["store_id"] if "store_id" in row.keys() else None,
            "store_name": row["store_name"] if "store_name" in row.keys() else "",
            "supplier_name": row["supplier_name"],
            "purchased_at": row["purchased_at"],
            "reference": row["reference"],
            "notes": row["notes"],
            "total_cost": from_cents(row["total_cost"]),
            "line_count": row["line_count"],
        }
        for row in rows
    ]


def get_purchase(conn: sqlite3.Connection, purchase_id: int) -> dict | None:
    row = conn.execute(
        """
        SELECT p.*, s.name AS supplier_name, st.name AS store_name
        FROM purchases p
        JOIN suppliers s ON s.id = p.supplier_id
        LEFT JOIN stores st ON st.id = p.store_id
        WHERE p.id = ?
        """,
        (purchase_id,),
    ).fetchone()
    if row is None:
        return None
    lines = conn.execute(
        """
        SELECT pl.*, pr.name, pr.sku, pr.unit, pr.size, pr.color
        FROM purchase_lines pl
        JOIN products pr ON pr.id = pl.product_id
        WHERE pl.purchase_id = ?
        ORDER BY pl.id
        """,
        (purchase_id,),
    )
    return {
        "id": row["id"],
        "store_id": row["store_id"] if "store_id" in row.keys() else None,
        "store_name": row["store_name"] if "store_name" in row.keys() else "",
        "supplier_name": row["supplier_name"],
        "purchased_at": row["purchased_at"],
        "reference": row["reference"],
        "notes": row["notes"],
        "total_cost": from_cents(row["total_cost"]),
        "lines": [
            {
                "sku": line["sku"],
                "name": product_label(line),
                "unit": line["unit"],
                "size": line["size"] if "size" in line.keys() else "",
                "color": line["color"] if "color" in line.keys() else "",
                "quantity": from_thousandths(line["quantity"]),
                "unit_cost": from_cents(line["unit_cost"]),
                "line_total": from_cents(line["line_total"]),
            }
            for line in lines
        ],
    }


def record_sale(
    conn: sqlite3.Connection,
    *,
    sold_at: object,
    lines: list[dict],
    customer_name: object = "",
    reference: object = "",
    notes: object = "",
    store_id: int | None = None,
) -> int:
    when = parse_date(sold_at, label="تاريخ البيع")
    customer = clean_text(customer_name, limit=120) or "زبون عابر"
    note_text = clean_text(notes, limit=300)
    ref = clean_text(reference, limit=40)
    parsed = _document_lines(lines, "unit_price")
    with transaction(conn):
        store = require_store(conn, store_id or default_store_id(conn), must_be_active=True)
        if not ref:
            ref = _next_reference(conn, "sales", "SAL")
        prepared = []
        total_revenue = 0
        total_cogs = 0
        for line in parsed:
            product = require_product(conn, line["product_id"], must_be_active=True)
            quantity = parse_qty(line["quantity"])
            unit_price = parse_money(line["unit_price"], label="سعر البيع", allow_zero=True)
            revenue = to_cents(quantity * unit_price)
            cost, rate = _apply_outbound(
                conn, product, store["id"], to_thousandths(quantity), store["name"]
            )
            prepared.append(
                {
                    "product_id": product["id"],
                    "quantity": to_thousandths(quantity),
                    "unit_price": to_cents(unit_price),
                    "unit_cost": rate,
                    "line_revenue": revenue,
                    "line_cogs": cost,
                }
            )
            total_revenue += revenue
            total_cogs += cost
        cursor = conn.execute(
            """
            INSERT INTO sales (
                sold_at, store_id, customer_name, reference, notes, total_revenue, total_cogs, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (when, store["id"], customer, ref, note_text, total_revenue, total_cogs, _now()),
        )
        sale_id = int(cursor.lastrowid)
        for line in prepared:
            conn.execute(
                """
                INSERT INTO sale_lines (
                    sale_id, product_id, quantity, unit_price, unit_cost, line_revenue, line_cogs
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sale_id,
                    line["product_id"],
                    line["quantity"],
                    line["unit_price"],
                    line["unit_cost"],
                    line["line_revenue"],
                    line["line_cogs"],
                ),
            )
        return sale_id


def _sale_filters(
    *,
    store_ids: list[int] | None = None,
    q: str = "",
    store: str = "",
    customer: str = "",
    start: str = "",
    end: str = "",
    min_amount: str = "",
    max_amount: str = "",
    profit: str = "",
) -> tuple[str, list[object]]:
    extra, params = _store_ids_sql("s.store_id", store_ids)
    term = q.strip()
    if term:
        extra += " AND (s.reference LIKE ? OR s.customer_name LIKE ? OR COALESCE(st.name, '') LIKE ?)"
        like = f"%{term}%"
        params.extend((like, like, like))
    if store:
        extra += " AND COALESCE(st.name, '—') = ?"
        params.append(store)
    if customer:
        extra += " AND s.customer_name = ?"
        params.append(customer)
    if start.strip():
        extra += " AND s.sold_at >= ?"
        params.append(start.strip())
    if end.strip():
        extra += " AND s.sold_at <= ?"
        params.append(end.strip())
    low = money_cents(min_amount)
    high = money_cents(max_amount)
    if low is not None:
        extra += " AND s.total_revenue >= ?"
        params.append(low)
    if high is not None:
        extra += " AND s.total_revenue <= ?"
        params.append(high)
    if profit == "gain":
        extra += " AND s.total_revenue > s.total_cogs"
    elif profit == "loss":
        extra += " AND s.total_revenue < s.total_cogs"
    elif profit == "zero":
        extra += " AND s.total_revenue = s.total_cogs"
    return extra, params


def count_sales(
    conn: sqlite3.Connection,
    *,
    store_ids: list[int] | None = None,
    q: str = "",
    store: str = "",
    customer: str = "",
    start: str = "",
    end: str = "",
    min_amount: str = "",
    max_amount: str = "",
    profit: str = "",
) -> int:
    extra, params = _sale_filters(
        store_ids=store_ids,
        q=q,
        store=store,
        customer=customer,
        start=start,
        end=end,
        min_amount=min_amount,
        max_amount=max_amount,
        profit=profit,
    )
    row = conn.execute(
        f"""
        SELECT COUNT(*) AS n
        FROM sales s
        LEFT JOIN stores st ON st.id = s.store_id
        WHERE 1 = 1 {extra}
        """,
        params,
    ).fetchone()
    return int(row["n"])


def sale_facets(conn: sqlite3.Connection, *, store_ids: list[int] | None = None) -> dict:
    extra, params = _store_ids_sql("s.store_id", store_ids)
    stores = [
        row["name"]
        for row in conn.execute(
            f"""
            SELECT DISTINCT COALESCE(st.name, '—') AS name
            FROM sales s
            LEFT JOIN stores st ON st.id = s.store_id
            WHERE 1 = 1 {extra}
            ORDER BY name
            """,
            params,
        )
    ]
    customers = [
        row["name"]
        for row in conn.execute(
            f"""
            SELECT DISTINCT s.customer_name AS name
            FROM sales s
            WHERE 1 = 1 {extra}
            ORDER BY name
            """,
            params,
        )
        if row["name"]
    ]
    return {"stores": stores, "customers": customers}


def list_sales(
    conn: sqlite3.Connection,
    *,
    limit: int | None = None,
    offset: int = 0,
    store_ids: list[int] | None = None,
    q: str = "",
    store: str = "",
    customer: str = "",
    start: str = "",
    end: str = "",
    min_amount: str = "",
    max_amount: str = "",
    profit: str = "",
) -> list[dict]:
    extra, extra_params = _sale_filters(
        store_ids=store_ids,
        q=q,
        store=store,
        customer=customer,
        start=start,
        end=end,
        min_amount=min_amount,
        max_amount=max_amount,
        profit=profit,
    )
    sql = f"""
        SELECT s.*, st.name AS store_name,
               (SELECT COUNT(*) FROM sale_lines sl WHERE sl.sale_id = s.id) AS line_count
        FROM sales s
        LEFT JOIN stores st ON st.id = s.store_id
        WHERE 1 = 1 {extra}
        ORDER BY s.sold_at DESC, s.id DESC
    """
    params: list[object] = list(extra_params)
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend((limit, offset))
    rows = conn.execute(sql, params)
    return [_sale_header(row) for row in rows]


def get_sale(conn: sqlite3.Connection, sale_id: int) -> dict | None:
    row = conn.execute(
        """
        SELECT s.*, st.name AS store_name
        FROM sales s
        LEFT JOIN stores st ON st.id = s.store_id
        WHERE s.id = ?
        """,
        (sale_id,),
    ).fetchone()
    if row is None:
        return None
    lines = conn.execute(
        """
        SELECT sl.*, pr.name, pr.sku, pr.unit, pr.size, pr.color
        FROM sale_lines sl
        JOIN products pr ON pr.id = sl.product_id
        WHERE sl.sale_id = ?
        ORDER BY sl.id
        """,
        (sale_id,),
    )
    header = _sale_header(row)
    header["lines"] = []
    for line in lines:
        revenue = from_cents(line["line_revenue"])
        cost = from_cents(line["line_cogs"])
        header["lines"].append(
            {
                "sku": line["sku"],
                "name": product_label(line),
                "unit": line["unit"],
                "size": line["size"] if "size" in line.keys() else "",
                "color": line["color"] if "color" in line.keys() else "",
                "quantity": from_thousandths(line["quantity"]),
                "unit_price": from_cents(line["unit_price"]),
                "unit_cost": from_rate(line["unit_cost"]),
                "line_revenue": revenue,
                "line_cogs": cost,
                "gross_profit": revenue - cost,
            }
        )
    return header


def _sale_header(row: sqlite3.Row) -> dict:
    revenue = from_cents(row["total_revenue"])
    cost = from_cents(row["total_cogs"])
    return {
        "id": row["id"],
        "sold_at": row["sold_at"],
        "store_id": row["store_id"] if "store_id" in row.keys() else None,
        "store_name": row["store_name"] if "store_name" in row.keys() else "",
        "customer_name": row["customer_name"],
        "reference": row["reference"],
        "notes": row["notes"],
        "total_revenue": revenue,
        "total_cogs": cost,
        "gross_profit": revenue - cost,
        "line_count": row["line_count"] if "line_count" in row.keys() else None,
    }


def adjust_stock(
    conn: sqlite3.Connection,
    *,
    product_id: int,
    quantity_change: object,
    adjusted_at: object,
    reason: object,
    notes: object = "",
    unit_cost: object = None,
    store_id: int | None = None,
) -> int:
    change = parse_qty(quantity_change, label="تغير الكمية", signed=True)
    when = parse_date(adjusted_at, label="تاريخ التسوية")
    why = clean_text(reason, limit=60)
    if why not in ADJUSTMENT_REASONS:
        raise LedgerError("اختر السبب.")
    note_text = clean_text(notes, limit=300)
    with transaction(conn):
        store = require_store(conn, store_id or default_store_id(conn), must_be_active=True)
        product = require_product(conn, product_id)
        if change > 0:
            blank = unit_cost is None or str(unit_cost).strip() == ""
            balance = _balance(conn, product["id"], store["id"])
            if blank:
                if balance["quantity"] == 0:
                    raise LedgerError("أدخل تكلفة الوحدة عند إضافة مخزون لصنف فارغ.")
                average = (Decimal(balance["total_value"]) / Decimal(100)) / (
                    Decimal(balance["quantity"]) / Decimal(1000)
                )
                added = to_cents(change * average)
                rate = to_rate(average)
            else:
                cost = parse_money(unit_cost, label="تكلفة الوحدة", allow_zero=True)
                added = to_cents(change * cost)
                rate = to_rate(cost)
            _apply_inbound(conn, product["id"], store["id"], to_thousandths(change), added)
            value_change = added
            quantity_change_ths = to_thousandths(change)
        else:
            removed = to_thousandths(abs(change))
            cost, rate = _apply_outbound(conn, product, store["id"], removed, store["name"])
            value_change = -cost
            quantity_change_ths = -removed
        cursor = conn.execute(
            """
            INSERT INTO stock_adjustments (
                product_id, store_id, quantity_change, value_change, unit_cost, reason, adjusted_at, notes, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (product["id"], store["id"], quantity_change_ths, value_change, rate, why, when, note_text, _now()),
        )
        return int(cursor.lastrowid)


def count_adjustments(conn: sqlite3.Connection, *, store_ids: list[int] | None = None) -> int:
    extra, extra_params = _store_ids_sql("a.store_id", store_ids)
    row = conn.execute(
        f"SELECT COUNT(*) AS n FROM stock_adjustments a WHERE 1 = 1 {extra}",
        extra_params,
    ).fetchone()
    return int(row["n"])


def list_adjustments(
    conn: sqlite3.Connection, *, limit: int | None = None, offset: int = 0, store_ids: list[int] | None = None
) -> list[dict]:
    extra, extra_params = _store_ids_sql("a.store_id", store_ids)
    sql = f"""
        SELECT a.*, p.name, p.sku, p.unit, p.size, p.color, st.name AS store_name
        FROM stock_adjustments a
        JOIN products p ON p.id = a.product_id
        LEFT JOIN stores st ON st.id = a.store_id
        WHERE 1 = 1 {extra}
        ORDER BY a.adjusted_at DESC, a.id DESC
    """
    params: list[object] = list(extra_params)
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend((limit, offset))
    rows = conn.execute(sql, params)
    return [
        {
            "id": row["id"],
            "adjusted_at": row["adjusted_at"],
            "sku": row["sku"],
            "name": product_label(row),
            "unit": row["unit"],
            "store_name": row["store_name"] if "store_name" in row.keys() else "",
            "quantity_change": from_thousandths(row["quantity_change"]),
            "value_change": from_cents(row["value_change"]),
            "unit_cost": from_rate(row["unit_cost"]),
            "reason": row["reason"],
            "notes": row["notes"],
        }
        for row in rows
    ]


def transfer_stock(
    conn: sqlite3.Connection,
    *,
    from_store_id: int,
    to_store_id: int,
    transferred_at: object,
    lines: list[dict],
    reference: object = "",
    notes: object = "",
) -> int:
    if from_store_id == to_store_id:
        raise LedgerError("فرع المصدر وفرع الوجهة يجب أن يختلفا.")
    when = parse_date(transferred_at, label="تاريخ التحويل")
    parsed = _document_lines(lines)
    with transaction(conn):
        source = require_store(conn, from_store_id, must_be_active=True)
        dest = require_store(conn, to_store_id, must_be_active=True)
        ref = clean_text(reference, limit=40) or _next_reference(conn, "stock_transfers", "TRN")
        prepared = []
        for line in parsed:
            product = require_product(conn, line["product_id"], must_be_active=True)
            quantity = parse_qty(line["quantity"])
            qty_ths = to_thousandths(quantity)
            cost, rate = _apply_outbound(conn, product, source["id"], qty_ths, source["name"])
            _apply_inbound(conn, product["id"], dest["id"], qty_ths, cost)
            prepared.append(
                {
                    "product_id": product["id"],
                    "quantity": qty_ths,
                    "unit_cost": rate,
                    "line_value": cost,
                }
            )
        cursor = conn.execute(
            """
            INSERT INTO stock_transfers (
                from_store_id, to_store_id, transferred_at, reference, notes, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (source["id"], dest["id"], when, ref, clean_text(notes, limit=300), _now()),
        )
        transfer_id = int(cursor.lastrowid)
        for line in prepared:
            conn.execute(
                """
                INSERT INTO stock_transfer_lines (
                    transfer_id, product_id, quantity, unit_cost, line_value
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (transfer_id, line["product_id"], line["quantity"], line["unit_cost"], line["line_value"]),
            )
        return transfer_id


def _transfer_scope(store_ids: list[int] | None) -> tuple[str, list[object]]:
    if store_ids is None:
        return "", []
    if not store_ids:
        return " AND 1 = 0", []
    placeholders = ",".join("?" * len(store_ids))
    extra = f" AND (t.from_store_id IN ({placeholders}) OR t.to_store_id IN ({placeholders}))"
    return extra, list(store_ids) + list(store_ids)


def count_transfers(conn: sqlite3.Connection, *, store_ids: list[int] | None = None) -> int:
    extra, extra_params = _transfer_scope(store_ids)
    row = conn.execute(
        f"SELECT COUNT(*) AS n FROM stock_transfers t WHERE 1 = 1 {extra}",
        extra_params,
    ).fetchone()
    return int(row["n"])


def list_transfers(
    conn: sqlite3.Connection, *, limit: int | None = None, offset: int = 0, store_ids: list[int] | None = None
) -> list[dict]:
    extra, extra_params = _transfer_scope(store_ids)
    sql = f"""
        SELECT t.*, a.name AS from_name, b.name AS to_name,
               (SELECT COUNT(*) FROM stock_transfer_lines l WHERE l.transfer_id = t.id) AS line_count
        FROM stock_transfers t
        JOIN stores a ON a.id = t.from_store_id
        JOIN stores b ON b.id = t.to_store_id
        WHERE 1 = 1 {extra}
        ORDER BY t.transferred_at DESC, t.id DESC
    """
    params: list[object] = list(extra_params)
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend((limit, offset))
    rows = conn.execute(sql, params)
    return [
        {
            "id": row["id"],
            "from_store_id": row["from_store_id"],
            "to_store_id": row["to_store_id"],
            "from_name": row["from_name"],
            "to_name": row["to_name"],
            "transferred_at": row["transferred_at"],
            "reference": row["reference"],
            "notes": row["notes"],
            "line_count": row["line_count"],
        }
        for row in rows
    ]


def add_expense(
    conn: sqlite3.Connection,
    *,
    spent_at: object,
    category: object,
    amount: object,
    notes: object = "",
) -> int:
    when = parse_date(spent_at, label="تاريخ المصروف")
    kind = clean_text(category, limit=40)
    if kind not in EXPENSE_CATEGORIES:
        raise LedgerError("اختر فئة المصروف.")
    spent = parse_money(amount, label="المبلغ", allow_zero=False)
    with transaction(conn):
        cursor = conn.execute(
            """
            INSERT INTO expenses (spent_at, category, amount, notes, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (when, kind, to_cents(spent), clean_text(notes, limit=300), _now()),
        )
        return int(cursor.lastrowid)


def delete_expense(conn: sqlite3.Connection, expense_id: int) -> None:
    with transaction(conn):
        cursor = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        if cursor.rowcount == 0:
            raise LedgerError("هذا المصروف غير موجود.")


def count_expenses(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) AS n FROM expenses").fetchone()["n"])


def list_expenses(conn: sqlite3.Connection, *, limit: int | None = None, offset: int = 0) -> list[dict]:
    sql = """
        SELECT * FROM expenses
        ORDER BY spent_at DESC, id DESC
    """
    params: list[object] = []
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend((limit, offset))
    rows = conn.execute(sql, params)
    return [
        {
            "id": row["id"],
            "spent_at": row["spent_at"],
            "category": row["category"],
            "amount": from_cents(row["amount"]),
            "notes": row["notes"],
        }
        for row in rows
    ]
