from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem

_APP = QApplication.instance() or QApplication([])

from ui.status_pill import (
    ALPHA,
    PAD_X,
    StatusPillDelegate,
    pill_color,
    pill_rect,
    should_paint,
)


class TestPillFill(unittest.TestCase):
    def test_fill_is_not_almost_transparent(self):
        self.assertGreaterEqual(ALPHA, 90)


class TestPillColor(unittest.TestCase):
    def test_color_from_brush(self):
        index = mock.MagicMock()
        index.data.return_value = QBrush(QColor("#2f9e6f"))
        self.assertEqual(pill_color(index).name().lower(), "#2f9e6f")

    def test_color_from_qcolor(self):
        index = mock.MagicMock()
        index.data.return_value = QColor("#b3382c")
        self.assertEqual(pill_color(index).name().lower(), "#b3382c")


class TestEmptyPill(unittest.TestCase):
    def test_empty_text_is_not_painted(self):
        self.assertFalse(should_paint(""))
        self.assertFalse(should_paint("   "))
        self.assertTrue(should_paint("OK"))


class TestPillRect(unittest.TestCase):
    def test_pill_is_narrower_than_cell(self):
        cell = QRect(0, 0, 300, 30)
        rect = pill_rect(cell, "OK", QFont())
        self.assertLess(rect.width(), cell.width() // 2)
        self.assertGreater(rect.width(), 10)

    def test_longer_text_wider_pill(self):
        font = QFont()
        short = pill_rect(QRect(0, 0, 300, 30), "OK", font)
        long = pill_rect(QRect(0, 0, 300, 30), "Ошибка PAR2", font)
        self.assertGreater(long.width(), short.width())


class TestDelegate(unittest.TestCase):
    def test_delegate_is_named(self):
        delegate = StatusPillDelegate()
        self.assertEqual(delegate.objectName(), "statusPill")

    def test_size_hint_fits_pill_padding(self):
        model = QStandardItemModel()
        model.appendRow(QStandardItem("Не запускалась"))
        index = model.index(0, 0)
        option = QStyleOptionViewItem()
        delegate = StatusPillDelegate()
        hint = delegate.sizeHint(option, index)
        natural = (
            QFontMetrics(option.font).horizontalAdvance("Не запускалась")
            + PAD_X * 2
        )
        self.assertGreaterEqual(hint.width(), natural)

    def test_delegate_has_no_size_hint_issue(self):
        from PySide6.QtCore import QModelIndex
        from PySide6.QtWidgets import QStyleOptionViewItem

        delegate = StatusPillDelegate()
        hint = delegate.sizeHint(QStyleOptionViewItem(), QModelIndex())
        self.assertIsInstance(hint, QSize)
