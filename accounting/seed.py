"""Sample shoe-group activity so the reports are not empty on first launch."""

from __future__ import annotations

import sqlite3
from datetime import date
from random import Random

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


def _meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return None if row is None else str(row["value"])


def _store(conn: sqlite3.Connection, *, code: str, name: str, kind: str, address: str) -> int:
    row = conn.execute("SELECT id FROM stores WHERE code = ?", (code,)).fetchone()
    if row:
        return int(row["id"])
    return create_store(conn, code=code, name=name, kind=kind, address=address)


def _supplier(
    conn: sqlite3.Connection,
    *,
    name: str,
    contact_name: str,
    phone: str,
    email: str,
    address: str,
) -> int:
    row = conn.execute("SELECT id FROM suppliers WHERE name = ?", (name,)).fetchone()
    if row:
        return int(row["id"])
    return create_supplier(
        conn,
        name=name,
        contact_name=contact_name,
        phone=phone,
        email=email,
        address=address,
    )


def _product(
    conn: sqlite3.Connection,
    *,
    sku: str,
    name: str,
    brand: str,
    gender: str,
    season: str,
    color: str,
    size: str,
    price: str,
    reorder: str,
) -> int:
    row = conn.execute("SELECT id FROM products WHERE sku = ?", (sku,)).fetchone()
    if row:
        return int(row["id"])
    return create_product(
        conn,
        sku=sku,
        name=name,
        unit="زوج",
        category="أحذية",
        brand=brand,
        gender=gender,
        season=season,
        color=color,
        size=size,
        selling_price=price,
        reorder_level=reorder,
        barcode=sku,
    )


