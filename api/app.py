from __future__ import annotations

from datetime import date

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from accounting.access import (
    allowed_store_ids,
    assert_store_access,
    authenticate,
    change_password,
    create_role,
    create_user,
    delete_role,
    count_users,
    list_permissions,
    list_roles,
    list_users,
    resolve_store_id,
    update_role,
    update_user,
    visible_stores,
)
from accounting.books import (
    ADJUSTMENT_REASONS,
    EXPENSE_CATEGORIES,
    add_expense,
    adjust_stock,
    count_adjustments,
    count_expenses,
    count_purchases,
    count_sales,
    count_transfers,
    delete_expense,
    get_purchase,
    get_sale,
    list_adjustments,
    list_expenses,
    list_purchases,
    list_sales,
    list_transfers,
    purchase_facets,
    receive_purchase,
    record_sale,
    sale_facets,
    transfer_stock,
)
from accounting.catalog import (
    count_products,
    count_recent_prices,
    count_suppliers,
    create_product,
    create_store,
    create_supplier,
    find_product_by_code,
    get_product,
    list_products,
    list_stores,
    list_suppliers,
    price_matrix,
    recent_prices,
    set_supplier_price,
    update_product,
    update_store,
    update_supplier,
)
from accounting.config import APP_NAME, APP_TAGLINE, CURRENCY_CODE, CURRENCY_SYMBOL
from accounting.database import is_demo
from accounting.errors import LedgerError
from accounting.paging import page_payload, parse_page
from accounting.reports import (
    build_report,
    count_inventory_rows,
    count_product_performance,
    count_supplier_spend,
    inventory_rows,
    inventory_value,
    low_stock,
    month_to_date,
    product_performance,
    profit_and_loss,
    supplier_spend,
)
from api.deps import current_user, get_conn, ledger_error, make_token, require
from api.payload import dump

app = FastAPI(title=APP_NAME, version="1.0")


def _paged(
    page: int = Query(1, ge=1),
    page_size: int | None = Query(default=None, ge=1, le=10000),
    lookup: bool = False,
) -> tuple[int, int, int]:
    return parse_page(page, page_size, lookup=lookup)


def _report_dates(start: str | None, end: str | None) -> tuple[date, date]:
    first, last = month_to_date()
    try:
        start_date = date.fromisoformat(start) if start else first
        end_date = date.fromisoformat(end) if end else last
    except ValueError as exc:
        raise HTTPException(400, "تاريخ غير صالح.") from exc
    if start_date > end_date:
        raise HTTPException(400, "تاريخ البداية يجب أن يكون قبل تاريخ النهاية أو في اليوم نفسه.")
    return start_date, end_date


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LoginBody(BaseModel):
    username: str
    password: str


class PasswordBody(BaseModel):
    current_password: str
    new_password: str


class UserBody(BaseModel):
    username: str | None = None
    display_name: str
    password: str | None = None
    role_ids: list[int]
    store_ids: list[int] | None = None
    active: bool = True


class RoleBody(BaseModel):
    name: str
    description: str = ""
    permissions: list[str] = Field(default_factory=list)


class SupplierBody(BaseModel):
    name: str
    contact_name: str = ""
    phone: str = ""
    email: str = ""
    address: str = ""
    notes: str = ""
    active: bool = True


class ProductBody(BaseModel):
    sku: str
    name: str
    unit: str = "زوج"
    category: str = "أحذية"
    barcode: str = ""
    brand: str = ""
    gender: str = ""
    season: str = ""
    size: str = ""
    color: str = ""
    reorder_level: str | float | int = 0
    selling_price: str | float | int = 0
    active: bool = True


class StoreBody(BaseModel):
    name: str
    code: str
    address: str = ""
    kind: str = "shop"
    active: bool = True


class PriceBody(BaseModel):
    supplier_id: int
    product_id: int
    unit_cost: str | float | int
    effective_from: str


class LineBody(BaseModel):
    product_id: int
    quantity: str | float | int
    unit_cost: str | float | int | None = None
    unit_price: str | float | int | None = None


class PurchaseBody(BaseModel):
    supplier_id: int
    store_id: int | None = None
    purchased_at: str
    reference: str = ""
    notes: str = ""
    lines: list[LineBody]


class SaleBody(BaseModel):
    store_id: int | None = None
    sold_at: str
    customer_name: str = ""
    reference: str = ""
    notes: str = ""
    lines: list[LineBody]


class AdjustBody(BaseModel):
    product_id: int
    store_id: int | None = None
    quantity_change: str | float | int
    adjusted_at: str
    reason: str
    notes: str = ""
    unit_cost: str | float | int | None = None


