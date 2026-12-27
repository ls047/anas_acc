"""The nine screens of the shop window."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QSizePolicy,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from accounting.books import (
    delete_expense,
    get_purchase,
    get_sale,
    list_adjustments,
    list_expenses,
    list_purchases,
    list_sales,
    list_transfers,
)
from accounting.catalog import (
    get_product,
    get_supplier,
    list_products,
    list_stores,
    list_suppliers,
    price_matrix,
    recent_prices,
)
from accounting.database import is_demo
from accounting.errors import LedgerError
from accounting.reports import (
    build_report,
    inventory_rows,
    inventory_value,
    low_stock,
    month_to_date,
    profit_and_loss,
)
from desktop.common import (
    Card,
    StatCard,
    arabic_date,
    button_row,
    configure_table,
    confirm,
    cost,
    fill_table,
    money,
    page_title,
    pct,
    qty,
    selected_id,
    tell,
    STATUS,
)
from desktop.dialogs import (
    AdjustDialog,
    DocumentDialog,
    ExpenseDialog,
    PriceDialog,
    ProductDialog,
    StoreDialog,
    SupplierDialog,
    TransferDialog,
    _date_edit,
)


def _table(headers: list[str], numbers=(), stretch: int = 0) -> QTableWidget:
    table = QTableWidget()
    configure_table(table, headers, numbers=numbers, stretch=stretch)
    return table


def _detail(parent, title: str, subtitle: str, headers: list[str], rows: list[dict], numbers=()) -> None:
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.resize(760, 420)
    dialog.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    layout = QVBoxLayout(dialog)
    heading = QLabel(subtitle)
    heading.setWordWrap(True)
    layout.addWidget(heading)
    table = _table(headers, numbers=numbers)
    fill_table(table, rows)
    layout.addWidget(table)
    close = QPushButton("إغلاق")
    close.clicked.connect(dialog.accept)
    layout.addWidget(button_row(close))
    dialog.exec()


class OverviewPage(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        layout = QVBoxLayout(self)
        layout.addWidget(page_title("نظرة عامة", "يُحسب المخزون بمتوسط التكلفة. يُحتسب الربح عند البيع، لا عند الشراء."))
        self.banner = QLabel(
            "هذه بيانات تجريبية حتى تظهر التقارير. مسار الملف في الشريط السفلي، ويمكن تحديده ونسخه. احذف الملف وأعد التشغيل قبل إدخال قيود حقيقية."
        )
        self.banner.setObjectName("banner")
        self.banner.setWordWrap(True)
        self.banner.setMinimumHeight(64)
        self.banner.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        layout.addWidget(self.banner)
        cards = QHBoxLayout()
        self.inventory = StatCard("قيمة المخزون")
        self.sales = StatCard("المبيعات")
        self.gross = StatCard("مجمل الربح")
        self.net = StatCard("صافي الربح")
        for card in (self.inventory, self.sales, self.gross, self.net):
            cards.addWidget(card)
        layout.addLayout(cards)
        split = QHBoxLayout()
        low_card = Card("مخزون منخفض")
        self.low_table = _table(["الفرع", "الاسم", "الرمز", "الكمية", "الوحدة", "حد الطلب"], numbers=(3, 5))
        low_card.body.addWidget(self.low_table)
        sales_card = Card("آخر المبيعات")
        self.sales_table = _table(["المرجع", "التاريخ", "الزبون", "الربح"], numbers=(3,), stretch=2)
        sales_card.body.addWidget(self.sales_table)
        split.addWidget(low_card)
        split.addWidget(sales_card)
        layout.addLayout(split)
        purchase_card = Card("آخر المشتريات")
        self.purchase_table = _table(["المرجع", "التاريخ", "المورد", "التكلفة"], numbers=(3,), stretch=2)
        purchase_card.body.addWidget(self.purchase_table)
        layout.addWidget(purchase_card)
        layout.addStretch(1)

    def refresh(self) -> None:
        start, end = month_to_date()
        pnl = profit_and_loss(self.conn, start, end)
        self.banner.setVisible(is_demo(self.conn))
        self.inventory.set_values(money(inventory_value(self.conn)), "على الرف الآن")
        self.sales.set_values(money(pnl["revenue"]), f"{pnl['sale_count']} فاتورة هذا الشهر")
        self.gross.set_values(money(pnl["gross_profit"]), f"هامش {pct(pnl['gross_margin'])}")
        self.net.set_values(money(pnl["net_profit"]), "بعد التالف والمصروفات", negative=pnl["net_profit"] < 0)
        fill_table(
            self.low_table,
            [
                {
                    "values": [
                        item.get("store_name") or "—",
                        item["name"],
                        item["sku"],
                        qty(item["on_hand"]),
                        item["unit"],
                        qty(item["reorder_level"]),
                    ]
                }
                for item in low_stock(self.conn)
            ],
        )
        fill_table(
            self.sales_table,
            [
                {
                    "values": [
                        sale["reference"],
                        arabic_date(sale["sold_at"]),
                        sale["customer_name"],
                        money(sale["gross_profit"]),
                    ],
                }
                for sale in list_sales(self.conn, limit=6)
            ],
        )
        fill_table(
            self.purchase_table,
            [
                {
                    "values": [
                        row["reference"],
                        arabic_date(row["purchased_at"]),
                        row["supplier_name"],
                        money(row["total_cost"]),
                    ],
                }
                for row in list_purchases(self.conn, limit=6)
            ],
        )


class ProductsPage(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        layout = QVBoxLayout(self)
        layout.addWidget(page_title("الأصناف", "سعر البيع هو الافتراضي في الفاتورة. تكلفة الرف تأتي من المشتريات."))
        self.search = QLineEdit()
        self.search.setPlaceholderText("ابحث بالاسم أو الرمز أو الفئة")
        add = QPushButton("صنف جديد")
        add.setObjectName("primary")
        add.clicked.connect(self._add)
        edit = QPushButton("تعديل")
        edit.clicked.connect(self._edit)
        layout.addWidget(self.search)
        layout.addWidget(button_row(edit, add))
        self.table = _table(
            ["الاسم", "الماركة", "اللون", "المقاس", "الرمز", "الوحدة", "الكمية", "متوسط التكلفة", "قيمة المخزون", "سعر البيع", "الحالة"],
            numbers=(6, 7, 8, 9),
        )
        self.table.cellDoubleClicked.connect(lambda *_: self._edit())
        self.search.textChanged.connect(self.refresh)
        layout.addWidget(self.table)
        layout.addStretch(1)

    def refresh(self) -> None:
        rows = []
        for product in list_products(self.conn, search=self.search.text()):
            rows.append(
                {
                    "id": product["id"],
                    "values": [
                        product.get("label") or product["name"],
                        product.get("brand") or "—",
                        product.get("color") or "—",
                        product.get("size") or "—",
                        product["sku"],
                        product["unit"],
                        qty(product["on_hand"]),
                        cost(product["avg_cost"]),
                        money(product["stock_value"]),
                        money(product["selling_price"]),
                        STATUS[product["status"]],
                    ],
                }
            )
        fill_table(self.table, rows)

    def _add(self) -> None:
        if ProductDialog(self, self.conn).exec():
            self.refresh()

    def _edit(self) -> None:
        product_id = selected_id(self.table)
        if product_id is None:
            tell(self, "اختر صنفًا من الجدول.")
            return
        product = get_product(self.conn, product_id)
        if product and ProductDialog(self, self.conn, product).exec():
            self.refresh()


class SuppliersPage(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        layout = QVBoxLayout(self)
        layout.addWidget(page_title("الموردون", "أسعارهم في قائمة الأسعار، وتكلفة المخزون تُقفل عند استلام البضاعة."))
        add = QPushButton("مورد جديد")
        add.setObjectName("primary")
        add.clicked.connect(self._add)
        edit = QPushButton("تعديل")
        edit.clicked.connect(self._edit)
        layout.addWidget(button_row(edit, add))
        self.table = _table(["المورد", "جهة الاتصال", "الهاتف", "البريد", "الحالة"])
        self.table.cellDoubleClicked.connect(lambda *_: self._edit())
        layout.addWidget(self.table)
        layout.addStretch(1)

    def refresh(self) -> None:
        fill_table(
            self.table,
            [
                {
                    "id": supplier["id"],
                    "values": [
                        supplier["name"],
                        supplier["contact_name"] or "—",
                        supplier["phone"] or "—",
                        supplier["email"] or "—",
                        "نشط" if supplier["active"] else "متوقف",
                    ],
                }
                for supplier in list_suppliers(self.conn)
            ],
        )

    def _add(self) -> None:
        if SupplierDialog(self, self.conn).exec():
            self.refresh()

    def _edit(self) -> None:
        supplier_id = selected_id(self.table)
        if supplier_id is None:
            tell(self, "اختر موردًا من الجدول.")
            return
        supplier = get_supplier(self.conn, supplier_id)
        if supplier and SupplierDialog(self, self.conn, supplier).exec():
            self.refresh()


class PricesPage(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        layout = QVBoxLayout(self)
        layout.addWidget(
            page_title(
                "قائمة الأسعار",
                "هذه عروض الموردين. الخانة المميزة هي الأقل عندما يسعّر أكثر من مورد الصنف نفسه. تكلفة المخزون تتغير عند الشراء فقط.",
            )
        )
        add = QPushButton("تسجيل سعر")
        add.setObjectName("primary")
        add.clicked.connect(self._add)
        layout.addWidget(button_row(add))
        self.matrix = _table(["الصنف"])
        layout.addWidget(self.matrix, 1)
        history = Card("آخر التغييرات")
        self.history = _table(["التاريخ", "المورد", "الصنف", "التكلفة"], numbers=(3,), stretch=2)
        history.body.addWidget(self.history)
        layout.addWidget(history)
        layout.addStretch(1)

    def refresh(self) -> None:
        matrix = price_matrix(self.conn)
        headers = ["الصنف"] + [supplier["name"] for supplier in matrix["suppliers"]]
        configure_table(
            self.matrix,
            headers or ["الصنف"],
            numbers=tuple(range(1, len(headers))),
        )
        rows = []
        for row in matrix["rows"]:
            values = [row.get("label") or row["name"]]
            for cell in row["cells"]:
                if cell["cost"] is None:
                    values.append("—")
                elif cell["cheapest"]:
                    values.append({"text": f"{cost(cell['cost'])}  الأقل", "mark": "good"})
                else:
                    values.append(cost(cell["cost"]))
            rows.append({"values": values})
        fill_table(self.matrix, rows)
        fill_table(
            self.history,
            [
                {
                    "values": [
                        arabic_date(row["effective_from"]),
                        row["supplier_name"],
                        row["product_name"],
                        cost(row["unit_cost"]),
                    ]
                }
                for row in recent_prices(self.conn)
            ],
        )

    def _add(self) -> None:
        if not list_suppliers(self.conn, active_only=True) or not list_products(self.conn, active_only=True):
            tell(self, "أضف موردًا وصنفًا قبل تسجيل السعر.")
            return
        if PriceDialog(self, self.conn).exec():
            self.refresh()


class PurchasesPage(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        layout = QVBoxLayout(self)
        layout.addWidget(page_title("المشتريات", "الشراء يضيف الكمية والتكلفة إلى المخزون. لا يُعد مصروفًا إلا عندما تُباع البضاعة."))
        add = QPushButton("استلام بضاعة")
        add.setObjectName("primary")
        add.clicked.connect(self._add)
        layout.addWidget(button_row(add))
        self.table = _table(["المرجع", "التاريخ", "الفرع", "المورد", "عدد الأسطر", "إجمالي التكلفة"], numbers=(4, 5), stretch=2)
        self.table.cellDoubleClicked.connect(self._open)
        layout.addWidget(self.table)
        layout.addStretch(1)

    def refresh(self) -> None:
        fill_table(
            self.table,
            [
                {
                    "id": row["id"],
                    "values": [
                        row["reference"],
                        arabic_date(row["purchased_at"]),
                        row.get("store_name") or "—",
                        row["supplier_name"],
                        str(row["line_count"]),
                        money(row["total_cost"]),
                    ],
                }
                for row in list_purchases(self.conn)
            ],
        )

    def _add(self) -> None:
        if not list_suppliers(self.conn, active_only=True):
            tell(self, "أضف موردًا قبل استلام البضاعة.")
            return
        if not list_products(self.conn, active_only=True):
            tell(self, "أضف صنفًا قبل استلام البضاعة.")
            return
        if DocumentDialog(self, self.conn, "purchase").exec():
            self.refresh()

    def _open(self) -> None:
        purchase_id = selected_id(self.table)
        if purchase_id is None:
            return
        purchase = get_purchase(self.conn, purchase_id)
        if purchase is None:
            return
        _detail(
            self,
            purchase["reference"],
            f"{purchase['supplier_name']} · {arabic_date(purchase['purchased_at'])}",
            ["الاسم", "الرمز", "الكمية", "الوحدة", "تكلفة الوحدة", "الإجمالي"],
            [
                {
                    "values": [
                        line["name"],
                        line["sku"],
                        qty(line["quantity"]),
                        line["unit"],
                        cost(line["unit_cost"]),
                        money(line["line_total"]),
                    ]
                }
                for line in purchase["lines"]
            ],
            numbers=(2, 4, 5),
        )


class SalesPage(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        layout = QVBoxLayout(self)
        layout.addWidget(page_title("المبيعات", "كل فاتورة تحفظ الإيراد والتكلفة التي خرجت من الرف، فيبقى هامشها مع السند."))
        add = QPushButton("تسجيل بيع")
        add.setObjectName("primary")
        add.clicked.connect(self._add)
        layout.addWidget(button_row(add))
        self.table = _table(
            ["المرجع", "التاريخ", "الفرع", "الزبون", "الإيراد", "التكلفة", "الربح"],
            numbers=(3, 4, 5),
            stretch=2,
        )
        self.table.cellDoubleClicked.connect(self._open)
        layout.addWidget(self.table)
        layout.addStretch(1)

    def refresh(self) -> None:
        fill_table(
            self.table,
            [
                {
                    "id": row["id"],
                    "values": [
                        row["reference"],
                        arabic_date(row["sold_at"]),
                        row.get("store_name") or "—",
                        row["customer_name"],
                        money(row["total_revenue"]),
                        money(row["total_cogs"]),
                        money(row["gross_profit"]),
                    ],
                }
                for row in list_sales(self.conn)
            ],
        )

    def _add(self) -> None:
        if not list_products(self.conn, active_only=True):
            tell(self, "أضف صنفًا واستلم مخزونًا قبل البيع.")
            return
        if DocumentDialog(self, self.conn, "sale").exec():
            self.refresh()

    def _open(self) -> None:
        sale_id = selected_id(self.table)
        if sale_id is None:
            return
        sale = get_sale(self.conn, sale_id)
        if sale is None:
            return
        _detail(
            self,
            sale["reference"],
            f"{sale['customer_name']} · {arabic_date(sale['sold_at'])}",
            ["الاسم", "الرمز", "الكمية", "الوحدة", "سعر البيع", "تكلفة الوحدة", "الإيراد", "الربح"],
            [
                {
                    "values": [
                        line["name"],
                        line["sku"],
                        qty(line["quantity"]),
                        line["unit"],
                        money(line["unit_price"]),
                        cost(line["unit_cost"]),
                        money(line["line_revenue"]),
                        money(line["gross_profit"]),
                    ]
                }
                for line in sale["lines"]
            ],
            numbers=(2, 4, 5, 6, 7),
        )


class StockPage(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        layout = QVBoxLayout(self)
        layout.addWidget(
            page_title(
                "المخزون",
                "استخدم التسوية للتالف أو الجرد أو المرتجع أو الرصيد الافتتاحي. الكمية الموجبة تضيف، والسالبة تنقص.",
            )
        )
        add = QPushButton("تسوية")
        add.setObjectName("primary")
        add.clicked.connect(self._add)
        transfer = QPushButton("تحويل")
        transfer.clicked.connect(self._transfer)
        layout.addWidget(button_row(transfer, add))
        history = Card("آخر التسويات")
        self.history = _table(
            ["التاريخ", "الصنف", "السبب", "الكمية", "الوحدة", "تغير القيمة"],
            numbers=(3, 5),
            stretch=2,
        )
        history.body.addWidget(self.history)
        layout.addWidget(history)
        self.table = _table(
            ["الفرع", "الاسم", "الرمز", "الكمية", "الوحدة", "حد الطلب", "متوسط التكلفة", "قيمة المخزون"],
            numbers=(3, 5, 6, 7),
        )
        layout.addWidget(self.table, 1)
        layout.addStretch(1)

    def refresh(self) -> None:
        rows = []
        for product in inventory_rows(self.conn):
            rows.append(
                {
                    "values": [
                        product.get("store_name") or "—",
                        product["name"],
                        product["sku"],
                        qty(product["on_hand"]),
                        product["unit"],
                        qty(product["reorder_level"]),
                        cost(product["avg_cost"]),
                        money(product["stock_value"]),
                    ],
                }
            )
        fill_table(self.table, rows)
        fill_table(
            self.history,
            [
                {
                    "values": [
                        arabic_date(row["adjusted_at"]),
                        row["name"],
                        row["reason"] + (f" — {row['notes']}" if row["notes"] else ""),
                        qty(row["quantity_change"]),
                        row["unit"],
                        money(row["value_change"]),
                    ]
                }
                for row in list_adjustments(self.conn, limit=5)
            ],
        )

    def _add(self) -> None:
        if not list_products(self.conn):
            tell(self, "أضف صنفًا أولًا.")
            return
        if AdjustDialog(self, self.conn).exec():
            self.refresh()

    def _transfer(self) -> None:
        if len(list_stores(self.conn, active_only=True)) < 2:
            tell(self, "أضف فرعين على الأقل للتحويل.")
            return
        if TransferDialog(self, self.conn).exec():
            self.refresh()


class StoresPage(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        layout = QVBoxLayout(self)
        layout.addWidget(page_title("الفروع", "مستودع الشركة وفروع البيع. المخزون يُحسب لكل موقع على حدة."))
        add = QPushButton("فرع جديد")
        add.setObjectName("primary")
        add.clicked.connect(self._add)
        edit = QPushButton("تعديل")
        edit.clicked.connect(self._edit)
        layout.addWidget(button_row(edit, add))
        self.table = _table(["الاسم", "الرمز", "النوع", "العنوان", "الحالة"])
        self.table.cellDoubleClicked.connect(lambda *_: self._edit())
        layout.addWidget(self.table)
        history = Card("التحويلات")
        self.history = _table(["المرجع", "التاريخ", "من", "إلى", "عدد الأسطر"], numbers=(4,), stretch=1)
        history.body.addWidget(self.history)
        layout.addWidget(history)
        layout.addStretch(1)

    def refresh(self) -> None:
        fill_table(
            self.table,
            [
                {
                    "id": store["id"],
                    "values": [
                        store["name"],
                        store["code"],
                        "مستودع" if store["kind"] == "warehouse" else "فرع",
                        store["address"] or "—",
                        "نشط" if store["active"] else "متوقف",
                    ],
                }
                for store in list_stores(self.conn)
            ],
        )
        fill_table(
            self.history,
            [
                {
                    "values": [
                        row["reference"],
                        arabic_date(row["transferred_at"]),
                        row["from_name"],
                        row["to_name"],
                        str(row["line_count"]),
                    ]
                }
                for row in list_transfers(self.conn)
            ],
        )

    def _add(self) -> None:
        if StoreDialog(self, self.conn).exec():
            self.refresh()

    def _edit(self) -> None:
        store_id = selected_id(self.table)
        if store_id is None:
            tell(self, "اختر فرعًا من الجدول.")
            return
        store = next((item for item in list_stores(self.conn) if item["id"] == store_id), None)
        if store and StoreDialog(self, self.conn, store).exec():
            self.refresh()


class ExpensesPage(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        layout = QVBoxLayout(self)
        layout.addWidget(page_title("المصروفات", "الإيجار والأجور والنقل وما شابه. تُنقص صافي الربح في تاريخها، وليست مخزونًا."))
        add = QPushButton("مصروف جديد")
        add.setObjectName("primary")
        add.clicked.connect(self._add)
        remove = QPushButton("حذف")
        remove.clicked.connect(self._delete)
        layout.addWidget(button_row(remove, add))
        self.table = _table(["التاريخ", "الفئة", "الملاحظات", "المبلغ"], numbers=(3,), stretch=2)
        layout.addWidget(self.table)
        layout.addStretch(1)

    def refresh(self) -> None:
        fill_table(
            self.table,
            [
                {
                    "id": row["id"],
                    "values": [
                        arabic_date(row["spent_at"]),
                        row["category"],
                        row["notes"] or "—",
                        money(row["amount"]),
                    ],
                }
                for row in list_expenses(self.conn)
            ],
        )

    def _add(self) -> None:
        if ExpenseDialog(self, self.conn).exec():
            self.refresh()

    def _delete(self) -> None:
        expense_id = selected_id(self.table)
        if expense_id is None:
            tell(self, "اختر مصروفًا من الجدول.")
            return
        if not confirm(self, "حذف هذا المصروف؟"):
            return
        try:
            delete_expense(self.conn, expense_id)
        except LedgerError as exc:
            tell(self, str(exc))
            return
        self.refresh()


class ReportsPage(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        start, end = month_to_date()
        layout = QVBoxLayout(self)
        layout.addWidget(
            page_title(
                "التقارير",
                "نتيجة الفترة، ثم أداء كل صنف ومورد. قيمة المخزون هي وضع الرف الآن، لا في نهاية التاريخ.",
            )
        )
        filters = QHBoxLayout()
        self.start = _date_edit(start)
        self.end = _date_edit(end)
        update = QPushButton("تحديث")
        update.clicked.connect(self.refresh)
        filters.addWidget(QLabel("من"))
        filters.addWidget(self.start)
        filters.addWidget(QLabel("إلى"))
        filters.addWidget(self.end)
        filters.addWidget(update)
        filters.addStretch(1)
        layout.addLayout(filters)
        stats = QHBoxLayout()
        self.count = StatCard("الفواتير")
        self.units = StatCard("الوحدات المباعة")
        self.margin = StatCard("هامش مجمل")
        self.turn = StatCard("دوران المخزون")
        for card in (self.count, self.units, self.margin, self.turn):
            stats.addWidget(card)
        layout.addLayout(stats)
        statement = Card("الأرباح والخسائر")
        self.statement = _table(["البند", "المبلغ", "النسبة"], numbers=(1, 2))
        statement.body.addWidget(self.statement)
        self.memo = QLabel("")
        self.memo.setObjectName("muted")
        self.memo.setWordWrap(True)
        statement.body.addWidget(self.memo)
        layout.addWidget(statement)
        products = Card("أداء الأصناف")
        self.products = _table(
            ["الاسم", "الكمية", "الوحدة", "الإيراد", "التكلفة", "الربح", "الهامش", "نسبة المبيعات"],
            numbers=(1, 3, 4, 5, 6, 7),
        )
        products.body.addWidget(self.products)
        layout.addWidget(products)
        suppliers = Card("المشتريات حسب المورد")
        self.suppliers = _table(["المورد", "عدد الفواتير", "إجمالي الشراء"], numbers=(1, 2))
        suppliers.body.addWidget(self.suppliers)
        layout.addWidget(suppliers)
        inventory = Card("قيمة المخزون")
        self.equation = QLabel("")
        self.equation.setWordWrap(True)
        inventory.body.addWidget(self.equation)
        self.inventory = _table(
            ["الفرع", "الاسم", "الكمية", "الوحدة", "متوسط التكلفة", "قيمة المخزون"],
            numbers=(2, 4, 5),
        )
        inventory.body.addWidget(self.inventory)
        layout.addWidget(inventory)
        layout.addStretch(1)

    def refresh(self) -> None:
        start = self.start.date().toPyDate()
        end = self.end.date().toPyDate()
        if start > end:
            tell(self, "تاريخ البداية يجب أن يكون قبل تاريخ النهاية أو في اليوم نفسه.")
            return
        report = build_report(self.conn, start, end)
        pnl = report["pnl"]
        self.count.set_values(str(pnl["sale_count"]), f"متوسط الفاتورة {money(report['average_sale'])}")
        self.units.set_values(qty(pnl["units_sold"]), "من كل الأصناف")
        self.margin.set_values(pct(pnl["gross_margin"]), money(pnl["gross_profit"]))
        turn = "—" if report["sell_through"] is None else f"{report['sell_through']}×"
        self.turn.set_values(turn, "تكلفة المباع ÷ قيمة الرف الآن")
        lines = [
            ("المبيعات", money(pnl["revenue"]), "—", False),
            ("تكلفة البضاعة المباعة", money(pnl["cogs"]), "—", False),
            ("مجمل الربح", money(pnl["gross_profit"]), pct(pnl["gross_margin"]), True),
            ("تالف المخزون", money(pnl["write_offs"]), "—", False),
        ]
        for expense in pnl["expenses"]:
            lines.append((expense["category"], money(expense["amount"]), "—", False))
        lines.append(("المصروفات التشغيلية", money(pnl["expense_total"]), "—", False))
        lines.append(("صافي الربح", money(pnl["net_profit"]), pct(pnl["net_margin"]), True))
        fill_table(
            self.statement,
            [{"emphasis": bold, "values": [name, amount, ratio]} for name, amount, ratio, bold in lines],
        )
        self.memo.setText(
            f"مشتريات هذه الفترة {money(pnl['purchases'])}. هذا المبلغ مخزون إلى أن تُباع البضاعة، لذلك لا يُخصم هنا مرة أخرى."
        )
        fill_table(
            self.products,
            [
                {
                    "values": [
                        row.get("label") or row["name"],
                        qty(row["quantity"]),
                        row["unit"],
                        money(row["revenue"]),
                        money(row["cogs"]),
                        money(row["gross_profit"]),
                        pct(row["margin"]),
                        pct(row["share"]),
                    ]
                }
                for row in report["products"]
            ],
        )
        fill_table(
            self.suppliers,
            [
                {"values": [row["name"], str(row["orders"]), money(row["total"])]}
                for row in report["suppliers"]
            ],
        )
        equation = report["equation"]
        if equation["balanced"]:
            self.equation.setObjectName("ok")
            self.equation.setText("الدفاتر متوازنة. المشتريات وما أُضيف للمخزون يساوي المتبقي وتكلفة المباع والتالف.")
        else:
            self.equation.setObjectName("bad")
            self.equation.setText(f"الدفاتر غير متوازنة بفارق {money(equation['difference'])}.")
        self.equation.style().unpolish(self.equation)
        self.equation.style().polish(self.equation)
        fill_table(
            self.inventory,
            [
                {
                    "values": [
                        row.get("store_name") or "—",
                        row.get("label") or row["name"],
                        qty(row["on_hand"]),
                        row["unit"],
                        cost(row["avg_cost"]),
                        money(row["stock_value"]),
                    ]
                }
                for row in report["inventory"]
            ],
        )


def build_pages(conn) -> list[tuple[str, QWidget]]:
    return [
        ("نظرة عامة", OverviewPage(conn)),
        ("الأصناف", ProductsPage(conn)),
        ("الموردون", SuppliersPage(conn)),
        ("قائمة الأسعار", PricesPage(conn)),
        ("المشتريات", PurchasesPage(conn)),
        ("المبيعات", SalesPage(conn)),
        ("المخزون", StockPage(conn)),
        ("الفروع", StoresPage(conn)),
        ("المصروفات", ExpensesPage(conn)),
        ("التقارير", ReportsPage(conn)),
    ]
