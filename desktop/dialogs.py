"""Forms for products, suppliers, prices, purchases, sales, stock, and expenses."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from PyQt6.QtCore import QDate, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from accounting.books import (
    ADJUSTMENT_REASONS,
    EXPENSE_CATEGORIES,
    add_expense,
    adjust_stock,
    receive_purchase,
    record_sale,
    transfer_stock,
)
from accounting.catalog import (
    create_product,
    create_store,
    create_supplier,
    list_products,
    list_stores,
    list_suppliers,
    price_lookup,
    set_supplier_price,
    update_product,
    update_store,
    update_supplier,
)
from accounting.errors import LedgerError
from accounting.validate import parse_money, parse_qty
from desktop.common import button_row, money, qty, tell

_UNITS = ("زوج", "قطعة", "علبة", "صندوق")
_CATEGORIES = ("أحذية", "حقائب", "إكسسوار")
_KINDS = (("shop", "فرع"), ("warehouse", "مستودع"))


def _fill_stores(combo: QComboBox, conn, selected=None) -> None:
    combo.clear()
    for store in list_stores(conn, active_only=True):
        combo.addItem(store["name"], store["id"])
    if selected is not None:
        index = combo.findData(selected)
        if index >= 0:
            combo.setCurrentIndex(index)


def _date_edit(initial: date | None = None) -> QDateEdit:
    widget = QDateEdit(QDate.currentDate() if initial is None else QDate(initial.year, initial.month, initial.day))
    widget.setCalendarPopup(True)
    widget.setDisplayFormat("yyyy-MM-dd")
    return widget


def _iso(widget: QDateEdit) -> str:
    return widget.date().toString("yyyy-MM-dd")


class _SaveDialog(QDialog):
    def __init__(self, parent, title: str):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumWidth(460)
        self.form = QFormLayout()
        self.form.setSpacing(10)
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.addLayout(self.form)
        save = QPushButton("حفظ")
        save.setObjectName("primary")
        save.clicked.connect(self._save)
        cancel = QPushButton("إلغاء")
        cancel.clicked.connect(self.reject)
        root.addWidget(button_row(cancel, save))

    def _save(self) -> None:
        try:
            self.persist()
        except LedgerError as exc:
            tell(self, str(exc))
            return
        self.accept()

    def persist(self) -> None:
        raise NotImplementedError


class ProductDialog(_SaveDialog):
    def __init__(self, parent, conn, product=None):
        super().__init__(parent, "تعديل صنف" if product else "صنف جديد")
        self.conn = conn
        self.product = product
        self.sku = QLineEdit()
        self.barcode = QLineEdit()
        self.name = QLineEdit()
        self.brand = QLineEdit()
        self.gender = QLineEdit()
        self.season = QLineEdit()
        self.color = QLineEdit()
        self.size = QLineEdit()
        self.unit = QComboBox()
        self.unit.setEditable(True)
        self.unit.addItems(_UNITS)
        self.unit.setCurrentText("زوج")
        self.category = QComboBox()
        self.category.setEditable(True)
        self.category.addItems(_CATEGORIES)
        self.reorder = QLineEdit("0")
        self.price = QLineEdit("0.00")
        self.active = QCheckBox("نشط — الصنف المتوقف يبقى في السجل ولا يدخل في فواتير جديدة")
        self.active.setChecked(True)
        self.form.addRow("رمز الصنف", self.sku)
        self.form.addRow("الباركود", self.barcode)
        self.form.addRow("الاسم", self.name)
        self.form.addRow("الماركة", self.brand)
        self.form.addRow("الجنس", self.gender)
        self.form.addRow("الموسم", self.season)
        self.form.addRow("اللون", self.color)
        self.form.addRow("المقاس", self.size)
        self.form.addRow("الوحدة", self.unit)
        self.form.addRow("الفئة", self.category)
        self.form.addRow("حد إعادة الطلب", self.reorder)
        self.form.addRow("سعر البيع", self.price)
        self.form.addRow("", self.active)
        if product:
            self.sku.setText(product["sku"])
            self.barcode.setText(product.get("barcode") or product["sku"])
            self.name.setText(product["name"])
            self.brand.setText(product.get("brand") or "")
            self.gender.setText(product.get("gender") or "")
            self.season.setText(product.get("season") or "")
            self.color.setText(product.get("color") or "")
            self.size.setText(product.get("size") or "")
            self.unit.setCurrentText(product["unit"])
            self.category.setCurrentText(product["category"])
            self.reorder.setText(format(product["reorder_level"], "f").rstrip("0").rstrip(".") or "0")
            self.price.setText(f"{product['selling_price']:.2f}")
            self.active.setChecked(product["active"])
        else:
            self.active.hide()

    def persist(self) -> None:
        fields = dict(
            sku=self.sku.text(),
            barcode=self.barcode.text(),
            name=self.name.text(),
            brand=self.brand.text(),
            gender=self.gender.text(),
            season=self.season.text(),
            color=self.color.text(),
            size=self.size.text(),
            unit=self.unit.currentText(),
            category=self.category.currentText(),
            reorder_level=self.reorder.text(),
            selling_price=self.price.text(),
        )
        if self.product:
            update_product(self.conn, self.product["id"], active=self.active.isChecked(), **fields)
        else:
            create_product(self.conn, **fields)


class SupplierDialog(_SaveDialog):
    def __init__(self, parent, conn, supplier=None):
        super().__init__(parent, "تعديل مورد" if supplier else "مورد جديد")
        self.conn = conn
        self.supplier = supplier
        self.name = QLineEdit()
        self.contact = QLineEdit()
        self.phone = QLineEdit()
        self.email = QLineEdit()
        self.address = QLineEdit()
        self.notes = QLineEdit()
        self.active = QCheckBox("نشط — المورد المتوقف يبقى على الفواتير القديمة")
        self.active.setChecked(True)
        for label, widget in (
            ("الاسم", self.name),
            ("جهة الاتصال", self.contact),
            ("الهاتف", self.phone),
            ("البريد", self.email),
            ("العنوان", self.address),
            ("ملاحظات", self.notes),
        ):
            self.form.addRow(label, widget)
        self.form.addRow("", self.active)
        if supplier:
            self.name.setText(supplier["name"])
            self.contact.setText(supplier["contact_name"])
            self.phone.setText(supplier["phone"])
            self.email.setText(supplier["email"])
            self.address.setText(supplier["address"])
            self.notes.setText(supplier["notes"])
            self.active.setChecked(supplier["active"])
        else:
            self.active.hide()

    def persist(self) -> None:
        fields = dict(
            name=self.name.text(),
            contact_name=self.contact.text(),
            phone=self.phone.text(),
            email=self.email.text(),
            address=self.address.text(),
            notes=self.notes.text(),
        )
        if self.supplier:
            update_supplier(self.conn, self.supplier["id"], active=self.active.isChecked(), **fields)
        else:
            create_supplier(self.conn, **fields)


class PriceDialog(_SaveDialog):
    def __init__(self, parent, conn):
        super().__init__(parent, "سعر مورد")
        self.conn = conn
        self.supplier = QComboBox()
        self.product = QComboBox()
        self.amount = QLineEdit()
        self.when = _date_edit()
        for supplier in list_suppliers(conn, active_only=True):
            self.supplier.addItem(supplier["name"], supplier["id"])
        for product in list_products(conn, active_only=True):
            self.product.addItem(f"{product['sku']} · {product.get('label') or product['name']}", product["id"])
        self.form.addRow("المورد", self.supplier)
        self.form.addRow("الصنف", self.product)
        self.form.addRow("تكلفة الوحدة", self.amount)
        self.form.addRow("تاريخ السريان", self.when)

    def persist(self) -> None:
        if self.supplier.currentData() is None or self.product.currentData() is None:
            raise LedgerError("أضف موردًا وصنفًا أولًا.")
        set_supplier_price(
            self.conn,
            supplier_id=self.supplier.currentData(),
            product_id=self.product.currentData(),
            unit_cost=self.amount.text(),
            effective_from=_iso(self.when),
        )


class LineEditor(QWidget):
    changed = pyqtSignal()

    def __init__(self, products, lookup, mode: str, supplier_id):
        super().__init__()
        self.products = {product["id"]: product for product in products}
        self.lookup = lookup
        self.mode = mode
        self.supplier_id = supplier_id
        self.manual = False
        self._filling = False
        self.product = QComboBox()
        self.product.addItem("اختر الصنف", None)
        for product in products:
            self.product.addItem(f"{product['sku']} · {product.get('label') or product['name']}", product["id"])
        self.stock = QLabel("")
        self.stock.setObjectName("hint")
        self.qty_edit = QLineEdit()
        self.qty_edit.setPlaceholderText("الكمية")
        self.amount = QLineEdit()
        self.amount.setPlaceholderText("التكلفة" if mode == "purchase" else "السعر")
        self.total = QLabel("—")
        self.total.setMinimumWidth(90)
        remove = QPushButton("حذف")
        remove.setAutoDefault(False)
        remove.clicked.connect(self._request_remove)
        self.remove_requested = False
        product_box = QVBoxLayout()
        product_box.setContentsMargins(0, 0, 0, 0)
        product_box.setSpacing(2)
        product_box.addWidget(self.product)
        product_box.addWidget(self.stock)
        product_wrap = QWidget()
        product_wrap.setLayout(product_box)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(product_wrap, 3)
        row.addWidget(self.qty_edit, 1)
        row.addWidget(self.amount, 1)
        row.addWidget(self.total)
        row.addWidget(remove)
        self.product.currentIndexChanged.connect(self._on_product)
        self.qty_edit.textChanged.connect(self._on_qty)
        self.amount.textChanged.connect(self._on_amount)
        self._on_remove = None

    def on_remove(self, callback) -> None:
        self._on_remove = callback

    def _request_remove(self) -> None:
        if self._on_remove:
            self._on_remove(self)

    def current_product(self):
        return self.products.get(self.product.currentData())

    def suggestion(self) -> str:
        product = self.current_product()
        if product is None:
            return ""
        if self.mode == "sale":
            return f"{product['selling_price']:.2f}"
        supplier = self.supplier_id()
        found = self.lookup.get(product["id"], {}).get(supplier)
        return f"{found:.2f}" if found is not None else ""

    def apply_suggestion(self) -> None:
        self._filling = True
        self.amount.setText(self.suggestion())
        self._filling = False
        self.manual = False
        self._refresh_stock()
        self.changed.emit()

    def clear_line(self) -> None:
        self.product.setCurrentIndex(0)
        self.qty_edit.clear()
        self._filling = True
        self.amount.clear()
        self._filling = False
        self.manual = False
        self.stock.setText("")
        self.total.setText("—")
        self.changed.emit()

    def _on_product(self) -> None:
        self.manual = False
        self.apply_suggestion()

    def _on_qty(self) -> None:
        self._refresh_stock()
        self.changed.emit()

    def _on_amount(self) -> None:
        if not self._filling:
            self.manual = True
        self.changed.emit()

    def _refresh_stock(self) -> None:
        product = self.current_product()
        if product is None:
            self.stock.setText("")
            self.stock.setStyleSheet("")
            return
        self.stock.setText(f"المتوفر {qty(product['on_hand'])} {product['unit']}")
        over = False
        if self.mode == "sale" and self.qty_edit.text().strip():
            try:
                asked = parse_qty(self.qty_edit.text())
                over = asked > product["on_hand"]
            except LedgerError:
                over = False
        self.stock.setStyleSheet("color: #8e3030;" if over else "color: #6f685f;")

    def line_total(self):
        if not self.qty_edit.text().strip() or not self.amount.text().strip():
            return None
        try:
            quantity = parse_qty(self.qty_edit.text())
            amount = parse_money(self.amount.text(), allow_zero=True)
        except LedgerError:
            return None
        return (quantity * amount).quantize(Decimal("0.01"))

    def as_line(self) -> dict | None:
        product_id = self.product.currentData()
        quantity = self.qty_edit.text().strip()
        amount = self.amount.text().strip()
        if product_id is None and not quantity and not amount:
            return None
        if product_id is None:
            raise LedgerError("اختر الصنف في كل سطر.")
        line = {"product_id": product_id, "quantity": quantity}
        if self.mode == "purchase":
            line["unit_cost"] = amount
        else:
            line["unit_price"] = amount
        return line


class DocumentDialog(QDialog):
    def __init__(self, parent, conn, mode: str):
        super().__init__(parent)
        self.conn = conn
        self.mode = mode
        self.setWindowTitle("استلام بضاعة" if mode == "purchase" else "تسجيل بيع")
        self.resize(860, 560)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.products = list_products(conn, active_only=True)
        self.lookup = price_lookup(conn)
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        form = QFormLayout()
        self.store = QComboBox()
        _fill_stores(self.store, conn)
        self.supplier = QComboBox()
        self.customer = QLineEdit()
        self.customer.setPlaceholderText("زبون عابر")
        self.when = _date_edit()
        self.reference = QLineEdit()
        self.reference.setPlaceholderText("يُرقّم تلقائيًا إذا تُرك فارغًا")
        self.notes = QLineEdit()
        form.addRow("الفرع", self.store)
        if mode == "purchase":
            for supplier in list_suppliers(conn, active_only=True):
                self.supplier.addItem(supplier["name"], supplier["id"])
            form.addRow("المورد", self.supplier)
            form.addRow("التاريخ", self.when)
            self.supplier.currentIndexChanged.connect(self._supplier_changed)
        else:
            form.addRow("الزبون", self.customer)
            form.addRow("التاريخ", self.when)
        form.addRow("المرجع", self.reference)
        form.addRow("ملاحظات", self.notes)
        root.addLayout(form)
        hint = QLabel(
            "تكلفة الوحدة تحدّث متوسط المخزون وسعر هذا المورد."
            if mode == "purchase"
            else "سعر البيع يمكن أن يختلف عن السعر الافتراضي. التكلفة تُؤخذ من متوسط الرف."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        root.addWidget(hint)
        self.lines_layout = QVBoxLayout()
        holder = QWidget()
        holder.setLayout(self.lines_layout)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(holder)
        root.addWidget(scroll, 1)
        self.grand = QLabel(money(0))
        self.grand.setStyleSheet("font-size: 22px; font-weight: 650;")
        add = QPushButton("سطر جديد")
        add.setAutoDefault(False)
        add.clicked.connect(self._add_line)
        save = QPushButton("تسجيل")
        save.setObjectName("primary")
        save.clicked.connect(self._save)
        cancel = QPushButton("إلغاء")
        cancel.clicked.connect(self.reject)
        footer = QHBoxLayout()
        footer.addWidget(add)
        footer.addStretch(1)
        footer.addWidget(QLabel("الإجمالي"))
        footer.addWidget(self.grand)
        footer.addWidget(cancel)
        footer.addWidget(save)
        root.addLayout(footer)
        self._add_line()

    def _supplier_id(self):
        return self.supplier.currentData()

    def _add_line(self) -> None:
        line = LineEditor(self.products, self.lookup, self.mode, self._supplier_id)
        line.on_remove(self._remove_line)
        line.changed.connect(self._recalc)
        self.lines_layout.addWidget(line)

    def _lines(self) -> list[LineEditor]:
        found = []
        for index in range(self.lines_layout.count()):
            widget = self.lines_layout.itemAt(index).widget()
            if isinstance(widget, LineEditor):
                found.append(widget)
        return found

    def _remove_line(self, line: LineEditor) -> None:
        lines = self._lines()
        if len(lines) == 1:
            line.clear_line()
            return
        self.lines_layout.removeWidget(line)
        line.deleteLater()
        self._recalc()

    def _supplier_changed(self) -> None:
        for line in self._lines():
            if not line.manual:
                line.apply_suggestion()
        self._recalc()

    def _recalc(self) -> None:
        total = Decimal("0.00")
        for line in self._lines():
            amount = line.line_total()
            line.total.setText(money(amount) if amount is not None else "—")
            if amount is not None:
                total += amount
        self.grand.setText(money(total))

    def _save(self) -> None:
        try:
            lines = [line.as_line() for line in self._lines()]
            lines = [line for line in lines if line is not None]
            if self.mode == "purchase":
                if self.supplier.currentData() is None:
                    raise LedgerError("اختر المورد.")
                receive_purchase(
                    self.conn,
                    supplier_id=self.supplier.currentData(),
                    store_id=self.store.currentData(),
                    purchased_at=_iso(self.when),
                    reference=self.reference.text(),
                    notes=self.notes.text(),
                    lines=lines,
                )
            else:
                record_sale(
                    self.conn,
                    store_id=self.store.currentData(),
                    sold_at=_iso(self.when),
                    customer_name=self.customer.text(),
                    reference=self.reference.text(),
                    notes=self.notes.text(),
                    lines=lines,
                )
        except LedgerError as exc:
            tell(self, str(exc))
            return
        self.accept()


class AdjustDialog(_SaveDialog):
    def __init__(self, parent, conn):
        super().__init__(parent, "تسوية مخزون")
        self.conn = conn
        self.store = QComboBox()
        _fill_stores(self.store, conn)
        self.product = QComboBox()
        for product in list_products(conn):
            self.product.addItem(
                f"{product['sku']} · {product.get('label') or product['name']} ({qty(product['on_hand'])} {product['unit']})",
                product["id"],
            )
        self.change = QLineEdit()
        self.change.setPlaceholderText("5 أو -2")
        self.unit_cost = QLineEdit()
        self.unit_cost.setPlaceholderText("فارغ يعني المتوسط الحالي")
        self.when = _date_edit()
        self.reason = QComboBox()
        self.reason.addItems(ADJUSTMENT_REASONS)
        self.notes = QLineEdit()
        self.form.addRow("الفرع", self.store)
        self.form.addRow("الصنف", self.product)
        self.form.addRow("التاريخ", self.when)
        self.form.addRow("تغير الكمية", self.change)
        self.form.addRow("تكلفة الإضافة", self.unit_cost)
        self.form.addRow("السبب", self.reason)
        self.form.addRow("ملاحظات", self.notes)
        note = QLabel("الكمية الموجبة تضيف، والسالبة تنقص. التكلفة تُستخدم عند الإضافة فقط.")
        note.setWordWrap(True)
        note.setObjectName("muted")
        self.form.addRow("", note)

    def persist(self) -> None:
        if self.product.currentData() is None:
            raise LedgerError("اختر صنفًا.")
        adjust_stock(
            self.conn,
            product_id=self.product.currentData(),
            store_id=self.store.currentData(),
            quantity_change=self.change.text(),
            adjusted_at=_iso(self.when),
            reason=self.reason.currentText(),
            notes=self.notes.text(),
            unit_cost=self.unit_cost.text(),
        )


class TransferDialog(_SaveDialog):
    def __init__(self, parent, conn):
        super().__init__(parent, "تحويل مخزون")
        self.conn = conn
        self.source = QComboBox()
        self.dest = QComboBox()
        _fill_stores(self.source, conn)
        _fill_stores(self.dest, conn)
        if self.dest.count() > 1:
            self.dest.setCurrentIndex(1)
        self.product = QComboBox()
        for product in list_products(conn, active_only=True):
            self.product.addItem(f"{product['sku']} · {product.get('label') or product['name']}", product["id"])
        self.qty_edit = QLineEdit("1")
        self.when = _date_edit()
        self.notes = QLineEdit()
        self.form.addRow("من", self.source)
        self.form.addRow("إلى", self.dest)
        self.form.addRow("الصنف", self.product)
        self.form.addRow("الكمية", self.qty_edit)
        self.form.addRow("التاريخ", self.when)
        self.form.addRow("ملاحظات", self.notes)

    def persist(self) -> None:
        if self.product.currentData() is None:
            raise LedgerError("اختر صنفًا.")
        transfer_stock(
            self.conn,
            from_store_id=self.source.currentData(),
            to_store_id=self.dest.currentData(),
            transferred_at=_iso(self.when),
            notes=self.notes.text(),
            lines=[{"product_id": self.product.currentData(), "quantity": self.qty_edit.text()}],
        )


class StoreDialog(_SaveDialog):
    def __init__(self, parent, conn, store=None):
        super().__init__(parent, "تعديل فرع" if store else "فرع جديد")
        self.conn = conn
        self.store = store
        self.name = QLineEdit()
        self.code = QLineEdit()
        self.address = QLineEdit()
        self.kind = QComboBox()
        for value, label in _KINDS:
            self.kind.addItem(label, value)
        self.active = QCheckBox("نشط")
        self.active.setChecked(True)
        self.form.addRow("الاسم", self.name)
        self.form.addRow("الرمز", self.code)
        self.form.addRow("النوع", self.kind)
        self.form.addRow("العنوان", self.address)
        self.form.addRow("", self.active)
        if store:
            self.name.setText(store["name"])
            self.code.setText(store["code"])
            self.address.setText(store.get("address") or "")
            index = self.kind.findData(store["kind"])
            if index >= 0:
                self.kind.setCurrentIndex(index)
            self.active.setChecked(store["active"])
        else:
            self.active.hide()

    def persist(self) -> None:
        fields = dict(
            name=self.name.text(),
            code=self.code.text(),
            address=self.address.text(),
            kind=self.kind.currentData(),
        )
        if self.store:
            update_store(self.conn, self.store["id"], active=self.active.isChecked(), **fields)
        else:
            create_store(self.conn, **fields)


class ExpenseDialog(_SaveDialog):
    def __init__(self, parent, conn):
        super().__init__(parent, "مصروف")
        self.conn = conn
        self.when = _date_edit()
        self.category = QComboBox()
        self.category.addItems(EXPENSE_CATEGORIES)
        self.amount = QLineEdit()
        self.notes = QLineEdit()
        self.form.addRow("التاريخ", self.when)
        self.form.addRow("الفئة", self.category)
        self.form.addRow("المبلغ", self.amount)
        self.form.addRow("ملاحظات", self.notes)

    def persist(self) -> None:
        add_expense(
            self.conn,
            spent_at=_iso(self.when),
            category=self.category.currentText(),
            amount=self.amount.text(),
            notes=self.notes.text(),
        )
