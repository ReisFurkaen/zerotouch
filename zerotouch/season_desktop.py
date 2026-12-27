"""Transient Doomsday artwork. No display settings or desktop pixels are changed."""
from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication, QWidget


def seal(painter,center,radius,compact=False):
    """Engraved compass and four mirrored, forked runes in a double rim."""
    painter.save()
    painter.translate(center)
    painter.scale(radius/100.,radius/100.)
    painter.setRenderHint(QPainter.Antialiasing)
    rim = QPainterPath()
    for r in (96,79):
        rim.addEllipse(QPointF(),r,r)
    rune = QPainterPath()
    rune.moveTo(0,-72)
    for point in ((18,-24),(72,0),(18,24),(0,72),(-18,24),(-72,0),(-18,-24),(0,-72)):
        rune.lineTo(*point)
    rune.addEllipse(QPointF(),13,13)
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(QColor(148,225,184,210 if compact else 112),4 if compact else 1.1))
    painter.drawPath(rim)
    painter.drawPath(rune)
    painter.rotate(45)
    glyph = QPainterPath()
    glyph.moveTo(0,32)
    glyph.lineTo(0,73)
    for side in (-1,1):
        glyph.moveTo(0,58)
        glyph.lineTo(side*12,46)
        glyph.lineTo(side*12,36)
        glyph.moveTo(0,72)
        glyph.lineTo(side*7,65)
    for _ in range(4):
        painter.setPen(QPen(QColor(195,247,215,245 if compact else 185),5 if compact else 1.8,
                            Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        painter.drawPath(glyph)
        if not compact:
            painter.setPen(QPen(QColor(157,226,190,130),1.1))
            for step in range(-6,7):
                painter.save()
                painter.rotate(step*6.)
                painter.drawLine(QPointF(0,82),QPointF(0,92 if step%3==0 else 87))
                painter.restore()
            painter.drawArc(QRectF(-100,-100,200,200),64*16,52*16)
            painter.drawEllipse(QPointF(0,87),4,4)
        painter.rotate(90)
    painter.restore()


class _Veil(QWidget):
    def __init__(self,screen):
        super().__init__(None,Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_QuitOnClose,False)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        screen.geometryChanged.connect(self.setGeometry)
        self.fade = QPropertyAnimation(self,b'windowOpacity',self)
        self.fade.setDuration(480)
        self.fade.setStartValue(0.)
        self.fade.setEndValue(1.)
        self.fade.setEasingCurve(QEasingCurve.InOutSine)
        self.setWindowOpacity(0.)
        self.show()
        self.fade.start()

    def paintEvent(self,event):
        w,h = self.width(),self.height()
        radius = min(148.,min(w,h)*.125)
        with QPainter(self) as p:
            p.fillRect(self.rect(),QColor(2,9,6,23))
            for x in (0,w):
                for y in (0,h):
                    center = QPointF(x,y)
                    light = QRadialGradient(center,radius*1.42)
                    light.setColorAt(0.,QColor(6,26,20,123))
                    light.setColorAt(.48,QColor(12,65,43,84))
                    light.setColorAt(.7,QColor(54,138,98,44))
                    light.setColorAt(1.,Qt.transparent)
                    p.fillRect(QRectF(x-1.5*radius,y-1.5*radius,3*radius,3*radius),light)
                    seal(p,center,radius)


class DesktopEffect(QObject):
    def __init__(self,parent):
        super().__init__(parent)
        self.active = False
        self.windows = {}
        app = QApplication.instance()
        app.screenAdded.connect(self._add)
        app.screenRemoved.connect(self._remove)
        app.aboutToQuit.connect(self.stop)

    def _add(self,screen):
        if self.active and screen not in self.windows:
            self.windows[screen] = _Veil(screen)

    def _remove(self,screen):
        window = self.windows.pop(screen,None)
        if window is not None:
            window.fade.stop()
            window.hide()
            window.deleteLater()

    def start(self):
        self.active = True
        for screen in QApplication.screens():
            self._add(screen)

    def stop(self):
        self.active = False
        for screen in list(self.windows):
            self._remove(screen)
