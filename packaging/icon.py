"""Draws mpcnc_vision/assets/icon.png."""
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

SIZE = 1024
image = QImage(SIZE, SIZE, QImage.Format.Format_ARGB32)
image.fill(Qt.GlobalColor.transparent)
p = QPainter(image)
p.setRenderHint(QPainter.RenderHint.Antialiasing)
p.setPen(Qt.PenStyle.NoPen)
p.setBrush(QColor("#146865"))
p.drawRoundedRect(QRectF(40, 40, 944, 944), 200, 200)
p.setBrush(Qt.BrushStyle.NoBrush)
p.setPen(QPen(QColor("#62e4cc"), 56))
p.drawEllipse(QPointF(512, 512), 270, 270)
p.setPen(QPen(QColor("white"), 64, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
for dx, dy in ((1, 0), (0, 1)):
    p.drawLine(QPointF(512 - 370 * dx, 512 - 370 * dy), QPointF(512 + 370 * dx, 512 + 370 * dy))
p.setPen(Qt.PenStyle.NoPen)
p.setBrush(QColor("#e2483d"))
p.drawEllipse(QPointF(512, 512), 74, 74)
p.end()
image.save(str(Path(__file__).resolve().parents[1] / "mpcnc_vision" / "assets" / "icon.png"))
