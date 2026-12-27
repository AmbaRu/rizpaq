from __future__ import annotations

import math
from datetime import date

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

from ui import skins

NEW_YEAR_SKINS = ("new_year_night", "new_year_frost")

AUTO_SKIN = "new_year_night"

SEASON_START_DAY = 25

SEASON_END_DAY = 7

_BULB_TOKENS = ("ACCENT", "ACCENT_LIGHT", "OK_GREEN", "WARN_ORANGE", "LINK")

_SNOWFLAKES = (
    (0.03, 0.30, 4.5, 150),
    (0.11, 0.72, 3.4, 120),
    (0.19, 0.22, 3.0, 110),
    (0.28, 0.62, 4.0, 140),
    (0.36, 0.18, 2.8, 100),
    (0.44, 0.78, 3.2, 120),
    (0.52, 0.34, 4.2, 140),
    (0.60, 0.70, 3.0, 110),
    (0.68, 0.24, 3.4, 120),
    (0.76, 0.66, 4.4, 150),
    (0.84, 0.30, 3.0, 110),
    (0.91, 0.74, 3.6, 130),
    (0.97, 0.26, 2.8, 100),
)


def is_new_year_skin(name: str = None) -> bool:
    return (name or skins.current_name()) in NEW_YEAR_SKINS


def _color(token: str, alpha: int = 255) -> QColor:
    value = QColor(skins.color(token))
    value.setAlpha(alpha)
    return value


def season_key(today: date = None):
    day = today or date.today()
    if day.month == 12 and day.day >= SEASON_START_DAY:
        return day.year
    if day.month == 1 and day.day <= SEASON_END_DAY:
        return day.year - 1
    return None


def apply_seasonal(cfg, today: date = None) -> bool:
    key = season_key(today)
    if key is None:
        return False
    seen = getattr(cfg, "new_year_year", 0) or 0
    if seen == key:
        return False
    cfg.new_year_year = key
    cfg.skin = AUTO_SKIN
    return True


class NewYearBar(QWidget):
    HEIGHT = 44
    TWINKLE_MS = 700

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(self.HEIGHT)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self.phase = 0
        self._timer = QTimer(self)
        self._timer.setInterval(self.TWINKLE_MS)
        self._timer.timeout.connect(self.advance)
        self.sync_visibility()

    def sync_visibility(self) -> None:
        self.setVisible(is_new_year_skin())
        self.update()

    def advance(self) -> None:
        self.phase = (self.phase + 1) % 360
        self.update()

    def is_animating(self) -> bool:
        return self._timer.isActive()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if is_new_year_skin():
            self._timer.start()
        self.update()

    def hideEvent(self, event) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event) -> None:
        if not is_new_year_skin():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        width = max(self.width(), 1)
        height = max(self.height(), 1)
        self._paint_snow(painter, width, height)
        self._paint_tree(painter, width, height)
        self._paint_garland(painter, width, height)
        painter.end()

    def _paint_snow(self, painter: QPainter, width: float, height: float) -> None:
        for fx, fy, radius, alpha in _SNOWFLAKES:
            x = width * fx
            y = height * fy
            color = _color("TEXT_MUTED_LIGHT", alpha)
            painter.setPen(QPen(color, 1.0))
            for arm in range(3):
                angle = math.pi * arm / 3.0
                dx = math.cos(angle) * radius
                dy = math.sin(angle) * radius
                painter.drawLine(
                    QPointF(x - dx, y - dy),
                    QPointF(x + dx, y + dy),
                )

    def _paint_tree(self, painter: QPainter, width: float, height: float) -> None:
        cx = width - 30.0
        base = height - 6.0
        painter.setPen(Qt.NoPen)

        painter.setBrush(QBrush(_color("STEEL_DARK")))
        painter.drawRect(QRectF(cx - 2.0, base - 4.0, 4.0, 4.0))

        painter.setBrush(QBrush(QColor(skins.color("OK_GREEN"))))
        painter.drawPath(self._triangle(cx, base - 3.0, 9.0, 10.0))
        painter.drawPath(self._triangle(cx, base - 11.0, 7.5, 9.0))
        painter.drawPath(self._triangle(cx, base - 19.0, 6.0, 8.0))

        painter.setBrush(QBrush(QColor(skins.color("ACCENT"))))
        self._star(painter, cx, base - 27.0, 4.0, 1.7)

    def _paint_garland(self, painter: QPainter, width: float, height: float) -> None:
        top = 6.0
        amplitude = 9.0
        period = max(120.0, width / 5.0)

        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(_color("BORDER"), 1.3))
        path = QPainterPath()
        steps = max(48, int(width / 8))
        for i in range(steps + 1):
            x = width * i / steps
            y = self._wire_y(x, top, amplitude, period)
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        painter.drawPath(path)

        span = max(width - 72.0, 1.0)
        count = max(3, int(span / 74.0))
        for i in range(count + 1):
            x = 8.0 + span * (i + 0.5) / (count + 1)
            y = self._wire_y(x, top, amplitude, period) + 3.0
            self._bulb(painter, x, y, _BULB_TOKENS[i % len(_BULB_TOKENS)], i)

    @staticmethod
    def _wire_y(x: float, top: float, amplitude: float, period: float) -> float:
        phase = (x / period) * math.pi
        return top + amplitude * (0.5 - 0.5 * math.cos(phase * 2.0))

    def _bulb(self, painter: QPainter, x: float, y: float,
              token: str, index: int) -> None:
        wave = 0.5 + 0.5 * math.sin(self.phase * 0.9 + index * 1.1)
        color = QColor(skins.color(token))
        glow = QRadialGradient(QPointF(x, y), 10.0)
        inner = QColor(color)
        inner.setAlpha(int(80 + 130 * wave))
        outer = QColor(color)
        outer.setAlpha(0)
        glow.setColorAt(0.0, inner)
        glow.setColorAt(1.0, outer)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(glow))
        painter.drawEllipse(QPointF(x, y), 9.0, 9.0)

        core = color.lighter(112) if wave > 0.55 else color
        painter.setBrush(QBrush(core))
        painter.drawEllipse(QPointF(x, y), 3.8, 3.8)

        painter.setBrush(QBrush(QColor(255, 255, 255, 190)))
        painter.drawEllipse(QPointF(x - 1.0, y - 1.2), 1.2, 1.2)

        painter.setBrush(QBrush(_color("STEEL_DARK")))
        painter.drawRect(QRectF(x - 1.4, y - 6.0, 2.8, 2.4))

    @staticmethod
    def _triangle(cx: float, bottom: float, half: float, tall: float) -> QPainterPath:
        path = QPainterPath()
        path.moveTo(cx, bottom - tall)
        path.lineTo(cx - half, bottom)
        path.lineTo(cx + half, bottom)
        path.closeSubpath()
        return path

    @staticmethod
    def _star(painter: QPainter, cx: float, cy: float,
              outer: float, inner: float) -> None:
        path = QPainterPath()
        for i in range(10):
            radius = outer if i % 2 == 0 else inner
            angle = -math.pi / 2.0 + i * math.pi / 5.0
            point = QPointF(
                cx + radius * math.cos(angle),
                cy + radius * math.sin(angle),
            )
            if i == 0:
                path.moveTo(point)
            else:
                path.lineTo(point)
        path.closeSubpath()
        painter.drawPath(path)
