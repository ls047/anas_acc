"""The main Arabic window."""

from __future__ import annotations

import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from accounting.config import APP_NAME, database_path
from accounting.database import connect
from desktop.common import STYLESHEET
from desktop.pages import build_pages


class MainWindow(QMainWindow):
    def __init__(self, db_path=None):
        super().__init__()
        self.db_path = str(db_path or database_path())
        self.conn = connect(self.db_path, seed=True)
        self.setWindowTitle(APP_NAME)
        self.resize(1180, 760)
        self.setMinimumSize(960, 640)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(230)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 18, 16, 16)
        brand = QLabel(APP_NAME)
        brand.setObjectName("brand")
        subtitle = QLabel("نظام متكامل للفروع والمخزون والمبيعات")
        subtitle.setObjectName("brandSub")
        side.addWidget(brand)
        side.addWidget(subtitle)
        side.addSpacing(12)

        self.holder = QWidget()
        self.holder_layout = QVBoxLayout(self.holder)
        self.holder_layout.setContentsMargins(0, 0, 0, 0)
        self.pages = []
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for index, (title, page) in enumerate(build_pages(self.conn)):
            page.hide()
            self.pages.append(page)
            button = QPushButton(title)
            button.setObjectName("nav")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.group.addButton(button, index)
            side.addWidget(button)
        side.addStretch(1)
        note = QLabel("الدفاتر محفوظة على هذا الجهاز")
        note.setObjectName("pathNote")
        note.setWordWrap(True)
        side.addWidget(note)
        self.group.idClicked.connect(self.open_page)
        self.group.button(0).setChecked(True)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.holder.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        scroll.setWidget(self.holder)

        shell = QWidget()
        layout = QHBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(sidebar)
        layout.addWidget(scroll, 1)
        self.setCentralWidget(shell)
        path = QLabel(self.db_path)
        path.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.statusBar().addWidget(QLabel("ملف الدفاتر"))
        self.statusBar().addWidget(path, 1)
        self.open_page(0)

    def open_page(self, index: int) -> None:
        page = self.pages[index]
        current = self.holder_layout.itemAt(0)
        if current is None or current.widget() is not page:
            while self.holder_layout.count():
                previous = self.holder_layout.takeAt(0).widget()
                if previous is not None:
                    previous.hide()
                    previous.setParent(None)
            self.holder_layout.addWidget(page)
            page.show()
        page.refresh()
        self.holder.updateGeometry()

    def closeEvent(self, event) -> None:
        self.conn.close()
        super().closeEvent(event)


def main() -> None:
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app.setFont(QFont("Segoe UI", 11))
    app.setStyleSheet(STYLESHEET)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