class TransferLineBody(BaseModel):
    product_id: int
    quantity: str | float | int


class TransferBody(BaseModel):
    from_store_id: int
    to_store_id: int
    transferred_at: str
    reference: str = ""
    notes: str = ""
    lines: list[TransferLineBody]


class ExpenseBody(BaseModel):
    spent_at: str
    category: str
    amount: str | float | int
    notes: str = ""


@app.get("/api/health")
def health():
    return {"ok": True, "app": APP_NAME, "tagline": APP_TAGLINE}


@app.post("/api/auth/login")
def login(body: LoginBody, conn=Depends(get_conn)):
    try:
        user = authenticate(conn, body.username, body.password)
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return dump({"token": make_token(conn, user["id"]), "user": user})


@app.get("/api/auth/me")
def me(user=Depends(current_user)):
    return dump(user)


@app.post("/api/auth/password")
def set_password(body: PasswordBody, user=Depends(current_user), conn=Depends(get_conn)):
    try:
        change_password(conn, user["id"], body.current_password, body.new_password)
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"ok": True}


@app.get("/api/meta")
def meta(user=Depends(current_user)):
    return {
        "app": APP_NAME,
        "tagline": APP_TAGLINE,
        "currency_code": CURRENCY_CODE,
        "currency_symbol": CURRENCY_SYMBOL,
        "adjustment_reasons": list(ADJUSTMENT_REASONS),
        "expense_categories": list(EXPENSE_CATEGORIES),
        "user": dump(user),
    }


@app.get("/api/permissions")
def permissions(user=Depends(require("roles.manage")), conn=Depends(get_conn)):
    return dump(list_permissions(conn))


@app.get("/api/roles")
def roles(user=Depends(require("roles.manage")), conn=Depends(get_conn)):
    return dump(list_roles(conn))


@app.post("/api/roles")
def add_role(body: RoleBody, user=Depends(require("roles.manage")), conn=Depends(get_conn)):
    try:
        role_id = create_role(conn, name=body.name, description=body.description, permissions=body.permissions)
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"id": role_id}


@app.patch("/api/roles/{role_id}")
def edit_role(role_id: int, body: RoleBody, user=Depends(require("roles.manage")), conn=Depends(get_conn)):
    try:
        update_role(conn, role_id, name=body.name, description=body.description, permissions=body.permissions)
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"ok": True}


@app.delete("/api/roles/{role_id}")
def remove_role(role_id: int, user=Depends(require("roles.manage")), conn=Depends(get_conn)):
    try:
        delete_role(conn, role_id)
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"ok": True}


@app.get("/api/users")
def users(
    paging: tuple[int, int, int] = Depends(_paged),
    user=Depends(require("users.manage")),
    conn=Depends(get_conn),
):
    page, size, offset = paging
    return dump(page_payload(list_users(conn, limit=size, offset=offset), count_users(conn), page, size))


@app.post("/api/users")
def add_user(body: UserBody, user=Depends(require("users.manage")), conn=Depends(get_conn)):
    try:
        user_id = create_user(
            conn,
            username=body.username or "",
            display_name=body.display_name,
            password=body.password or "",
            role_ids=body.role_ids,
            store_ids=body.store_ids,
            active=body.active,
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"id": user_id}


@app.patch("/api/users/{user_id}")
def edit_user(user_id: int, body: UserBody, user=Depends(require("users.manage")), conn=Depends(get_conn)):
    try:
        update_user(
            conn,
            user_id,
            username=body.username,
            display_name=body.display_name,
            active=body.active,
            role_ids=body.role_ids,
            store_ids=body.store_ids,
            password=body.password,
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"ok": True}


@app.get("/api/overview")
def overview(user=Depends(require("overview.read")), conn=Depends(get_conn)):
    start, end = month_to_date()
    scope = allowed_store_ids(user)
    pnl = profit_and_loss(conn, start, end)
    return dump(
        {
            "demo": is_demo(conn),
            "inventory_value": inventory_value(conn, store_ids=scope),
            "pnl": pnl,
            "low_stock": low_stock(conn, store_ids=scope),
            "sales": list_sales(conn, limit=6, store_ids=scope),
            "purchases": list_purchases(conn, limit=6, store_ids=scope),
        }
    )