def seed_large_demo(conn: sqlite3.Connection, today: date | None = None) -> None:
    """Extra volume for reports: many SKUs, invoices, expenses, and branches."""
    if _meta(conn, "demo") != "1" or _meta(conn, "demo_volume") == "large":
        return
    today = today or date.today()
    rng = Random(47)

    warehouse = _store(conn, code="WH", name="المستودع", kind="warehouse", address="المنطقة الصناعية")
    mazeh = _store(conn, code="MZ", name="فرع المزة", kind="shop", address="شارع المزة")
    hamra = _store(conn, code="HM", name="فرع الحمراء", kind="shop", address="الحمراء")
    qasaa = _store(conn, code="QS", name="فرع القصاع", kind="shop", address="القصاع")
    maliki = _store(conn, code="ML", name="فرع المالكي", kind="shop", address="المالكي")
    shops = [mazeh, hamra, qasaa, maliki]

    fajr = _supplier(
        conn,
        name="شركة الفجر للأحذية",
        contact_name="رامي الفجر",
        phone="555-0201",
        email="orders@fajr-shoes.example",
        address="مستودع الجملة، المنطقة الحرة",
    )
    atlas = _supplier(
        conn,
        name="توزيع أطلس",
        contact_name="لينا أطلس",
        phone="555-0208",
        email="sales@atlas-dist.example",
        address="طريق المطار",
    )
    noor = _supplier(
        conn,
        name="مصنع النور",
        contact_name="هدى النور",
        phone="555-0314",
        email="factory@alnoor.example",
        address="عدرا الصناعية",
    )
    sham = _supplier(
        conn,
        name="تجارة الشام",
        contact_name="سامر الشام",
        phone="555-0440",
        email="trade@sham.example",
        address="الحريقة",
    )
    extra = [_supplier(conn, **spec) for spec in _EXTRA_SUPPLIERS]
    suppliers = [fajr, atlas, noor, sham, *extra]

    color_code = {
        "أسود": "BK",
        "أبيض": "WH",
        "أحمر": "RD",
        "أزرق": "BL",
        "بني": "BR",
        "بيج": "BG",
        "ذهبي": "GD",
        "رمادي": "GY",
        "وردي": "PK",
        "كحلي": "NV",
    }
    styles = [
        ("RUNX", "عدّاء الطريق", "أديداس", "رجالي", "طوال السنة", ["40", "41", "42", "43", "44"], ["أسود", "أبيض"], "48.00", "30.00", "6"),
        ("HELX", "كعب المساء", "إيلينا", "نسائي", "سهرة", ["36", "37", "38", "39"], ["أسود", "أحمر"], "62.00", "36.00", "4"),
        ("KIDX", "سنيكر أطفال", "سكيتشرز", "أطفال", "طوال السنة", ["28", "30", "32", "34"], ["أبيض", "أزرق"], "22.00", "12.00", "8"),
        ("OFC", "حذاء رسمي", "كلاسيكو", "رجالي", "طوال السنة", ["40", "42", "44"], ["أسود", "بني"], "75.00", "44.00", "3"),
        ("SND", "صندل صيفي", "واحة", "نسائي", "صيفي", ["37", "38", "39", "40"], ["بيج", "ذهبي"], "28.00", "15.00", "5"),
        ("BOT", "بوت شتوي", "نورث", "رجالي", "شتوي", ["41", "42", "43"], ["أسود", "رمادي"], "90.00", "55.00", "3"),
        ("SPN", "رياضي نسائي", "نايكي", "نسائي", "طوال السنة", ["37", "38", "39"], ["وردي", "أبيض"], "52.00", "31.00", "5"),
        ("SLP", "حذاء منزلي", "راحة", "للجنسين", "طوال السنة", ["38", "40", "42"], ["رمادي", "كحلي"], "16.00", "7.50", "10"),
        ("TRL", "حذاء مشي جبلي", "كولمبيا", "رجالي", "طوال السنة", ["41", "42", "43", "44"], ["رمادي", "أسود"], "68.00", "41.00", "4"),
        ("BLR", "باليرينا", "إيلينا", "نسائي", "طوال السنة", ["36", "37", "38"], ["أسود", "وردي"], "34.00", "18.00", "6"),
    ]

    catalog: list[dict] = []
    for prefix, name, brand, gender, season, sizes, colors, price, cost, reorder in styles:
        for size in sizes:
            for color in colors:
                sku = f"{prefix}{size}{color_code[color]}"
                product_id = _product(
                    conn,
                    sku=sku,
                    name=name,
                    brand=brand,
                    gender=gender,
                    season=season,
                    color=color,
                    size=size,
                    price=price,
                    reorder=reorder,
                )
                catalog.append(
                    {
                        "id": product_id,
                        "sku": sku,
                        "price": price,
                        "cost": cost,
                    }
                )

    day1 = _on(today, 1)
    for item in catalog:
        set_supplier_price(
            conn,
            supplier_id=suppliers[sum(ord(ch) for ch in item["sku"]) % len(suppliers)],
            product_id=item["id"],
            unit_cost=item["cost"],
            effective_from=day1,
        )

    for index in range(0, len(catalog), 12):
        chunk = catalog[index : index + 12]
        supplier_id = suppliers[index % len(suppliers)]
        receive_purchase(
            conn,
            supplier_id=supplier_id,
            store_id=warehouse,
            purchased_at=_on(today, 1 if index < 24 else 4),
            reference=f"DEMO-P{index // 12 + 1}",
            lines=[
                {"product_id": item["id"], "quantity": "36", "unit_cost": item["cost"]}
                for item in chunk
            ],
        )

    shop_stock: dict[tuple[int, int], int] = {}
    for shop_index, shop_id in enumerate(shops):
        qty = 8 - shop_index
        if qty < 5:
            qty = 5
        receive_day = _on(today, 2)
        for index in range(0, len(catalog), 16):
            chunk = catalog[index : index + 16]
            transfer_stock(
                conn,
                from_store_id=warehouse,
                to_store_id=shop_id,
                transferred_at=receive_day,
                lines=[{"product_id": item["id"], "quantity": str(qty)} for item in chunk],
            )
            for item in chunk:
                shop_stock[(shop_id, item["id"])] = shop_stock.get((shop_id, item["id"]), 0) + qty

    customers = [
        "زبون عابر",
        "نادية صالح",
        "أحمد الحلبي",
        "ليلى درويش",
        "فادي عيسى",
        "رنا الخطيب",
        "ماهر حداد",
        "سلمى عبود",
        "كمال نصر",
        "هدى منصور",
        "يوسف بركات",
        "دانا شريف",
        "طلال حمدان",
        "ميساء قاسم",
        "علاء دياب",
    ]
    last_day = max(3, today.day)
    for day in range(3, last_day + 1):
        for shop_id in shops:
            tickets = 2 if day % 3 else 3
            for _ in range(tickets):
                available = [item for item in catalog if shop_stock.get((shop_id, item["id"]), 0) >= 1]
                if not available:
                    continue
                picks = rng.sample(available, k=min(rng.randint(1, 3), len(available)))
                lines = []
                for item in picks:
                    qty = 1 if shop_stock[(shop_id, item["id"])] == 1 else rng.choice([1, 1, 2])
                    shop_stock[(shop_id, item["id"])] -= qty
                    lines.append(
                        {
                            "product_id": item["id"],
                            "quantity": str(qty),
                            "unit_price": item["price"],
                        }
                    )
                record_sale(
                    conn,
                    store_id=shop_id,
                    sold_at=_on(today, day),
                    customer_name=rng.choice(customers),
                    lines=lines,
                )

    expenses = [
        (1, "إيجار", "420"),
        (2, "خدمات", "85"),
        (5, "أجور", "960"),
        (7, "نقل", "64"),
        (8, "أخرى", "150"),
        (11, "مستلزمات", "73"),
        (14, "مستلزمات", "41"),
        (16, "خدمات", "28"),
        (19, "أخرى", "35"),
        (22, "نقل", "58"),
        (24, "أخرى", "90"),
        (26, "خدمات", "79"),
    ]
    for day, category, amount in expenses:
        if day <= today.day:
            add_expense(conn, spent_at=_on(today, day), category=category, amount=amount)

    damaged = catalog[0]
    if shop_stock.get((mazeh, damaged["id"]), 0) > 0:
        adjust_stock(
            conn,
            store_id=mazeh,
            product_id=damaged["id"],
            quantity_change="-1",
            adjusted_at=_on(today, min(9, today.day)),
            reason="بضاعة تالفة",
        )
    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('demo_volume', 'large')")
    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('demo_suppliers', 'many')")


