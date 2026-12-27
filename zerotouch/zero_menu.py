"""A small non-activating helper ring for Zero."""
import math
from .theme import tone
from PySide6.QtCore import Qt,QPoint,QRectF
from PySide6.QtGui import QPainter,QPen,QRegion
from .i18n_widgets import QWidget,QApplication
from .i18n_widgets import QPainter
from .i18n import tr
class ZeroMenu(QWidget):
    labels=['Ne gördün?','Duraklat','Devam et','İşlem tekerleği','Zero Akademisi','Ayarlar']
    def __init__(self,zero):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.WindowDoesNotAcceptFocus)
        self.zero=zero;self.hover=-1;self.pressed=-1;self.resize(320,320)
        self.setAttribute(Qt.WA_TranslucentBackground);self.setAttribute(Qt.WA_ShowWithoutActivating);self.setMouseTracking(True)
        self.setMask(QRegion(0,0,320,320,QRegion.Ellipse)-QRegion(98,98,124,124,QRegion.Ellipse))
    def toggle(self):
        if self.isVisible():self.hide();return
        self.reposition()
        self.show();self.raise_();self.zero.raise_()
    def reposition(self):
        pos=self.zero.pos()+QPoint(56-160,56-160);r=(QApplication.screenAt(self.zero.pos()+QPoint(56,56)) or QApplication.primaryScreen()).availableGeometry()
        self.move(max(r.left(),min(pos.x(),r.right()-319)),max(r.top(),min(pos.y(),r.bottom()-319)))
    def hit(self,pos):
        dx,dy=pos.x()-160,pos.y()-160
        return int(((math.atan2(dy,dx)+math.pi/2)%(2*math.pi))/(math.pi/3)) if 62<=math.hypot(dx,dy)<=160 else -1
    def mouseMoveEvent(self,event):self.hover=self.hit(event.position());self.update()
    def leaveEvent(self,event):self.hover=-1;self.update()
    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:self.pressed=self.hit(event.position())
    def mouseReleaseEvent(self,event):
        if event.button()!=Qt.LeftButton:return
        index=self.hit(event.position())
        if index<0 or index!=self.pressed:return
        self.pressed=-1;self.hide();owner=self.zero.owner
        if index==0:self.zero.toggle_insight()
        elif index==1:
            if owner.worker and owner.worker.isRunning():owner.pause_control();self.zero.say('Kontrolü duraklatma isteğini ilettim.','guide',2)
            else:self.zero.say('Kamera zaten kapalı.','guide',2)
        elif index==2:
            if owner.worker and owner.worker.isRunning():owner.enable_control()
            else:self.zero.say('Önce kamerayı açalım.','guide',3)
        elif index==3:
            if owner.worker and owner.worker.isRunning():
                wheel=owner.quick_wheel;wheel.anchor=None;wheel.move(self.pos());wheel.show()
            else:self.zero.say('İşlem tekerleği için önce kamerayı aç.','guide',3)
        elif index==4:owner.start_tutorial()
        else:
            owner.showNormal();owner.raise_();owner.activateWindow()
            for i in range(owner.tabs.count()):
                if owner.tabs.tabText(i)=='Ayarlar':owner.tabs.setCurrentIndex(i)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        for i,label in enumerate(self.labels):
            if i==0 and self.zero.insight:label='Görünümü kapat'
            p.setPen(QPen(tone(58, 90),1));p.setBrush(tone(37, 225) if i==self.hover else tone(11, 220))
            p.drawPie(QRectF(2,2,316,316),(90-i*60)*16,-60*16)
            a=-math.pi/2+(i+.5)*math.pi/3;x=160+113*math.cos(a);y=160+113*math.sin(a)
            p.setPen(tone(96));p.drawText(QRectF(x-47,y-25,94,50),Qt.AlignCenter|Qt.TextWordWrap,label)