@app.get("/api/scan")
def scan_code(
    code: str,
    store_id: int | None = None,
    user=Depends(current_user),
    conn=Depends(get_conn),
):
    allowed = {"products.read", "sales.write", "purchases.write", "stock.write"}
    if not allowed.intersection(user["permissions"]):
        raise HTTPException(403, "ليست لديك صلاحية لهذا الإجراء.")
    try:
        scoped = resolve_store_id(user, store_id)
        return dump(find_product_by_code(conn, code, scoped))
    except LedgerError as exc:
        raise ledger_error(exc) from exc


@app.get("/api/stores")
def stores(active_only: bool = False, user=Depends(current_user), conn=Depends(get_conn)):
    return dump(visible_stores(conn, user, active_only=active_only))


@app.post("/api/stores")
def add_store(body: StoreBody, user=Depends(require("stores.manage")), conn=Depends(get_conn)):
    try:
        store_id = create_store(conn, name=body.name, code=body.code, address=body.address, kind=body.kind)
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"id": store_id}


@app.patch("/api/stores/{store_id}")
def edit_store(store_id: int, body: StoreBody, user=Depends(require("stores.manage")), conn=Depends(get_conn)):
    try:
        update_store(
            conn,
            store_id,
            name=body.name,
            code=body.code,
            address=body.address,
            kind=body.kind,
            active=body.active,
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"ok": True}


@app.get("/api/products")
def products(
    search: str = "",
    active_only: bool = False,
    store_id: int | None = None,
    paging: tuple[int, int, int] = Depends(_paged),
    user=Depends(require("products.read")),
    conn=Depends(get_conn),
):
    try:
        if store_id is not None:
            assert_store_access(user, store_id)
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    page, size, offset = paging
    items = list_products(
        conn, search=search, active_only=active_only, store_id=store_id, limit=size, offset=offset
    )
    return dump(page_payload(items, count_products(conn, search=search, active_only=active_only), page, size))


@app.post("/api/products")
def add_product(body: ProductBody, user=Depends(require("products.write")), conn=Depends(get_conn)):
    try:
        product_id = create_product(
            conn,
            sku=body.sku,
            name=body.name,
            unit=body.unit,
            category=body.category,
            barcode=body.barcode,
            brand=body.brand,
            gender=body.gender,
            season=body.season,
            size=body.size,
            color=body.color,
            reorder_level=body.reorder_level,
            selling_price=body.selling_price,
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"id": product_id}


@app.patch("/api/products/{product_id}")
def edit_product(product_id: int, body: ProductBody, user=Depends(require("products.write")), conn=Depends(get_conn)):
    try:
        update_product(
            conn,
            product_id,
            sku=body.sku,
            name=body.name,
            unit=body.unit,
            category=body.category,
            barcode=body.barcode,
            brand=body.brand,
            gender=body.gender,
            season=body.season,
            size=body.size,
            color=body.color,
            reorder_level=body.reorder_level,
            selling_price=body.selling_price,
            active=body.active,
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"ok": True}


@app.get("/api/products/{product_id}")
def product_one(product_id: int, user=Depends(require("products.read")), conn=Depends(get_conn)):
    item = get_product(conn, product_id)
    if item is None:
        raise HTTPException(404, "الصنف غير موجود.")
    return dump(item)


@app.get("/api/suppliers")
def suppliers(
    active_only: bool = False,
    paging: tuple[int, int, int] = Depends(_paged),
    user=Depends(require("suppliers.read")),
    conn=Depends(get_conn),
):
    page, size, offset = paging
    items = list_suppliers(conn, active_only=active_only, limit=size, offset=offset)
    return dump(page_payload(items, count_suppliers(conn, active_only=active_only), page, size))


@app.post("/api/suppliers")
def add_supplier(body: SupplierBody, user=Depends(require("suppliers.write")), conn=Depends(get_conn)):
    try:
        supplier_id = create_supplier(
            conn,
            name=body.name,
            contact_name=body.contact_name,
            phone=body.phone,
            email=body.email,
            address=body.address,
            notes=body.notes,
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"id": supplier_id}


@app.patch("/api/suppliers/{supplier_id}")
def edit_supplier(
    supplier_id: int, body: SupplierBody, user=Depends(require("suppliers.write")), conn=Depends(get_conn)
):
    try:
        update_supplier(
            conn,
            supplier_id,
            name=body.name,
            contact_name=body.contact_name,
            phone=body.phone,
            email=body.email,
            address=body.address,
            notes=body.notes,
            active=body.active,
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"ok": True}


