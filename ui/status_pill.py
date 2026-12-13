from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QBrush, QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QStyledItemDelegate

from ui import skins

PAD_X = 8
PAD_Y = 3
RADIUS = 8
ALPHA = 100


def should_paint(text) -> bool:
    return bool(str(text or "").strip())


def pill_color(index) -> QColor:
    value = index.data(Qt.ForegroundRole)
    if isinstance(value, QBrush):
        color = value.color()
        if color.isValid():
            return color
    elif isinstance(value, QColor) and value.isValid():
        return value
    return QColor(skins.color("TEXT_MUTED"))


def pill_rect(rect: QRect, text: str, font) -> QRect:
    metrics = QFontMetrics(font)
    width = metrics.horizontalAdvance(str(text or "")) + PAD_X * 2
    width = max(12, min(width, max(12, rect.width() - 4)))
    height = min(max(12, rect.height() - 4), metrics.height() + PAD_Y * 2)
    x = rect.x() + (rect.width() - width) // 2
    y = rect.y() + (rect.height() - height) // 2
    return QRect(x, y, width, height)


class StatusPillDelegate(QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("statusPill")

    def sizeHint(self, option, index):
        hint = super().sizeHint(option, index)
        text = str(index.data(Qt.DisplayRole) or "")
        if not should_paint(text):
            return hint
        natural = (
            QFontMetrics(option.font).horizontalAdvance(text)
            + PAD_X * 2
            + 4
        )
        if hint.width() < natural:
            hint.setWidth(natural)
        return hint

    def paint(self, painter, option, index):
        text = str(index.data(Qt.DisplayRole) or "")
        if not should_paint(text):
            return
        color = pill_color(index)
        soft = QColor(color)
        soft.setAlpha(ALPHA)
        rect = pill_rect(option.rect, text, option.font)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(soft)
        painter.drawRoundedRect(rect, RADIUS, RADIUS)
        painter.setPen(color)
        painter.drawText(rect, Qt.AlignCenter, text)
        painter.restore()
