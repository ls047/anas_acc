"""Sample shoe-group activity so the reports are not empty on first launch."""

from __future__ import annotations

import sqlite3
from datetime import date

from accounting.books import add_expense, adjust_stock, receive_purchase, record_sale, transfer_stock
from accounting.catalog import create_product, create_store, create_supplier, set_supplier_price


def _on(today: date, day: int) -> str:
    return date(today.year, today.month, min(day, today.day)).isoformat()


def seed_demo(conn: sqlite3.Connection, today: date | None = None) -> None:
    today = today or date.today()
    warehouse = create_store(conn, code="WH", name="المستودع", kind="warehouse", address="المنطقة الصناعية")
    mazeh = create_store(conn, code="MZ", name="فرع المزة", kind="shop", address="شارع المزة")
    hamra = create_store(conn, code="HM", name="فرع الحمراء", kind="shop", address="الحمراء")

    fajr = create_supplier(
        conn,
        name="شركة الفجر للأحذية",
        contact_name="رامي الفجر",
        phone="555-0201",
        email="orders@fajr-shoes.example",
        address="مستودع الجملة، المنطقة الحرة",
    )
    atlas = create_supplier(
        conn,
        name="توزيع أطلس",
        contact_name="لينا أطلس",
        phone="555-0208",
        email="sales@atlas-dist.example",
        address="طريق المطار",
    )

    def pair(
        sku: str,
        name: str,
        brand: str,
        gender: str,
        color: str,
        size: str,
        price: str,
        reorder: str,
    ) -> int:
        return create_product(
            conn,
            sku=sku,
            name=name,
            unit="زوج",
            category="أحذية",
            brand=brand,
            gender=gender,
            season="طوال السنة",
            color=color,
            size=size,
            selling_price=price,
            reorder_level=reorder,
            barcode=sku,
        )

    run40 = pair("RUN-40", "عدّاء الطريق", "أديداس", "رجالي", "أسود", "40", "45.00", "4")
    run42 = pair("RUN-42", "عدّاء الطريق", "أديداس", "رجالي", "أسود", "42", "45.00", "4")
    heel38 = pair("HEEL-38", "كعب المساء", "إيلينا", "نسائي", "أسود", "38", "55.00", "3")
    kid32 = pair("KID-32", "سنيكر أطفال", "سكيتشرز", "أطفال", "أبيض", "32", "18.00", "8")

    day = _on(today, 1)
    set_supplier_price(conn, supplier_id=atlas, product_id=run40, unit_cost="29.00", effective_from=day)
    set_supplier_price(conn, supplier_id=atlas, product_id=kid32, unit_cost="11.00", effective_from=day)

    receive_purchase(
        conn,
        supplier_id=fajr,
        store_id=warehouse,
        purchased_at=day,
        lines=[
            {"product_id": run40, "quantity": "20", "unit_cost": "28.00"},
            {"product_id": run42, "quantity": "20", "unit_cost": "28.00"},
            {"product_id": heel38, "quantity": "12", "unit_cost": "32.00"},
            {"product_id": kid32, "quantity": "16", "unit_cost": "10.00"},
        ],
    )
    transfer_stock(
        conn,
        from_store_id=warehouse,
        to_store_id=mazeh,
        transferred_at=_on(today, 2),
        lines=[
            {"product_id": run40, "quantity": "8"},
            {"product_id": run42, "quantity": "8"},
            {"product_id": heel38, "quantity": "5"},
            {"product_id": kid32, "quantity": "4"},
        ],
    )
    transfer_stock(
        conn,
        from_store_id=warehouse,
        to_store_id=hamra,
        transferred_at=_on(today, 2),
        lines=[
            {"product_id": run40, "quantity": "6"},
            {"product_id": run42, "quantity": "5"},
            {"product_id": heel38, "quantity": "3"},
            {"product_id": kid32, "quantity": "6"},
        ],
    )
    record_sale(
        conn,
        store_id=mazeh,
        sold_at=_on(today, 5),
        customer_name="زبون عابر",
        lines=[
            {"product_id": run40, "quantity": "2", "unit_price": "45"},
            {"product_id": heel38, "quantity": "1", "unit_price": "55"},
        ],
    )
    record_sale(
        conn,
        store_id=hamra,
        sold_at=_on(today, 6),
        customer_name="نادية صالح",
        lines=[
            {"product_id": run42, "quantity": "1", "unit_price": "45"},
            {"product_id": kid32, "quantity": "2", "unit_price": "18"},
        ],
    )
    adjust_stock(
        conn,
        store_id=warehouse,
        product_id=run40,
        quantity_change="-1",
        adjusted_at=_on(today, 8),
        reason="بضاعة تالفة",
    )
    add_expense(conn, spent_at=_on(today, 1), category="إيجار", amount="50")
    add_expense(conn, spent_at=_on(today, 3), category="نقل", amount="20")
    conn.execute("INSERT INTO meta (key, value) VALUES ('demo', '1')")
    conn.execute("INSERT INTO meta (key, value) VALUES ('demo_kind', 'shoes')")


_ENGLISH_DEMO = {
    "Rice 5kg",
    "Sunflower oil 1L",
    "Sugar 1kg",
    "Coffee 250g",
    "Black tea 100 bags",
    "Flour 2kg",
    "Soap bar",
    "Detergent 2kg",
}

_GROCERY_ARABIC = {
    "أرز 5 كغ",
    "زيت دوار الشمس 1 لتر",
    "سكر 1 كغ",
    "قهوة 250 غ",
    "شاي أسود 100 كيس",
    "طحين 2 كغ",
    "صابون",
    "مسحوق غسيل 2 كغ",
}


def migrate_english_demo(conn: sqlite3.Connection) -> None:
    """Replace grocery samples with the shoe-group sample, and leave real books alone."""
    flag = conn.execute("SELECT value FROM meta WHERE key = 'demo'").fetchone()
    if flag is None or flag["value"] != "1":
        return
    kind = conn.execute("SELECT value FROM meta WHERE key = 'demo_kind'").fetchone()
    if kind is not None and kind["value"] == "shoes":
        return
    names = {row["name"] for row in conn.execute("SELECT name FROM products")}
    if names and names.isdisjoint(_ENGLISH_DEMO | _GROCERY_ARABIC) and "عدّاء الطريق" in names:
        conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('demo_kind', 'shoes')")
        return
    tables = (
        "stock_transfer_lines",
        "stock_transfers",
        "sale_lines",
        "sales",
        "purchase_lines",
        "purchases",
        "stock_adjustments",
        "expenses",
        "supplier_prices",
        "stock_balances",
        "products",
        "suppliers",
        "stores",
        "meta",
    )
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        for table in tables:
            conn.execute(f"DELETE FROM {table}")
    finally:
        conn.execute("PRAGMA foreign_keys = ON")
    seed_demo(conn)