@app.get("/api/prices")
def prices(
    part: str = "",
    paging: tuple[int, int, int] = Depends(_paged),
    user=Depends(require("prices.read")),
    conn=Depends(get_conn),
):
    page, size, offset = paging
    if part == "recent":
        return dump(
            page_payload(recent_prices(conn, limit=size, offset=offset), count_recent_prices(conn), page, size)
        )
    matrix = price_matrix(conn, limit=size, offset=offset)
    return dump(
        {
            "suppliers": matrix["suppliers"],
            **page_payload(matrix["rows"], matrix["total"], page, size),
        }
    )


@app.post("/api/prices")
def add_price(body: PriceBody, user=Depends(require("prices.write")), conn=Depends(get_conn)):
    try:
        price_id = set_supplier_price(
            conn,
            supplier_id=body.supplier_id,
            product_id=body.product_id,
            unit_cost=body.unit_cost,
            effective_from=body.effective_from,
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"id": price_id}


@app.get("/api/purchases")
def purchases(
    q: str = "",
    store: str = "",
    supplier: str = "",
    start: str = "",
    end: str = "",
    min_amount: str = "",
    max_amount: str = "",
    min_lines: str = "",
    paging: tuple[int, int, int] = Depends(_paged),
    user=Depends(require("purchases.read")),
    conn=Depends(get_conn),
):
    scope = allowed_store_ids(user)
    page, size, offset = paging
    filters = {
        "store_ids": scope,
        "q": q,
        "store": store,
        "supplier": supplier,
        "start": start,
        "end": end,
        "min_amount": min_amount,
        "max_amount": max_amount,
        "min_lines": min_lines,
    }
    items = list_purchases(conn, limit=size, offset=offset, **filters)
    return dump(
        page_payload(
            items,
            count_purchases(conn, **filters),
            page,
            size,
            facets=purchase_facets(conn, store_ids=scope),
        )
    )


@app.get("/api/purchases/{purchase_id}")
def purchase_one(purchase_id: int, user=Depends(require("purchases.read")), conn=Depends(get_conn)):
    item = get_purchase(conn, purchase_id)
    if item is None:
        raise HTTPException(404, "فاتورة الشراء غير موجودة.")
    try:
        assert_store_access(user, item.get("store_id"))
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return dump(item)


@app.post("/api/purchases")
def add_purchase(body: PurchaseBody, user=Depends(require("purchases.write")), conn=Depends(get_conn)):
    try:
        purchase_id = receive_purchase(
            conn,
            supplier_id=body.supplier_id,
            store_id=resolve_store_id(user, body.store_id),
            purchased_at=body.purchased_at,
            reference=body.reference,
            notes=body.notes,
            lines=[line.model_dump() for line in body.lines],
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"id": purchase_id}


@app.get("/api/sales")
def sales(
    q: str = "",
    store: str = "",
    customer: str = "",
    start: str = "",
    end: str = "",
    min_amount: str = "",
    max_amount: str = "",
    profit: str = "",
    paging: tuple[int, int, int] = Depends(_paged),
    user=Depends(require("sales.read")),
    conn=Depends(get_conn),
):
    scope = allowed_store_ids(user)
    page, size, offset = paging
    filters = {
        "store_ids": scope,
        "q": q,
        "store": store,
        "customer": customer,
        "start": start,
        "end": end,
        "min_amount": min_amount,
        "max_amount": max_amount,
        "profit": profit,
    }
    items = list_sales(conn, limit=size, offset=offset, **filters)
    return dump(
        page_payload(
            items,
            count_sales(conn, **filters),
            page,
            size,
            facets=sale_facets(conn, store_ids=scope),
        )
    )


@app.get("/api/sales/{sale_id}")
def sale_one(sale_id: int, user=Depends(require("sales.read")), conn=Depends(get_conn)):
    item = get_sale(conn, sale_id)
    if item is None:
        raise HTTPException(404, "فاتورة البيع غير موجودة.")
    try:
        assert_store_access(user, item.get("store_id"))
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return dump(item)


@app.post("/api/sales")
def add_sale(body: SaleBody, user=Depends(require("sales.write")), conn=Depends(get_conn)):
    try:
        sale_id = record_sale(
            conn,
            store_id=resolve_store_id(user, body.store_id),
            sold_at=body.sold_at,
            customer_name=body.customer_name,
            reference=body.reference,
            notes=body.notes,
            lines=[line.model_dump() for line in body.lines],
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"id": sale_id}


