"""Zero: lightweight procedural desktop companion, no image assets."""
import math,time
from . import theme
from .season_art import companion_icon
from .theme import tone
from PySide6.QtCore import Qt, QTimer, QPoint, QRectF
from .app_storage import Settings as QSettings
from PySide6.QtGui import QPainter,QPen,QCursor,QRegion,QFont
from .i18n_widgets import QWidget,QLabel,QApplication
from .zero_menu import ZeroMenu
from .i18n_widgets import QPainter
from .i18n import tr

class Zero(QWidget):
    def __init__(self,owner):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.WindowDoesNotAcceptFocus)
        self.teaching=False;self.owner=owner;self.settings=QSettings('ZeroTouch','Zero')
        self.setAttribute(Qt.WA_TranslucentBackground);self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.resize(112,112);self.setMask(QRegion(9,9,94,94,QRegion.Ellipse))
        self.setToolTip(tr('Zero · Tıkla: yardımcı menü. Basılı tutup hareket ettir: taşı.'))
        self.bubble=QLabel(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.WindowDoesNotAcceptFocus|Qt.WindowTransparentForInput)
        self.bubble.setAttribute(Qt.WA_ShowWithoutActivating);self.bubble.setWordWrap(True);self.bubble.setFixedWidth(280)
        self.bubble.setObjectName('zeroBubble')
        self.insight=False;self.insight_until=0;self.insight_updated=0;self.menu=ZeroMenu(self)
        self.born=time.monotonic();self.until=0;self.state='hello';self.carry=False;self.press=None;self.dragged=False;self.look=[0.,0.];self.enabled=False;self.last_help=0;self.problem_since=None;self.last_message='';self.cal_until=0
        screen=QApplication.primaryScreen().availableGeometry();saved=self.settings.value('position',QPoint(screen.right()-140,screen.bottom()-165))
        self.move(saved if isinstance(saved,QPoint) else QPoint(screen.right()-140,screen.bottom()-165));self.clamp()
        self.timer=QTimer(self);self.timer.setInterval(33);self.timer.timeout.connect(self.tick)
        self.screen_reflow=QTimer(self);self.screen_reflow.setSingleShot(True);self.screen_reflow.timeout.connect(self.reflow_screen)
        app=QApplication.instance();app.screenAdded.connect(self.watch_screen);app.screenRemoved.connect(self.schedule_reflow)
        for display in app.screens():self.watch_screen(display)
        self.enable(self.settings.value('enabled',True,type=bool))
        if self.enabled:
            hint='Kamerayı aç, elini göster; tanışalım.'
            self.say('Merhaba, ben Zero.\n'+hint,'hello',7)
    def enable(self,value):
        self.enabled=value;self.settings.setValue('enabled',value)
        if value:self.show();self.timer.start()
        else:self.timer.stop();self.hide();self.bubble.hide();self.menu.hide();self.carry=False;self.insight=False;self.press=None
    def clamp(self):
        screen=QApplication.screenAt(self.pos()+QPoint(56,56)) or QApplication.primaryScreen();r=screen.availableGeometry()
        self.move(max(r.left(),min(self.x(),r.right()-111)),max(r.top(),min(self.y(),r.bottom()-111)))
    def watch_screen(self,display):
        display.availableGeometryChanged.connect(self.schedule_reflow)
        display.geometryChanged.connect(self.schedule_reflow)
        display.logicalDotsPerInchChanged.connect(self.schedule_reflow)
        self.schedule_reflow()
    def schedule_reflow(self,*args):self.screen_reflow.start(200)
    def reflow_screen(self):
        self.press=None;self.carry=False
        self.clamp();self.settings.setValue('position',self.pos())
        if self.bubble.isVisible():self.position_bubble()
        if self.menu.isVisible():self.menu.reposition()
    def say(self,text,state='guide',seconds=5):
        if not self.enabled:return
        now=time.monotonic()
        if not self.insight and text==self.last_message and now-getattr(self,'last_said_at',0)<30:return
        if state=='help' and now<self.until and self.state in ('happy','guide'):return
        self.last_said_at=now
        self.state=state;self.until=now+seconds;self.last_message=text
        self.bubble.setText(text);self.bubble.adjustSize();self.bubble.show();self.position_bubble()
    def position_bubble(self):
        display=QApplication.screenAt(self.pos()+QPoint(56,56)) or QApplication.primaryScreen()
        r=display.availableGeometry();self.bubble.setFixedWidth(min(280,max(100,r.width()-20)));self.bubble.adjustSize();x=self.x()-self.bubble.width()-10
        if x<r.left():x=self.x()+self.width()+10
        self.bubble.move(max(r.left(),min(x,r.right()-self.bubble.width()+1)),max(r.top(),min(self.y(),r.bottom()-self.bubble.height()+1)))
    def calibration(self,text):
        if self.teaching:return
        if text==self.last_message:return
        # Keep the instruction, but remove rapidly changing percentage text.
        parts=text.split(' • ');clean='\n'.join(p for p in parts if '%' not in p)
        if clean==self.last_message:self.until=time.monotonic()+3;return
        self.cal_until=time.monotonic()+4
        done='tamamlandı' in text or 'kaydedildi' in text or 'Doğrulandı' in text
        self.say(clean,'happy' if done else 'guide',6)
    def status(self,text):
        if self.teaching:return
        now=time.monotonic()
        if now<self.cal_until:return
        if any(word in text.lower() for word in ('hata','açılamadı')) and now-self.last_help>15:
            self.last_help=now;self.say('Bir sorun oluştu.\n'+text,'help',7);return
        problem=any(word in text.lower() for word in ('hata','açılamadı','el bekleniyor','dengeleniyor'))
        if problem:
            if self.problem_since is None:self.problem_since=now
            if now-self.problem_since>1.5 and now-self.last_help>15:
                self.last_help=now
                self.say('Elini net göremiyorum.\nElinin tamamını kameraya göster; birlikte devam edelim.','help',5)
        else:
            if self.problem_since is not None and now-self.problem_since>1.5 and self.state=='help':self.say('Tamam, buradayız.','happy',2)
            self.problem_since=None
    def tick(self):
        now=time.monotonic();point=QCursor.pos()
        if self.insight and now>=self.insight_until:
            self.insight=False;self.bubble.hide()
        if self.insight and not self.teaching and now>=self.cal_until and now-self.insight_updated>=.2:
            self.insight_updated=now;self.show_insight(now)
        delta=point-(self.pos()+QPoint(56,56))
        for i,value in enumerate((delta.x(),delta.y())):self.look[i]+=(max(-5,min(5,value/55))-self.look[i])*.12
        if now>self.until:self.bubble.hide();self.state='idle'
        self.timer.setInterval(33 if self.carry or now<self.until else 66)
        self.update()
    def paintEvent(self,event):
        t=time.monotonic()-self.born;p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.translate(56,56+math.sin(t*1.7)*1.2)
        moving=self.carry or self.press is not None
        tilt=math.sin(t*7)*5 if moving else self.look[0]*.7;p.rotate(tilt)
        sy=1+(.035*math.sin(t*9) if moving else .012*math.sin(t*2));p.scale(1/sy,sy)
        if theme.doomsday and not self.teaching:
            try:
                icon=companion_icon()
            except RuntimeError:
                icon=None
            if icon is not None:
                p.setRenderHint(QPainter.SmoothPixmapTransform)
                p.setBrush(tone(6))
                p.setPen(Qt.NoPen)
                p.drawEllipse(QRectF(-25,-26,50,45))
                p.setBrush(tone(90))
                for x in (-15,15):
                    p.drawEllipse(QRectF(x-2+self.look[0]*.45,-9+self.look[1]*.22,4,4))
                p.drawImage(QRectF(-39,-49,78,98),icon)
                p.end()
                return
        glow=self.state in ('hello','happy') and time.monotonic()<self.until
        if glow:
            for width,alpha in [(19,12),(14,22)]:p.setPen(QPen(tone(45, alpha),width));p.drawEllipse(QRectF(-35,-35,70,70))
        # Windows layered windows pass clicks through alpha=0 pixels.
        # Alpha 1/255 keeps the interior visually transparent but draggable.
        p.setBrush(tone(0, 1));p.setPen(QPen(tone(66),7,Qt.SolidLine,Qt.RoundCap));p.drawEllipse(QRectF(-35,-35,70,70))
        p.translate(self.look[0],self.look[1]);p.setPen(QPen(tone(98),4,Qt.SolidLine,Qt.RoundCap))
        blink=t%5.3>5.14
        for x in (-12,12):
            if self.state in ('hello','happy'):p.drawArc(QRectF(x-6,-5,12,12),0,180*16)
            elif blink:p.drawLine(QPoint(x-5,0),QPoint(x+5,0))
            else:
                p.setBrush(tone(98));p.setPen(Qt.NoPen);p.drawEllipse(QRectF(x-4,-9,8,16 if self.state!='help' else 12))
        if self.teaching:
            p.setBrush(Qt.NoBrush);p.setPen(QPen(tone(86),2.5))
            p.drawRoundedRect(QRectF(-23,-13,20,24),5,5);p.drawRoundedRect(QRectF(3,-13,20,24),5,5)
            p.drawLine(QPoint(-3,-3),QPoint(3,-3));p.drawLine(QPoint(-28,-7),QPoint(-23,-5));p.drawLine(QPoint(23,-5),QPoint(28,-7))
    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:self.press=event.globalPosition().toPoint();self.origin=self.pos();self.dragged=False
    def mouseMoveEvent(self,event):
        if self.press is not None:
            delta=event.globalPosition().toPoint()-self.press
            if delta.manhattanLength()>5:self.menu.hide();self.dragged=True;self.move(self.origin+delta);self.clamp();self.position_bubble()
    def mouseReleaseEvent(self,event):
        if event.button()!=Qt.LeftButton or self.press is None:return
        self.press=None;self.carry=False
        if self.dragged:
            self.settings.setValue('position',self.pos());self.say('Burayı sevdim.','happy',1.5)
        else:self.menu.toggle()
    def toggle_insight(self):
        self.insight=not self.insight;self.insight_until=time.monotonic()+60
        if self.insight:self.show_insight(time.monotonic())
        else:self.bubble.hide();self.until=0
    def show_insight(self,now):
        worker=self.owner.worker
        data=getattr(worker,'insight_hands',None) if worker and worker.isRunning() else None
        lines=['NE GÖRDÜM? · 60 saniyelik görünüm']
        if not worker or not worker.isRunning():lines.append('Kamera kapalı. Kamerayı açınca algımı burada görebilirsin.')
        elif not data or now-data[0]>.4:lines.append('Güncel el ölçümü yok. Elinin tamamını kameraya göster.')
        else:
            for name,description,profile in data[1]:
                fingers,thumb,ratio=description
                if ratio<=profile['pinch_close']:pose='Kıskaç kapalı'
                elif ratio<profile['pinch_open']:pose='Kıskaç geçiş bölgesinde'
                elif not any(fingers):pose='Yumruk'
                elif all(fingers) and thumb:pose='Açık el'
                elif fingers[0] and not any(fingers[1:]):pose='Yalnız işaret açık'
                elif all(fingers[:2]) and not any(fingers[2:]):pose='İşaret ve orta açık'
                elif not thumb:pose='Başparmak bükülü'
                else:pose='Ara parmak pozu'
                lines.append(('Sağ' if name=='Right' else 'Sol')+' el: '+pose)
            if not data[1]:lines.append('El görünmüyor.')
            status=getattr(worker,'insight_status',None)
            if status and now-status[0]<1.:lines.append('Kontrol: '+status[1])
            lines.append('Poz görmek, komutun çalıştığı anlamına gelmez.')
        self.say('\n'.join(lines),'guide',.5)
    def hideEvent(self,event):
        self.menu.hide();self.bubble.hide();self.press=None
        super().hideEvent(event)
    def shutdown(self):
        self.settings.setValue('position',self.pos());self.timer.stop();self.menu.close();self.bubble.close();self.close()
