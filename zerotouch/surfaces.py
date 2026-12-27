"""Scalable artwork and depth effects for the desktop interface."""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen,
    QPixmap, QRadialGradient,
)
from . import theme
from .theme import tone
from .season_desktop import seal
from PySide6.QtWidgets import QFrame, QPushButton


def gradient(start, end, light, dark):
    brush = QLinearGradient(start, end)
    brush.setColorAt(0, tone(light))
    brush.setColorAt(1, tone(dark))
    return brush


def glow(painter, center, radius, color):
    light = QRadialGradient(center, radius)
    light.setColorAt(0, color)
    light.setColorAt(1, Qt.transparent)
    painter.fillRect(QRectF(center.x()-radius, center.y()-radius, 2*radius, 2*radius), light)


def backdrop(widget):
    # Cache the diffuse light behind the glass, including during video playback.
    ratio = widget.devicePixelRatioF()
    canvas = QPixmap(widget.size() * ratio)
    canvas.setDevicePixelRatio(ratio)
    canvas.fill(tone(9))
    w, h = widget.width(), widget.height()
    with QPainter(canvas) as p:
        glow(p, QPointF(w*.08, 0), w*.74, tone(39, 90))
        glow(p, QPointF(w*.97, h*.76), w*.73, tone(54, 92))
        glow(p, QPointF(w*.5, h), w*.45, tone(44, 42))
        if theme.doomsday:
            p.setOpacity(.15)
            seal(p,QPointF(w*.78,0),min(w*.20,h*.31))
    return canvas