@app.get("/api/stock")
def stock(
    store_id: int | None = None,
    part: str = "",
    paging: tuple[int, int, int] = Depends(_paged),
    user=Depends(require("stock.read")),
    conn=Depends(get_conn),
):
    scope = allowed_store_ids(user)
    page, size, offset = paging
    if part == "history":
        items = list_adjustments(conn, limit=size, offset=offset, store_ids=scope)
        return dump(page_payload(items, count_adjustments(conn, store_ids=scope), page, size))
    try:
        if store_id is not None:
            assert_store_access(user, store_id)
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    scoped = None if store_id is not None else scope
    items = inventory_rows(conn, store_id, store_ids=scoped, limit=size, offset=offset)
    return dump(page_payload(items, count_inventory_rows(conn, store_id, scoped), page, size))


@app.get("/api/stock/adjustments")
def stock_history(
    paging: tuple[int, int, int] = Depends(_paged),
    user=Depends(require("stock.read")),
    conn=Depends(get_conn),
):
    scope = allowed_store_ids(user)
    page, size, offset = paging
    items = list_adjustments(conn, limit=size, offset=offset, store_ids=scope)
    return dump(page_payload(items, count_adjustments(conn, store_ids=scope), page, size))


@app.post("/api/stock/adjustments")
def add_adjust(body: AdjustBody, user=Depends(require("stock.write")), conn=Depends(get_conn)):
    try:
        adjust_id = adjust_stock(
            conn,
            product_id=body.product_id,
            store_id=resolve_store_id(user, body.store_id),
            quantity_change=body.quantity_change,
            adjusted_at=body.adjusted_at,
            reason=body.reason,
            notes=body.notes,
            unit_cost=body.unit_cost,
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"id": adjust_id}


@app.get("/api/transfers")
def transfers(
    paging: tuple[int, int, int] = Depends(_paged),
    user=Depends(require("stock.read")),
    conn=Depends(get_conn),
):
    scope = allowed_store_ids(user)
    page, size, offset = paging
    items = list_transfers(conn, limit=size, offset=offset, store_ids=scope)
    return dump(page_payload(items, count_transfers(conn, store_ids=scope), page, size))


@app.post("/api/transfers")
def add_transfer(body: TransferBody, user=Depends(require("stock.transfer")), conn=Depends(get_conn)):
    try:
        transfer_id = transfer_stock(
            conn,
            from_store_id=assert_store_access(user, body.from_store_id),
            to_store_id=assert_store_access(user, body.to_store_id),
            transferred_at=body.transferred_at,
            reference=body.reference,
            notes=body.notes,
            lines=[line.model_dump() for line in body.lines],
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"id": transfer_id}


@app.get("/api/expenses")
def expenses(
    paging: tuple[int, int, int] = Depends(_paged),
    user=Depends(require("expenses.read")),
    conn=Depends(get_conn),
):
    page, size, offset = paging
    return dump(page_payload(list_expenses(conn, limit=size, offset=offset), count_expenses(conn), page, size))


@app.post("/api/expenses")
def add_exp(body: ExpenseBody, user=Depends(require("expenses.write")), conn=Depends(get_conn)):
    try:
        expense_id = add_expense(
            conn,
            spent_at=body.spent_at,
            category=body.category,
            amount=body.amount,
            notes=body.notes,
        )
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"id": expense_id}


@app.delete("/api/expenses/{expense_id}")
def remove_exp(expense_id: int, user=Depends(require("expenses.write")), conn=Depends(get_conn)):
    try:
        delete_expense(conn, expense_id)
    except LedgerError as exc:
        raise ledger_error(exc) from exc
    return {"ok": True}


@app.get("/api/reports")
def reports(
    start: str | None = Query(default=None),
    end: str | None = Query(default=None),
    table: str | None = Query(default=None),
    paging: tuple[int, int, int] = Depends(_paged),
    user=Depends(require("reports.read")),
    conn=Depends(get_conn),
):
    start_date, end_date = _report_dates(start, end)
    if not table:
        return dump(build_report(conn, start_date, end_date, include_tables=False))
    page, size, offset = paging
    if table == "products":
        pnl = profit_and_loss(conn, start_date, end_date)
        items = product_performance(
            conn, start_date, end_date, limit=size, offset=offset, revenue_total=pnl["revenue"]
        )
        return dump(page_payload(items, count_product_performance(conn, start_date, end_date), page, size))
    if table == "inventory":
        items = inventory_rows(conn, limit=size, offset=offset)
        return dump(page_payload(items, count_inventory_rows(conn), page, size))
    if table == "suppliers":
        items = supplier_spend(conn, start_date, end_date, limit=size, offset=offset)
        return dump(page_payload(items, count_supplier_spend(conn, start_date, end_date), page, size))
    raise HTTPException(400, "جدول تقرير غير معروف.")
