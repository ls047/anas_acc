"""Shared widgets, formatting, and the window style."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from accounting.money import format_cost, format_money, format_qty

STYLESHEET = """
QMainWindow, QDialog, QWidget { background: #f3efe6; color: #1d1a16; }
QFrame#sidebar { background: #1b2c24; }
QFrame#sidebar QLabel { background: transparent; }
QLabel#brand { color: #f6f1e7; font-size: 20px; font-weight: 700; }
QLabel#brandSub { color: #d9d0c2; }
QLabel#pathNote { color: #cfc6b8; }
QPushButton#nav {
    text-align: right;
    padding: 10px 14px;
    border: none;
    border-radius: 8px;
    color: #efe8dc;
    background: transparent;
}
QPushButton#nav:hover { background: #24382f; }
QPushButton#nav:checked { background: #294237; color: white; border-left: 3px solid #d7b56d; }
QPushButton#primary {
    background: #1b2c24;
    color: #f6f1e7;
    border: none;
    border-radius: 16px;
    padding: 8px 16px;
}
QPushButton#primary:hover { background: #294237; }
QPushButton#ghost, QPushButton {
    background: transparent;
    color: #1b2c24;
    border: 1px solid #1b2c24;
    border-radius: 16px;
    padding: 8px 14px;
}
QPushButton#ghost:hover, QPushButton:hover { border-color: #a67c3d; color: #8a5a12; }
QFrame#card, QFrame#stat {
    background: #fffdf8;
    border: 1px solid #e3dacb;
    border-radius: 14px;
}
QFrame#stat { border-top: 3px solid #a67c3d; }
QLabel#statTitle { color: #6f685f; }
QLabel#statValue { font-size: 26px; font-weight: 650; }
QLabel#statValue[neg="true"] { color: #8e3030; }
QLabel#statNote, QLabel#muted, QLabel#hint { color: #6f685f; }
QLabel#banner {
    background: #f8edd4;
    color: #5c4312;
    border-radius: 12px;
    padding: 10px 12px;
}
QLabel#ok { color: #1d6b43; }
QLabel#bad { color: #8e3030; }
QTableWidget#ledger {
    background: #fffdf8;
    alternate-background-color: #f6f2e9;
    gridline-color: #e4dccb;
    border: 1px solid #d5cbb8;
    border-radius: 8px;
    selection-background-color: #e3efe7;
    selection-color: #1d1a16;
    outline: none;
}
QTableWidget#ledger::item { padding: 4px 8px; }
QHeaderView::section {
    background: #24362d;
    color: #f4efe6;
    padding: 8px 10px;
    border: none;
    border-left: 1px solid #3d5648;
    font-weight: 600;
}
QLineEdit, QComboBox, QDateEdit {
    background: white;
    border: 1px solid #e3dacb;
    border-radius: 8px;
    padding: 7px 10px;
    min-height: 22px;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus { border: 1px solid #1b2c24; }
QScrollArea { border: none; background: transparent; }
"""

_MONTHS = (
    "يناير",
    "فبراير",
    "مارس",
    "أبريل",
    "مايو",
    "يونيو",
    "يوليو",
    "أغسطس",
    "سبتمبر",
    "أكتوبر",
    "نوفمبر",
    "ديسمبر",
)

STATUS = {"ok": "متوفر", "low": "منخفض", "out": "نافد", "inactive": "متوقف"}
_MARKS = {
    "متوفر": ("#e7f4ec", "#1d6b43"),
    "منخفض": ("#f8edd4", "#8a5810"),
    "نافد": ("#f8e6e3", "#8e3030"),
    "متوقف": ("#ece7de", "#5c564e"),
    "نشط": ("#e7f4ec", "#1d6b43"),
    "good": ("#e7f4ec", "#1d6b43"),
    "total": ("#f4ead4", "#1d1a16"),
}


def ltr(value: object) -> str:
    return "\u200e" + str(value)


def money(value) -> str:
    if value is None:
        return "—"
    return ltr(format_money(Decimal(value)))


def cost(value) -> str:
    if value is None:
        return "—"
    return ltr(format_cost(Decimal(value)))


def qty(value) -> str:
    if value is None:
        return "—"
    return ltr(format_qty(Decimal(value)))


def pct(value) -> str:
    if value is None:
        return "—"
    return ltr(f"{Decimal(value):.1f}%")


def arabic_date(value) -> str:
    if value is None or value == "":
        return "—"
    if not isinstance(value, date):
        value = date.fromisoformat(str(value))
    return f"{value.day} {_MONTHS[value.month - 1]} {value.year}"


def tell(parent, text: str) -> None:
    QMessageBox.warning(parent, "تنبيه", text)


def confirm(parent, text: str) -> bool:
    answer = QMessageBox.question(parent, "تأكيد", text)
    return answer == QMessageBox.StandardButton.Yes


def configure_table(table: QTableWidget, headers: list[str], *, numbers=(), stretch: int = 0) -> None:
    table.setObjectName("ledger")
    table.setProperty("numbers", tuple(numbers))
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(42)
    table.setAlternatingRowColors(True)
    table.setShowGrid(True)
    table.setWordWrap(False)
    table.setHorizontalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)
    table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    table.setMinimumHeight(180)
    table.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    header = table.horizontalHeader()
    header.setFixedHeight(42)
    header.setHighlightSections(False)
    header.setStretchLastSection(False)
    header.setMinimumSectionSize(88)
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    header.setSectionResizeMode(header.ResizeMode.ResizeToContents)
    if headers and 0 <= stretch < len(headers):
        header.setSectionResizeMode(stretch, header.ResizeMode.Stretch)


def _cell_text(value) -> tuple[str, str | None]:
    if isinstance(value, dict):
        return str(value.get("text", "")), value.get("mark")
    return "" if value is None else str(value), None


def fill_table(table: QTableWidget, rows: list[dict]) -> None:
    table.clearSpans()
    columns = table.columnCount()
    numbers = set(table.property("numbers") or ())
    if not rows:
        table.setRowCount(1)
        item = QTableWidgetItem("لا توجد سجلات")
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item.setForeground(QColor("#6f685f"))
        table.setItem(0, 0, item)
        if columns > 1:
            table.setSpan(0, 0, 1, columns)
        _fit_height(table)
        return
    table.setRowCount(len(rows))
    for index, row in enumerate(rows):
        values = row["values"]
        emphasis = bool(row.get("emphasis"))
        for column in range(columns):
            raw = values[column] if column < len(values) else ""
            text, mark = _cell_text(raw)
            item = QTableWidgetItem(text)
            if column in numbers:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                item.setFont(QFont("Consolas", 10))
                plain = text.replace("\u200e", "")
                if plain.startswith("-"):
                    item.setForeground(QColor("#8e3030"))
            else:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if column == 0:
                item.setData(Qt.ItemDataRole.UserRole, row.get("id"))
                if text:
                    font = QFont(item.font())
                    font.setBold(True)
                    item.setFont(font)
            paint = _MARKS.get(text) or _MARKS.get(mark or "")
            if paint:
                item.setBackground(QColor(paint[0]))
                item.setForeground(QColor(paint[1]))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setFont(QFont())
            if emphasis:
                font = QFont(item.font())
                font.setBold(True)
                item.setFont(font)
                if not paint:
                    item.setBackground(QColor("#f4ead4"))
            table.setItem(index, column, item)
    _fit_height(table)


def _fit_height(table: QTableWidget) -> None:
    rows = max(table.rowCount(), 1)
    content = table.horizontalHeader().height() + rows * table.verticalHeader().defaultSectionSize() + 8
    if content <= 560:
        table.setMinimumHeight(content)
        table.setMaximumHeight(content)
    else:
        table.setMinimumHeight(280)
        table.setMaximumHeight(16777215)


def selected_id(table: QTableWidget):
    row = table.currentRow()
    if row < 0:
        return None
    item = table.item(row, 0)
    if item is None:
        return None
    return item.data(Qt.ItemDataRole.UserRole)


class StatCard(QFrame):
    def __init__(self, title: str):
        super().__init__()
        self.setObjectName("stat")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        self.title = QLabel(title)
        self.title.setObjectName("statTitle")
        self.value = QLabel("—")
        self.value.setObjectName("statValue")
        self.note = QLabel("")
        self.note.setObjectName("statNote")
        layout.addWidget(self.title)
        layout.addWidget(self.value)
        layout.addWidget(self.note)

    def set_values(self, value: str, note: str = "", negative: bool = False) -> None:
        self.value.setText(value)
        self.note.setText(note)
        self.value.setProperty("neg", "true" if negative else "false")
        self.value.style().unpolish(self.value)
        self.value.style().polish(self.value)


class Card(QFrame):
    def __init__(self, title: str | None = None):
        super().__init__()
        self.setObjectName("card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 14, 16, 14)
        self.body.setSpacing(10)
        if title:
            heading = QLabel(title)
            heading.setObjectName("cardTitle")
            self.body.addWidget(heading)


def button_row(*buttons: QPushButton) -> QWidget:
    row = QWidget()
    row.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addStretch(1)
    for button in buttons:
        layout.addWidget(button)
    return row


def page_title(title: str, lede: str) -> QWidget:
    box = QWidget()
    box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
    layout = QVBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    heading = QLabel(title)
    heading.setObjectName("pageTitle")
    heading.setStyleSheet("font-size: 28px; font-weight: 650;")
    text = QLabel(lede)
    text.setObjectName("muted")
    text.setWordWrap(True)
    layout.addWidget(heading)
    layout.addWidget(text)
    return box