def brand_mark():
    mark = QPixmap(144, 144)
    mark.setDevicePixelRatio(3)
    mark.fill(Qt.transparent)
    with QPainter(mark) as p:
        p.setRenderHint(QPainter.Antialiasing)
        if theme.doomsday:
            glow(p,QPointF(24,24),24,tone(46,135))
            seal(p,QPointF(24,24),23,compact=True)
            return mark
        p.setBrush(gradient(QPointF(4, 2), QPointF(42, 46), 86, 59))
        p.setPen(QPen(tone(94, 150), 1))
        p.drawRoundedRect(QRectF(1, 1, 46, 46), 15, 15)
        path = QPainterPath(QPointF(14, 14))
        path.lineTo(34, 14)
        path.lineTo(14, 34)
        path.lineTo(34, 34)
        p.setPen(QPen(tone(15), 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        p.setPen(Qt.NoPen)
        p.setBrush(tone(98))
        p.drawEllipse(QPointF(34, 24), 2.6, 2.6)
    return mark


def icon(code, color=88):
    """Use the Windows system icon font at a high resolution for scaled displays."""
    pixmap = QPixmap(72, 72)
    pixmap.fill(Qt.transparent)
    with QPainter(pixmap) as p:
        font = QFont('Segoe MDL2 Assets')
        font.setPixelSize(64)
        p.setFont(font)
        p.setPen(tone(color))
        p.drawText(pixmap.rect(), Qt.AlignCenter, chr(code))
    return QIcon(pixmap)


class ControlDock(QFrame):
    """Paint opposing soft shadows behind the keys without offscreen effects."""
    def __init__(self):
        super().__init__()
        self.setObjectName('dock')

    def add_key(self, layout, button, code, color=91):
        button.theme_icon = (code,color)
        button.setIcon(icon(code, color))
        button.setIconSize(QSize(18, 18))
        button.setCursor(Qt.PointingHandCursor)
        button.pressed.connect(self.update)
        button.released.connect(self.update)
        layout.addWidget(button, 1)

    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            for button in self.findChildren(QPushButton):
                if not button.isVisible() or not button.isEnabled() or button.isDown():
                    continue
                bounds = QRectF(button.geometry())
                for offset, color in ((-2, tone(86, 8)), (3, tone(5, 26))):
                    p.setBrush(color)
                    key = bounds.translated(offset, offset)
                    for spread in range(6):
                        p.drawRoundedRect(key.adjusted(-spread, -spread, spread, spread),
                                          12+spread, 12+spread)


# Wrist, then the four landmarks of each finger from thumb to little finger.
_HAND = (
    (4, 67), (-23, 48), (-41, 26), (-56, 12), (-67, -4),
    (-28, 0), (-32, -26), (-36, -46), (-39, -63),
    (-5, -7), (-5, -37), (-5, -59), (-5, -78),
    (17, -3), (22, -31), (25, -51), (28, -66),
    (36, 8), (46, -11), (52, -26), (58, -39),
)


def draw_hand(p):
    glow(p, QPointF(), 149, tone(55, 46))
    p.setBrush(Qt.NoBrush)
    for radius, alpha in ((87, 60), (99, 40), (118, 22)):
        p.setPen(QPen(tone(76, alpha), 1))
        p.drawEllipse(QPointF(), radius, radius)
    p.save()
    for i in range(60):
        major = i % 5 == 0
        p.setPen(QPen(tone(79, 135 if major else 55), 1.5 if major else 1))
        p.drawLine(0, -103, 0, -112 if major else -107)
        p.rotate(6)
    p.restore()
    nodes = [QPointF(x, y) for x, y in _HAND]
    lines = QPainterPath()
    for chain in ((0,1,2,3,4), (0,5,9,13,17,0), (5,6,7,8), (9,10,11,12),
                  (13,14,15,16), (17,18,19,20)):
        lines.moveTo(nodes[chain[0]])
        for j in chain[1:]:
            lines.lineTo(nodes[j])
    p.setPen(QPen(tone(60, 27), 9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(lines)
    beam = gradient(QPointF(-36, -52), QPointF(45, 53), 88, 62)
    p.setPen(QPen(beam, 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(lines)
    p.setPen(Qt.NoPen)
    for i, node in enumerate(nodes):
        radius = 4.6 if i % 4 == 0 else 3.2
        p.setBrush(beam)
        p.drawEllipse(node, radius, radius)
        p.setBrush(tone(97))
        p.drawEllipse(node, radius*.55, radius*.55)


def draw_standby(p, rect, title, hint):
    """The empty view scales down to the minimum camera preview height."""
    w, h = rect.width(), rect.height()
    p.fillRect(rect, gradient(rect.topLeft(), rect.bottomRight(), 17, 11))
    center = QPointF(w*.5, h*.5)
    glow(p, QPointF(w*.5, h*.35), w*.43, tone(7, 175))
    glow(p, QPointF(w, h*.37), w*.37, tone(55, 64))
    p.setPen(QPen(tone(85, 32), 1.5, Qt.SolidLine, Qt.RoundCap))
    for x in range(20, int(w), 24):
        for y in range(20, int(h), 24):
            p.drawPoint(x, y)
    # Fine light trails fade out before the hand and its instructions.
    for right, tint in ((False, tone(60, 83)), (True, tone(78, 98))):
        p.save()
        if right:
            p.translate(w, 0)
            p.scale(-1, 1)
        fade = QLinearGradient(0, 0, w*.43, 0)
        fade.setColorAt(0, tint)
        tint.setAlpha(0)
        fade.setColorAt(1, tint)
        p.setPen(QPen(fade, 1))
        for i in range(26):
            t = i / 25
            wave = QPainterPath(QPointF(-2, h*(.28+.36*t)))
            wave.cubicTo(w*.16, h*(.94-.42*t), w*.25, h*(.08+.48*t), w*.44, h*.51)
            p.drawPath(wave)
        p.restore()
    compact = h < 280
    text_height = 58 if compact else 85
    scale = min((h-text_height-16)/240, w/410, 1.38)
    p.save()
    p.translate(center.x(), (h-text_height)*.5)
    p.scale(scale, scale)
    draw_hand(p)
    p.restore()
    top = (h-text_height+scale*240)*.5
    font = QFont('Segoe UI')
    font.setPixelSize(20 if compact else 28)
    font.setWeight(QFont.DemiBold)
    p.setFont(font)
    p.setPen(tone(98))
    p.drawText(QRectF(0, top, w, 29 if compact else 42), Qt.AlignCenter, title)
    font.setPixelSize(13 if compact else 15)
    font.setWeight(QFont.Normal)
    p.setFont(font)
    p.setPen(tone(81))
    p.drawText(QRectF(8, top+(29 if compact else 43), w-16, 24), Qt.AlignCenter, hint)
