from datetime import date
from decimal import Decimal

import pytest

from accounting.books import (
    add_expense,
    adjust_stock,
    get_purchase,
    list_sales,
    receive_purchase,
    record_sale,
)
from accounting.catalog import (
    count_products,
    create_product,
    create_store,
    create_supplier,
    get_product,
    list_products,
    price_matrix,
    set_supplier_price,
)
from accounting.database import connect
from accounting.seed import _ENGLISH_DEMO
from accounting.errors import LedgerError
from accounting.reports import low_stock, month_to_date, profit_and_loss, stock_equation
from accounting.seed import seed_demo, seed_extra_suppliers, seed_large_demo


@pytest.fixture
def db():
    connection = connect(":memory:")
    yield connection
    connection.close()


def _shop(db):
    create_store(db, code="S1", name="المحل")
    supplier = create_supplier(db, name="Mill")
    product = create_product(db, sku="RICE", name="Rice", unit="bag", selling_price="10")
    return supplier, product


def test_weighted_average_then_sale(db):
    supplier, rice = _shop(db)
    receive_purchase(
        db,
        supplier_id=supplier,
        purchased_at="2026-12-01",
        lines=[{"product_id": rice, "quantity": "10", "unit_cost": "2.00"}],
    )
    receive_purchase(
        db,
        supplier_id=supplier,
        purchased_at="2026-12-02",
        lines=[{"product_id": rice, "quantity": "10", "unit_cost": "4.00"}],
    )
    record_sale(
        db,
        sold_at="2026-12-03",
        lines=[{"product_id": rice, "quantity": "5", "unit_price": "10"}],
    )
    product = get_product(db, rice)
    assert product["on_hand"] == Decimal("15")
    assert product["stock_value"] == Decimal("45.00")
    assert product["avg_cost"] == Decimal("3.0000")
    sale = list_sales(db)[0]
    assert sale["total_revenue"] == Decimal("50.00")
    assert sale["total_cogs"] == Decimal("15.00")
    assert sale["gross_profit"] == Decimal("35.00")


def test_failed_second_line_does_not_keep_the_first(db):
    supplier, rice = _shop(db)
    oil = create_product(db, sku="OIL", name="Oil", selling_price="3")
    receive_purchase(
        db,
        supplier_id=supplier,
        purchased_at="2026-12-01",
        lines=[{"product_id": rice, "quantity": "4", "unit_cost": "2.00"}],
    )
    with pytest.raises(LedgerError, match="الكمية غير كافية من Oil"):
        record_sale(
            db,
            sold_at="2026-12-02",
            lines=[
                {"product_id": rice, "quantity": "2", "unit_price": "10"},
                {"product_id": oil, "quantity": "1", "unit_price": "3"},
            ],
        )
    assert get_product(db, rice)["on_hand"] == Decimal("4")
    assert list_sales(db) == []


def test_sell_all_clears_rounding_residue(db):
    supplier, rice = _shop(db)
    for cost in ("0.10", "0.10", "0.11"):
        receive_purchase(
            db,
            supplier_id=supplier,
            purchased_at="2026-12-01",
            lines=[{"product_id": rice, "quantity": "1", "unit_cost": cost}],
        )
    for _ in range(3):
        record_sale(
            db,
            sold_at="2026-12-02",
            lines=[{"product_id": rice, "quantity": "1", "unit_price": "1"}],
        )
    product = get_product(db, rice)
    assert product["on_hand"] == Decimal("0")
    assert product["stock_value"] == Decimal("0.00")
    assert sum(sale["total_cogs"] for sale in list_sales(db)) == Decimal("0.31")


def test_adjustment_increases_average_and_write_off_hits_profit(db):
    supplier, rice = _shop(db)
    receive_purchase(
        db,
        supplier_id=supplier,
        purchased_at="2026-12-01",
        lines=[{"product_id": rice, "quantity": "10", "unit_cost": "2.00"}],
    )
    adjust_stock(
        db,
        product_id=rice,
        quantity_change="10",
        adjusted_at="2026-12-02",
        reason="رصيد افتتاحي",
        unit_cost="4.00",
    )
    product = get_product(db, rice)
    assert product["on_hand"] == Decimal("20")
    assert product["stock_value"] == Decimal("60.00")
    record_sale(
        db,
        sold_at="2026-12-03",
        lines=[{"product_id": rice, "quantity": "1", "unit_price": "10"}],
    )
    adjust_stock(
        db,
        product_id=rice,
        quantity_change="-1",
        adjusted_at="2026-12-04",
        reason="بضاعة تالفة",
    )
    add_expense(db, spent_at="2026-12-04", category="إيجار", amount="5")
    pnl = profit_and_loss(db, date(2026, 12, 1), date(2026, 12, 31))
    assert pnl["revenue"] == Decimal("10.00")
    assert pnl["cogs"] == Decimal("3.00")
    assert pnl["write_offs"] == Decimal("3.00")
    assert pnl["expense_total"] == Decimal("5.00")
    assert pnl["net_profit"] == Decimal("-1.00")
    assert stock_equation(db)["balanced"] is True


