import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PyQt6")

from PyQt6.QtWidgets import QApplication

from desktop.window import MainWindow


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_arabic_window_opens_every_page(qapp, tmp_path):
    window = MainWindow(tmp_path / "books.db")
    assert window.windowTitle() == "حسابات أنس"
    assert window.layoutDirection().name == "RightToLeft"
    for index, page in enumerate(window.pages):
        window.open_page(index)
        page.refresh()
    overview = window.pages[0]
    first = overview.low_table.item(0, 1).text()
    assert "عدّاء" in first or "سنيكر" in first or "كعب" in first
    assert overview.sales.value.text().startswith("\u200e")
    window.close()
