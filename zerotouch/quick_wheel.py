"""Non-activating radial utility and cursor hold feedback."""
import math
import time
import win32api, win32con
from .theme import tone
from PySide6.QtCore import Qt, QTimer, QPoint, QRectF
from PySide6.QtGui import QPainter, QPen, QCursor, QRegion
from .i18n_widgets import QWidget
from .i18n_widgets import QPainter
from .i18n import tr

class HoldRing(QWidget):
    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.resize(44,44); self.value=0
    def display(self,value):
        self.value=value
        if 0<value<1:
            self.move(QCursor.pos()-QPoint(22,22)); self.show(); self.update()
        else: self.hide()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(tone(66, 65),3));p.drawEllipse(QRectF(5,5,34,34))
        p.setPen(QPen(tone(66),3,Qt.SolidLine,Qt.RoundCap));p.drawArc(QRectF(5,5,34,34),90*16,-int(360*16*self.value))

class QuickWheel(QWidget):
    labels=['Sağ tık','Klavye','Oynat / duraklat','Ses −','Ses +','Kopyala','Yapıştır','Masaüstü']
    def __init__(self,owner):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.WindowDoesNotAcceptFocus)
        self.owner=owner;self.resize(300,300);self.setAttribute(Qt.WA_TranslucentBackground);self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMask(QRegion(0,0,300,300,QRegion.Ellipse)-QRegion(86,86,128,128,QRegion.Ellipse))
        self.hover=-1;self.target=QCursor.pos();self.anchor=None;self.start_pos=None;self.last_sample=0
        self.ring=HoldRing();self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(25)
    def tick(self):
        worker=self.owner.worker
        if not worker or not worker.isRunning() or worker.tutorial_active:
            self.hide();self.ring.hide();self.last_sample=0;self.anchor=None;return
        sample=getattr(worker,'wheel_sample',None)
        if not worker.inputs.valid():
            self.hide()
            self.last_sample = getattr(worker,'wheel_serial',0)
            sample = None
        valid=sample and time.monotonic()-sample[0]<.25
        self.ring.display(sample[3] if valid else 0)
        if not valid:
            self.anchor=None
        elif sample[1]!=self.last_sample:
            self.last_sample=sample[1]
            if self.isVisible():self.hide();self.anchor=None
            else:
                self.move(QCursor.pos()-QPoint(150,150));self.show()
                self.anchor=sample[2];self.start_pos=self.pos()
        if valid and sample[2] is None:self.anchor=None
        if valid and self.anchor is not None and sample[2] is not None and self.isVisible():
            screen=self.screen().availableGeometry();point=sample[2]
            pos=self.start_pos+QPoint(int((point[0]-self.anchor[0])*screen.width()),int((point[1]-self.anchor[1])*screen.height()))
            self.move(max(screen.left(),min(pos.x(),screen.right()-self.width()+1)),max(screen.top(),min(pos.y(),screen.bottom()-self.height()+1)))
        point=self.mapFromGlobal(QCursor.pos());dx,dy=point.x()-150,point.y()-150
        inside=64<=math.hypot(dx,dy)<=150 and self.isVisible()
        self.hover=int(((math.atan2(dy,dx)+math.pi/2)%(2*math.pi))/(math.pi/4)) if inside else -1
        if not inside:self.target=QCursor.pos()
        self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        for i,label in enumerate(self.labels):
            p.setPen(QPen(tone(63, 80),1));p.setBrush(tone(38,235) if i==self.hover else tone(12, 205))
            p.drawPie(QRectF(2,2,296,296),(90-i*45)*16,-45*16)
            a=-math.pi/2+(i+.5)*math.pi/4;x=150+108*math.cos(a);y=150+108*math.sin(a)
            p.setPen(tone(94));p.drawText(QRectF(x-48,y-22,96,44),Qt.AlignCenter|Qt.TextWordWrap,label)
    def mousePressEvent(self,event):
        event.accept()
    def mouseReleaseEvent(self,event):
        if event.button()!=Qt.LeftButton or self.hover<0:return
        i=self.hover;worker=self.owner.worker
        if not worker or not worker.inputs.can_send():return
        if i==1:self.owner.toggle_keyboard();return
        if i==0:
            worker.inputs.perform(win32api.SetCursorPos,(self.target.x(),self.target.y()))
            worker.inputs.click(right=True)
            return
        keys={2:[0xB3],3:[0xAE],4:[0xAF],5:[0x11,ord('C')],6:[0x11,ord('V')],7:[0x5B,ord('M')]}[i]
        worker.inputs.chord(keys)
    def shutdown(self):
        self.timer.stop();self.ring.close();self.close()