_EXTRA_SUPPLIERS = (
    {
        "name": "وكالة الرياض",
        "contact_name": "نوف الرياض",
        "phone": "555-0512",
        "email": "riyadh@agency.example",
        "address": "الرياض",
    },
    {
        "name": "جلود حلب",
        "contact_name": "عبدو حلب",
        "phone": "555-0618",
        "email": "leather@aleppo.example",
        "address": "حلب الجديدة",
    },
    {
        "name": "استيراد المتوسط",
        "contact_name": "كرم بحري",
        "phone": "555-0703",
        "email": "import@med.example",
        "address": "اللاذقية",
    },
    {
        "name": "بيت الرياضة",
        "contact_name": "باسم فوزي",
        "phone": "555-0811",
        "email": "sport@house.example",
        "address": "المزة فيلات",
    },
    {
        "name": "مصنع الشرق",
        "contact_name": "غادة شرق",
        "phone": "555-0922",
        "email": "east@factory.example",
        "address": "حسياء الصناعية",
    },
    {
        "name": "توزيع لبنان",
        "contact_name": "زياد بيروت",
        "phone": "555-1044",
        "email": "lebanon@dist.example",
        "address": "بيروت",
    },
    {
        "name": "أحذية اليرموك",
        "contact_name": "وائل اليرموك",
        "phone": "555-1155",
        "email": "yarmouk@shoes.example",
        "address": "اليرموك",
    },
    {
        "name": "تجارة دبي",
        "contact_name": "منال دبي",
        "phone": "555-1260",
        "email": "dubai@trade.example",
        "address": "دبي",
    },
)


def seed_extra_suppliers(conn: sqlite3.Connection, today: date | None = None) -> None:
    """Give an already-large demo more vendors with real purchase invoices."""
    if _meta(conn, "demo") != "1" or _meta(conn, "demo_suppliers") == "many":
        return
    today = today or date.today()
    warehouse_row = conn.execute(
        "SELECT id FROM stores WHERE kind = 'warehouse' ORDER BY id LIMIT 1"
    ).fetchone()
    if warehouse_row is None:
        warehouse_row = conn.execute("SELECT id FROM stores ORDER BY id LIMIT 1").fetchone()
    if warehouse_row is None:
        return
    warehouse = int(warehouse_row["id"])
    products = list(conn.execute("SELECT id, sku FROM products WHERE active = 1 ORDER BY id"))
    if not products:
        return
    suppliers = [_supplier(conn, **spec) for spec in _EXTRA_SUPPLIERS]
    day = _on(today, min(12, today.day))
    for index, supplier_id in enumerate(suppliers):
        slice_rows = products[index :: len(suppliers)][:8]
        if not slice_rows:
            continue
        for row in slice_rows:
            set_supplier_price(
                conn,
                supplier_id=supplier_id,
                product_id=int(row["id"]),
                unit_cost="24.00",
                effective_from=day,
            )
        receive_purchase(
            conn,
            supplier_id=supplier_id,
            store_id=warehouse,
            purchased_at=day,
            reference=f"DEMO-V{index + 1}",
            lines=[
                {"product_id": int(row["id"]), "quantity": "10", "unit_cost": "24.00"}
                for row in slice_rows
            ],
        )
    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('demo_suppliers', 'many')")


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