def test_duplicate_sku_and_price_must_be_positive(db):
    _shop(db)
    with pytest.raises(LedgerError, match="مستخدم من قبل"):
        create_product(db, sku="rice", name="Other rice")
    supplier = create_supplier(db, name="Other")
    product = get_product(db, 1)
    with pytest.raises(LedgerError, match="أكبر من صفر"):
        set_supplier_price(
            db,
            supplier_id=supplier,
            product_id=product["id"],
            unit_cost="0",
            effective_from="2026-12-01",
        )


def test_purchase_updates_the_price_book(db):
    supplier, rice = _shop(db)
    other = create_supplier(db, name="Other Mill")
    set_supplier_price(
        db,
        supplier_id=other,
        product_id=rice,
        unit_cost="2.50",
        effective_from="2026-12-01",
    )
    receive_purchase(
        db,
        supplier_id=supplier,
        purchased_at="2026-12-02",
        reference="TICKET-9",
        lines=[{"product_id": rice, "quantity": "3", "unit_cost": "2.10"}],
    )
    purchase = get_purchase(db, 1)
    assert purchase["reference"] == "TICKET-9"
    matrix = price_matrix(db)
    row = matrix["rows"][0]
    costs = {matrix["suppliers"][index]["name"]: cell for index, cell in enumerate(row["cells"])}
    assert costs["Mill"]["cost"] == Decimal("2.10")
    assert costs["Other Mill"]["cost"] == Decimal("2.50")
    assert costs["Mill"]["cheapest"] is True
    assert costs["Other Mill"]["cheapest"] is False


def test_english_sample_is_replaced_with_arabic(tmp_path):
    path = tmp_path / "old.db"
    conn = connect(path, seed=False)
    for index, name in enumerate(sorted(_ENGLISH_DEMO)):
        conn.execute(
            "INSERT INTO products (sku, name, unit, created_at) VALUES (?, ?, 'pcs', '2026-12-01 00:00:00')",
            (f"OLD-{index}", name),
        )
    conn.execute("INSERT INTO meta (key, value) VALUES ('demo', '1')")
    conn.close()
    conn = connect(path, seed=True)
    names = {row["name"] for row in conn.execute("SELECT name FROM products")}
    conn.close()
    assert "عدّاء الطريق" in names
    assert "Rice 5kg" not in names


def test_sample_shop_balances_and_low_stock(db):
    today = date(2026, 12, 17)
    seed_demo(db, today)
    start, end = month_to_date(today)
    pnl = profit_and_loss(db, start, end)
    equation = stock_equation(db)
    assert pnl["revenue"] == Decimal("226.00")
    assert pnl["cogs"] == Decimal("136.00")
    assert pnl["gross_profit"] == Decimal("90.00")
    assert pnl["write_offs"] == Decimal("28.00")
    assert pnl["expense_total"] == Decimal("70.00")
    assert pnl["net_profit"] == Decimal("-8.00")
    assert pnl["purchases"] == Decimal("1664.00")
    assert equation["balanced"] is True
    assert equation["inventory"] == Decimal("1500.00")
    on_hand = {product["sku"]: product["on_hand"] for product in list_products(db)}
    assert on_hand["RUN-40"] == Decimal("17")
    assert on_hand["RUN-42"] == Decimal("19")
    assert on_hand["HEEL-38"] == Decimal("11")
    assert on_hand["KID-32"] == Decimal("14")
    lows = {product["sku"] for product in low_stock(db)}
    assert lows == {"KID-32", "HEEL-38", "RUN-42"}
    matrix = price_matrix(db)
    names = [supplier["name"] for supplier in matrix["suppliers"]]
    runner = next(row for row in matrix["rows"] if row["sku"] == "RUN-40")
    fajr = names.index("شركة الفجر للأحذية")
    assert runner["cells"][fajr]["cost"] == Decimal("28.00")
    assert runner["cells"][fajr]["cheapest"] is True


def test_large_demo_fills_reports_and_stays_balanced(db):
    today = date(2026, 12, 27)
    seed_demo(db, today)
    seed_large_demo(db, today)
    seed_extra_suppliers(db, today)
    product_count = db.execute("SELECT COUNT(*) AS n FROM products").fetchone()["n"]
    sale_count = db.execute("SELECT COUNT(*) AS n FROM sales").fetchone()["n"]
    expense_count = db.execute("SELECT COUNT(*) AS n FROM expenses").fetchone()["n"]
    store_count = db.execute("SELECT COUNT(*) AS n FROM stores").fetchone()["n"]
    supplier_count = db.execute("SELECT COUNT(*) AS n FROM suppliers").fetchone()["n"]
    assert product_count >= 50
    assert count_products(db) == product_count
    first_page = list_products(db, limit=10, offset=0)
    second_page = list_products(db, limit=10, offset=10)
    assert len(first_page) == 10
    assert [row["id"] for row in first_page] != [row["id"] for row in second_page]
    assert sale_count >= 40
    assert expense_count >= 10
    assert store_count >= 5
    assert supplier_count >= 10
    assert stock_equation(db)["balanced"] is True
    start, end = month_to_date(today)
    pnl = profit_and_loss(db, start, end)
    assert pnl["revenue"] > Decimal("1000")
    assert pnl["sale_count"] == sale_count
