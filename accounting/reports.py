"""Financial and performance reports.

Profit is recognized when goods are sold. Purchases sit in inventory
until then, at weighted average cost.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from decimal import Decimal

from accounting.catalog import price_matrix
from accounting.money import average_cost, from_cents, from_thousandths, percent


def month_to_date(today: date | None = None) -> tuple[date, date]:
    today = today or date.today()
    return today.replace(day=1), today


def profit_and_loss(conn: sqlite3.Connection, start: date, end: date) -> dict:
    start_s, end_s = start.isoformat(), end.isoformat()
    sales = conn.execute(
        """
        SELECT COALESCE(SUM(total_revenue), 0) AS revenue,
               COALESCE(SUM(total_cogs), 0) AS cogs,
               COUNT(*) AS sale_count
        FROM sales
        WHERE sold_at >= ? AND sold_at <= ?
        """,
        (start_s, end_s),
    ).fetchone()
    units = conn.execute(
        """
        SELECT COALESCE(SUM(sl.quantity), 0) AS units
        FROM sale_lines sl
        JOIN sales s ON s.id = sl.sale_id
        WHERE s.sold_at >= ? AND s.sold_at <= ?
        """,
        (start_s, end_s),
    ).fetchone()
    write_offs = conn.execute(
        """
        SELECT COALESCE(SUM(CASE WHEN value_change < 0 THEN -value_change ELSE 0 END), 0) AS loss
        FROM stock_adjustments
        WHERE adjusted_at >= ? AND adjusted_at <= ?
        """,
        (start_s, end_s),
    ).fetchone()
    expense_rows = conn.execute(
        """
        SELECT category, COALESCE(SUM(amount), 0) AS amount
        FROM expenses
        WHERE spent_at >= ? AND spent_at <= ?
        GROUP BY category
        ORDER BY category
        """,
        (start_s, end_s),
    ).fetchall()
    purchases = conn.execute(
        """
        SELECT COALESCE(SUM(total_cost), 0) AS total
        FROM purchases
        WHERE purchased_at >= ? AND purchased_at <= ?
        """,
        (start_s, end_s),
    ).fetchone()
    revenue = from_cents(sales["revenue"])
    cogs = from_cents(sales["cogs"])
    gross = revenue - cogs
    write = from_cents(write_offs["loss"])
    expenses = [{"category": row["category"], "amount": from_cents(row["amount"])} for row in expense_rows]
    expense_total = sum((row["amount"] for row in expenses), Decimal("0.00"))
    net = gross - write - expense_total
    return {
        "revenue": revenue,
        "cogs": cogs,
        "gross_profit": gross,
        "gross_margin": percent(gross, revenue),
        "write_offs": write,
        "expenses": expenses,
        "expense_total": expense_total,
        "net_profit": net,
        "net_margin": percent(net, revenue),
        "sale_count": int(sales["sale_count"]),
        "units_sold": from_thousandths(units["units"]),
        "purchases": from_cents(purchases["total"]),
    }


def product_performance(conn: sqlite3.Connection, start: date, end: date) -> list[dict]:
    rows = conn.execute(
        """
        SELECT p.sku, p.name, p.unit,
               SUM(sl.quantity) AS quantity,
               SUM(sl.line_revenue) AS revenue,
               SUM(sl.line_cogs) AS cogs
        FROM sale_lines sl
        JOIN sales s ON s.id = sl.sale_id
        JOIN products p ON p.id = sl.product_id
        WHERE s.sold_at >= ? AND s.sold_at <= ?
        GROUP BY p.id
        """,
        (start.isoformat(), end.isoformat()),
    )
    products = []
    for row in rows:
        revenue = from_cents(row["revenue"])
        cogs = from_cents(row["cogs"])
        gross = revenue - cogs
        products.append(
            {
                "sku": row["sku"],
                "name": row["name"],
                "unit": row["unit"],
                "quantity": from_thousandths(row["quantity"]),
                "revenue": revenue,
                "cogs": cogs,
                "gross_profit": gross,
                "margin": percent(gross, revenue),
            }
        )
    products.sort(key=lambda item: item["gross_profit"], reverse=True)
    return products


def inventory_rows(
    conn: sqlite3.Connection, store_id: int | None = None, store_ids: list[int] | None = None
) -> list[dict]:
    sql = """
        SELECT p.sku, p.name, p.unit, p.category, p.active, p.reorder_level,
               p.brand, p.size, p.color,
               b.quantity, b.total_value, st.name AS store_name, b.store_id
        FROM products p
        JOIN stock_balances b ON b.product_id = p.id
        JOIN stores st ON st.id = b.store_id
        WHERE b.quantity != 0 OR p.active = 1
    """
    params: list[object] = []
    if store_id is not None:
        sql += " AND b.store_id = ?"
        params.append(store_id)
    elif store_ids is not None:
        if not store_ids:
            return []
        placeholders = ",".join("?" * len(store_ids))
        sql += f" AND b.store_id IN ({placeholders})"
        params.extend(store_ids)
    sql += " ORDER BY p.brand, p.name, p.size, st.name"
    items = []
    for row in conn.execute(sql, params):
        quantity = from_thousandths(row["quantity"])
        value = from_cents(row["total_value"])
        items.append(
            {
                "sku": row["sku"],
                "name": row["name"],
                "brand": row["brand"],
                "size": row["size"],
                "color": row["color"],
                "unit": row["unit"],
                "category": row["category"],
                "store_id": row["store_id"],
                "store_name": row["store_name"],
                "active": bool(row["active"]),
                "on_hand": quantity,
                "reorder_level": from_thousandths(row["reorder_level"]),
                "avg_cost": average_cost(row["quantity"], row["total_value"]),
                "stock_value": value,
                "low": bool(row["active"]) and row["quantity"] <= row["reorder_level"],
            }
        )
    return items


def inventory_value(
    conn: sqlite3.Connection, store_id: int | None = None, store_ids: list[int] | None = None
) -> Decimal:
    sql = "SELECT COALESCE(SUM(total_value), 0) AS total FROM stock_balances WHERE 1 = 1"
    params: list[object] = []
    if store_id is not None:
        sql += " AND store_id = ?"
        params.append(store_id)
    elif store_ids is not None:
        if not store_ids:
            return Decimal("0.00")
        placeholders = ",".join("?" * len(store_ids))
        sql += f" AND store_id IN ({placeholders})"
        params.extend(store_ids)
    total = conn.execute(sql, params).fetchone()
    return from_cents(total["total"])


def low_stock(
    conn: sqlite3.Connection, store_id: int | None = None, store_ids: list[int] | None = None
) -> list[dict]:
    return [row for row in inventory_rows(conn, store_id, store_ids) if row["low"]]


def supplier_spend(conn: sqlite3.Connection, start: date, end: date) -> list[dict]:
    rows = conn.execute(
        """
        SELECT s.name, COUNT(p.id) AS orders, COALESCE(SUM(p.total_cost), 0) AS total
        FROM purchases p
        JOIN suppliers s ON s.id = p.supplier_id
        WHERE p.purchased_at >= ? AND p.purchased_at <= ?
        GROUP BY s.id
        ORDER BY total DESC, s.name
        """,
        (start.isoformat(), end.isoformat()),
    )
    return [
        {"name": row["name"], "orders": int(row["orders"]), "total": from_cents(row["total"])}
        for row in rows
    ]


def stock_equation(conn: sqlite3.Connection) -> dict:
    """Purchases plus stock added should equal stock on hand, cost sold, and write-offs."""
    purchases = from_cents(
        conn.execute("SELECT COALESCE(SUM(total_cost), 0) AS n FROM purchases").fetchone()["n"]
    )
    added = from_cents(
        conn.execute(
            """
            SELECT COALESCE(SUM(CASE WHEN value_change > 0 THEN value_change ELSE 0 END), 0) AS n
            FROM stock_adjustments
            """
        ).fetchone()["n"]
    )
    write_offs = from_cents(
        conn.execute(
            """
            SELECT COALESCE(SUM(CASE WHEN value_change < 0 THEN -value_change ELSE 0 END), 0) AS n
            FROM stock_adjustments
            """
        ).fetchone()["n"]
    )
    cogs = from_cents(conn.execute("SELECT COALESCE(SUM(total_cogs), 0) AS n FROM sales").fetchone()["n"])
    inventory = inventory_value(conn)
    left = purchases + added
    right = inventory + cogs + write_offs
    return {
        "purchases": purchases,
        "added": added,
        "inventory": inventory,
        "cogs": cogs,
        "write_offs": write_offs,
        "difference": left - right,
        "balanced": left == right,
    }


def build_report(conn: sqlite3.Connection, start: date, end: date) -> dict:
    pnl = profit_and_loss(conn, start, end)
    products = product_performance(conn, start, end)
    inventory = inventory_rows(conn)
    total_inventory = sum((row["stock_value"] for row in inventory), Decimal("0.00"))
    revenue = pnl["revenue"]
    for product in products:
        product["share"] = percent(product["revenue"], revenue)
    sell_through = None
    if total_inventory:
        sell_through = (pnl["cogs"] / total_inventory).quantize(Decimal("0.01"))
    average_sale = None
    if pnl["sale_count"]:
        average_sale = (pnl["revenue"] / pnl["sale_count"]).quantize(Decimal("0.01"))
    return {
        "start": start,
        "end": end,
        "pnl": pnl,
        "products": products,
        "inventory": inventory,
        "inventory_total": total_inventory,
        "suppliers": supplier_spend(conn, start, end),
        "prices": price_matrix(conn),
        "equation": stock_equation(conn),
        "average_sale": average_sale,
        "sell_through": sell_through,
    }
