"""A bounded, non-blocking illustrated introduction with Zero."""
import math,time
from .theme import tone
from PySide6.QtCore import Qt,QTimer,QPointF,QRectF
from PySide6.QtGui import QPainter,QPen,QFontMetricsF,QPainterPath
from .i18n_widgets import QDialog,QVBoxLayout,QLabel,QPushButton,QHBoxLayout,QProgressBar,QWidget
from .i18n_widgets import QPainter
from .i18n import tr
from .version import VERSION
class HandGuide(QWidget):
    def __init__(self):
        super().__init__();self.pose='open';self.setMinimumHeight(170);self.phase=0
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.translate(self.width()/2,110)
        pose=self.pose;t=self.phase
        if pose=='ui':
            p.setPen(QPen(tone(66),3));p.setBrush(Qt.NoBrush);p.drawRoundedRect(QRectF(-100,-65,200,110),12,12)
            for y in (-40,-10,20):p.drawLine(QPointF(-70,y),QPointF(65,y))
            return
        if pose in ('drag','index'):p.translate(math.sin(t*2)*25,0)
        if pose=='two':p.translate(0,math.sin(t*2)*12)
        for offset in ([-65,65] if pose=='stop' else [0]):
            p.save();p.translate(offset,0);p.setPen(QPen(tone(66),8,Qt.SolidLine,Qt.RoundCap));p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(-31,-30,62,62),16,16)
            extended=[True]*4
            if pose in ('fist','stop'):extended=[False]*4
            elif pose=='index':extended=[True,False,False,False]
            elif pose=='two':extended=[True,True,False,False]
            for i,x in enumerate((-25,-8,9,26)):
                end=QPointF(x,-(75 if i in (1,2) else 65)) if extended[i] else QPointF(x,-12)
                if i==0 and pose in ('pinch','drag'):end=QPointF(-43,-44)
                p.drawLine(QPointF(x,-25),end)
                p.setPen(QPen(tone(96),3));p.drawPoint(end);p.setPen(QPen(tone(66),8,Qt.SolidLine,Qt.RoundCap))
            thumb=QPointF(-55,-5)
            if pose in ('pinch','drag'):thumb=QPointF(-43,-14-30*(.5+.5*math.sin(t*2)))
            elif pose in ('thumb','fist','stop'):thumb=QPointF(-10,5+math.sin(t*2)*5)
            p.drawLine(QPointF(-28,20),thumb);p.drawLine(QPointF(-20,30),QPointF(-20,48));p.drawLine(QPointF(20,30),QPointF(20,48));p.restore()
# Full-screen scene: no elapsed-time advancement.
LESSONS=[
('move','Hadi beni takip et!','Sağ işaret parmağınla mavi imleci üzerime getir.'),
('drag','Tut ve taşı','İki elini göster. Sağ işaret parmağınla imleci üzerime getir. Sağ kıskacı tutarak beni halkaya taşı ve bırak.'),
('click','Hoş geldin!','Sağ elinle imleci Harika düğmesine getir; sol elinle kıskacı kapatıp bırak.'),
('scroll','Biraz aşağı bakalım','Sol işaret ve orta parmağını uzat, diğerlerini kapat. Kartın son maddesini görmek için elini aşağı hareket ettir.'),
('resize','İki elinle biraz büyüt!','İki elini kullanıp beni biraz büyütebilir misin? İki kıskacı kapat, ellerini ayır ve bırak.'),
('stop','Acil fren','Süper! Şimdi kontrolü anında durdurmayı öğrenelim. İki elini yumruk yap ve 1 saniye bekle.'),
('camera','Kamera','İşte kontrolü başlatan istasyon. Kamerayı buradan başlatırsın, gerisi ellerine kalmış!'),
('gestures','Jestler','Hangi hareketin ne işe yaradığını unutursan kılavuzun burada.'),
('editor','Jest editörü','İleride kendi özel hareketlerini tanımlamak istersen burası senin atölyen.'),
('settings','Ayarlar','Burayı biraz kurcalayabilirsin. Fazla bozmamaya dikkat et.')]
class Tutorial(QDialog):
    def __init__(self,owner):
        super().__init__(owner,Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.owner=owner;self.setModal(False);self.setWindowTitle(tr('Zero Akademisi'));self.setMouseTracking(True)
        self.index=0;self.completed=0;self.skipped=0;self.cleaned=False;self.finished_scene=False;self.outro_at=None;self.outro_handoff=False
        self.born=time.monotonic();self.intro=0;self.intro_at=self.born;self.entry_at=self.born;self.display_pos=QPointF(.5,.5);self.display_size=1.;self.success_until=0;self.sample_time=0;self.hold=None;self.phase=0;self.origin=None;self.distance=None;self.grew=False;self.shrank=False;self.amount=0
        self.zpos=QPointF(.48,.56);self.size=1.;self.feedback='Kamera hazırlanıyor…';self.shot=None;self.pointer=None;self.scroll_amount=0.;self.intro_hand_since=None;self.glasses=1.
        self.previous_tab=owner.tabs.currentIndex();self.zero_visible=owner.zero.enabled;self.old_preview=owner.preview.isChecked();self.old_dry=owner.keyboard.dry_run
        self.was_running=bool(owner.worker and owner.worker.isRunning())
        if not self.was_running:owner.preview.setChecked(True);owner.begin()
        self.worker=owner.worker;self.worker.enter_tutorial();owner.keyboard.dry_run=True
        owner.zero.teaching=True;owner.zero.hide();owner.zero.bubble.hide();owner.zero.timer.stop()
        owner.quick_wheel.hide();owner.quick_wheel.timer.stop()
        self.guide=HandGuide();self.guide.setParent(self);self.guide.setAttribute(Qt.WA_TransparentForMouseEvents);self.guide.setStyleSheet('background:transparent;');self.guide.setAttribute(Qt.WA_TranslucentBackground)
        self.skip=QPushButton('Bu aşamayı atla',self);self.skip.clicked.connect(self.skip_step)
        self.exit_button=QPushButton('Eğitimden çık · Esc',self);self.exit_button.clicked.connect(self.reject)
        self.cont=QPushButton('Anladım, devam',self);self.cont.clicked.connect(self.confirm)
        self.finished.connect(self.cleanup);self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(33)
        self.enter();self.guide.hide();self.skip.hide();self.cont.hide();self.exit_button.hide();self.setWindowOpacity(0.);self.showFullScreen()
    def accept(self):
        self.start_outro(QDialog.Accepted)
    def reject(self):
        self.start_outro(QDialog.Rejected)
    def closeEvent(self,event):
        if self.cleaned:event.accept()
        else:self.reject();event.ignore()
    def force_close(self):
        self.cleanup(QDialog.Rejected)
        super().done(QDialog.Rejected)
    def start_outro(self,result):
        if self.cleaned or self.outro_at is not None:return
        self.outro_result=result;self.outro_at=time.monotonic()
        self.outro_start=QPointF(self.width()*(.79 if self.index>=6 and not self.finished_scene else self.display_pos.x()),self.height()*self.display_pos.y())
        self.outro_scale=self.display_size
        self.outro_target=QPointF(self.mapFromGlobal(self.owner.zero.pos()))+QPointF(56,56)
        self.owner.tabs.setCurrentIndex(self.previous_tab)
        self.worker.commands.put('pause')
        for widget in (self.guide,self.skip,self.cont,self.exit_button):widget.hide()
        self.setWindowOpacity(1.)
    def outro_tick(self,now):
        age=now-self.outro_at
        move=self.ease((age-1.)/1.6)
        self.display_size=self.outro_scale+(35/42/1.65-self.outro_scale)*move
        if age>=2.6 and not self.outro_handoff:
            self.outro_handoff=True
            zero=self.owner.zero;zero.teaching=False;zero.carry=False;zero.press=None
            if self.zero_visible:
                zero.state='happy';zero.until=now+4;zero.show();zero.timer.start();zero.raise_()
        self.setWindowOpacity(1.-self.ease((age-2.6)/1.4))
        self.update()
        if age>=4.:super().done(self.outro_result)
    def enter(self):
        self.entry_at=time.monotonic()
        self.phase=0;self.hold=None;self.origin=None;self.distance=None;self.amount=0;self.grew=self.shrank=False;self.size=1.;self.zpos=QPointF(.48,.56);self.shot=None
        self.feedback='Gösterilen hareketi dene. Acelemiz yok.'
        self.pointer=None;self.scroll_amount=0.
        if self.index in (0,1):self.zpos=QPointF(.25,.5)
        if self.index>=len(LESSONS):
            self.finished_scene=True;self.finish_sample_at=None;self.cont.setText('Düğmeyle bitir');self.cont.show();self.skip.hide();self.guide.hide();return
        self.cont.setVisible(self.index>=6);self.guide.setVisible(self.index<6)
        self.guide.pose={'move':'index','click':'pinch','resize':'pinch','scroll':'two','stop':'stop'}.get(LESSONS[self.index][0],LESSONS[self.index][0])
        if self.index>=6:
            tab=['Kamera','Jestler','Jest editörü','Ayarlar'][self.index-6]
            for i in range(self.owner.tabs.count()):
                if self.owner.tabs.tabText(i)==tab:self.owner.tabs.setCurrentIndex(i)
            QTimer.singleShot(50,self.capture_ui)
    def capture_ui(self):
        if not self.cleaned:self.shot=self.owner.grab();self.update()
    def confirm(self):
        if self.finished_scene:self.accept()
        elif self.index>=6:self.pass_step()
    def skip_step(self):
        if self.success_until:return
        self.skipped+=1;self.index+=1;self.enter()
    def pass_step(self):
        if self.success_until:return
        self.completed+=1;self.success_until=time.monotonic()+1.;self.feedback='İşte bu! Bir sonraki maceraya…'
    def resizeEvent(self,event):
        w,h=self.width(),self.height();self.exit_button.setGeometry(w-220,24,196,42);self.skip.setGeometry(30,h-65,190,42);self.cont.setGeometry(w-250,h-65,220,42)
        self.guide.setGeometry(w-300,180,260,180)
    def tick(self):
        now=time.monotonic()
        if self.outro_at is not None:self.outro_tick(now);return
        self.guide.phase=now-self.born;self.guide.update()
        if self.intro<5:
            elapsed=now-self.intro_at
            if self.intro==0:
                self.setWindowOpacity(self.ease(elapsed/1.2))
                ready=elapsed>=1.2
            elif self.intro==1:ready=elapsed>=8.
            elif self.intro==2:
                visual=self.visual()
                if visual and visual[2]:
                    if self.intro_hand_since is None:self.intro_hand_since=now
                else:self.intro_hand_since=None
                ready=elapsed>=3.5 and self.intro_hand_since is not None and now-self.intro_hand_since>=1.
            elif self.intro==3:
                visual=self.visual();ready=elapsed>=4 and visual is not None and bool(visual[2])
            else:ready=elapsed>=2.5
            self.exit_button.setVisible(self.intro>=1)
            if ready:
                self.intro+=1;self.intro_at=now
                if self.intro==5:self.entry_at=now;self.guide.show();self.skip.show()
            self.update();return
        target=self.zpos
        self.display_pos+=(target-self.display_pos)*.14;self.display_size+=(self.size-self.display_size)*.12
        self.guide.setVisible(self.index<6 and not self.finished_scene and not self.success_until)
        if self.success_until:
            if now>=self.success_until:self.success_until=0;self.index+=1;self.enter()
            self.update();return
        if self.finished_scene:
            sample=getattr(self.worker,'tutorial_sample',None)
            if not sample or now-sample[0]>.35 or not self.worker.isRunning():
                self.hold=None;self.amount=0;self.finish_sample_at=None
            elif sample[0]!=self.finish_sample_at:
                stamp,rd,ld=sample[:3]
                if self.finish_sample_at is not None and stamp-self.finish_sample_at>.35:self.hold=None
                self.finish_sample_at=stamp
                if stamp>=self.entry_at and rd and ld and not any(rd[0]) and not any(ld[0]):
                    if self.hold is None:self.hold=stamp
                    self.amount=min(1.,stamp-self.hold)
                    if self.amount>=1.:self.accept();return
                else:self.hold=None;self.amount=0
            self.update();return
        if now-self.entry_at<2.4:
            age=now-self.entry_at
            if self.index==1 and age>1.4:self.zpos=QPointF(.25+math.sin(age*2.8)*.04,.5)
            elif self.index==4:self.size=1.+math.sin(age*3)*.25
            elif self.index==3:self.scroll_amount=max(0.,math.sin(age)*40)
            self.feedback='Önce beni izle… Sonra sıra sende.';self.update();return
        sample=getattr(self.worker,'tutorial_sample',None)
        if not self.worker.isRunning():self.feedback='Kamera çalışmıyor. Eğitimden çıkıp kamera ayarını kontrol edebilirsin.'
        elif not sample or now-sample[0]>.35:
            self.feedback='Elinin tamamını kameraya göster.';self.hold=None;self.phase=0;self.origin=None;self.amount=0;self.pointer=None;self.grew=self.shrank=False
        elif sample[0]!=self.sample_time:
            self.sample_time=sample[0];self.evaluate(sample,now)
        self.update()
    def evaluate(self,s,now):
        _,rd,ld,point,left,profile,lp=s
        if not rd:self.phase=0;self.hold=None;self.origin=None;self.pointer=None;return
        fingers,thumb,ratio=rd;closed=ratio<=profile['pinch_close'];opened=ratio>=profile['pinch_open'];kind=LESSONS[self.index][0]
        self.pointer=QPointF(max(.025,min(.975,(point[0]-.25)/.5)),max(.06,min(.9,(point[1]-.22)/.48)))
        if kind in ('drag','click','scroll'):
            if not ld or left is None:
                self.phase=0;self.origin=None;self.feedback='Sağ elin imleci yönetir. Sol elini de kameraya göster.';return
            if kind=='click':
                closed=ld[2]<=lp['pinch_close'];opened=ld[2]>=lp['pinch_open']
        cursor=QPointF(self.pointer.x()*self.width(),self.pointer.y()*self.height())
        self.feedback='Seni görüyorum. Hareketi rahatça tamamla.'
        if kind=='move':
            hit=fingers[0] and math.hypot(self.pointer.x()-.25,(self.pointer.y()-.5)*self.height()/self.width())<85/self.width()
            if not hit:self.hold=None;self.amount=0
            else:
                if self.hold is None:self.hold=now
                self.amount=min(1,(now-self.hold)/.4)
                if self.amount>=1:self.pass_step()
        elif kind in ('drag','click'):
            if self.phase==0 and opened:self.phase=1
            elif self.phase==1 and closed:
                near=math.hypot(cursor.x()-self.display_pos.x()*self.width(),cursor.y()-(self.display_pos.y()*self.height()+math.sin((now-self.born)*2)*4))<=46*self.display_size*1.65+10
                if (kind=='drag' and near) or (kind=='click' and self.card_button().contains(cursor)):
                    self.phase=2;self.origin=QPointF(self.pointer);self.hold=now;self.drag_start=QPointF(self.display_pos)
                else:self.feedback='Önce mavi işareti hedefin üzerine getir.'
            elif self.phase==2:
                if kind=='drag' and not opened:
                    self.zpos=QPointF(max(.08,min(.8,self.drag_start.x()+(self.pointer.x()-self.origin.x()))),max(.28,min(.7,self.drag_start.y()+(self.pointer.y()-self.origin.y()))))
                if opened:
                    hit=(math.hypot((self.zpos.x()-.61)*self.width(),(self.zpos.y()-.5)*self.height())<85) if kind=='drag' else self.card_button().contains(cursor)
                    if hit and now-self.hold>=.06:
                        if kind=='drag':self.zpos=QPointF(.61,.5)
                        self.pass_step()
                    else:self.phase=1;self.feedback='Hedefin içinde bırakmayı deneyelim.'
        elif kind=='scroll':
            match=all(ld[0][:2]) and not any(ld[0][2:])
            if not match:self.origin=None;return
            if self.origin is None:self.origin=left
            self.scroll_amount=max(0,min(200.,self.scroll_amount+(left[1]-self.origin[1])*1600));self.origin=left
            if self.scroll_amount>=170:self.pass_step()
        elif kind=='resize':
            if not ld or left is None:self.phase=0;self.feedback='İki el de görünmeli. Sol elini görüntünün solunda göster.';return
            both=closed and ld[2]<=lp['pinch_close']
            if self.phase==0 and opened and ld[2]>=lp['pinch_open']:self.phase=1
            if self.phase==1 and both:self.phase=2;self.distance=max(.06,math.dist(point,left))
            if self.phase==2:
                if both:self.size=max(.65,min(1.8,math.dist(point,left)/self.distance));self.grew|=self.size>=1.3
                if opened and ld[2]>=lp['pinch_open']:
                    if self.grew:self.pass_step()
                    else:self.phase=0
        elif kind=='stop':
            if ld and not any(fingers) and not any(ld[0]):
                if self.hold is None:self.hold=now
                self.amount=min(1,now-self.hold)
                if self.amount>=1:
                    self.worker.commands.put('pause');self.pass_step();self.feedback='Duraklatıldı'
            else:self.hold=None;self.amount=0
        elif self.index>=6:
            if self.phase==0 and opened:self.phase=1
            elif self.phase==1 and closed:self.phase=2
            elif self.phase==2 and opened:self.pass_step()
    def card_rect(self):
        return QRectF(self.width()*.19,self.height()*.3,self.width()*.39,self.height()*.39)
    def card_button(self):
        r=self.card_rect();return QRectF(r.center().x()-90,r.bottom()-65,180,45)
    def draw_card(self,p):
        r=self.card_rect();p.save();p.setPen(QPen(tone(28),1));p.setBrush(tone(12));p.drawRoundedRect(r,20,20)
        p.setPen(tone(97));p.drawText(r.adjusted(20,15,-20,-15),Qt.AlignTop|Qt.AlignHCenter,'Hoş Geldin Kartı')
        if LESSONS[self.index][0]=='click':
            button=self.card_button();p.setBrush(tone(37));p.setPen(Qt.NoPen);p.drawRoundedRect(button,12,12);p.setPen(tone(100));p.drawText(button,Qt.AlignCenter,'Harika')
        else:
            area=r.adjusted(22,60,-22,-15);area.setHeight(min(180.,area.height()));p.setClipRect(area)
            for i,text in enumerate(('1. Görüntün bilgisayarında kalır.','2. Jestlerini kendine göre ayarlayabilirsin.','3. İki yumrukla kontrolü duraklatabilirsin.')):
                p.drawText(QRectF(area.x(),area.y()+i*110-self.scroll_amount,area.width(),90),Qt.TextWordWrap,text)
        p.restore()
    @staticmethod
    def ease(value):
        value=max(0.,min(1.,value));return value*value*(3-2*value)
    def visual(self):
        value=getattr(self.worker,'tutorial_visual',None)
        return value if value and time.monotonic()-value[0]<.5 else None
    def camera_scene(self,p,target,opacity=1.,marks=1.):
        visual=self.visual()
        p.save();p.setOpacity(opacity)
        if visual:
            image=visual[1];scale=min(target.width()/image.width(),target.height()/image.height())
            fitted=QRectF(0,0,image.width()*scale,image.height()*scale);fitted.moveCenter(target.center());target=fitted
            clip=QPainterPath();clip.addRoundedRect(target,18,18);p.setClipPath(clip)
            p.drawImage(target,image)
            p.setOpacity(opacity*marks)
            edges=((0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),(5,9),(9,10),(10,11),(11,12),(9,13),(13,14),(14,15),(15,16),(13,17),(0,17),(17,18),(18,19),(19,20))
            for hand in visual[2]:
                pts=[QPointF(target.x()+x*target.width(),target.y()+y*target.height()) for x,y in hand]
                p.setPen(QPen(tone(66),1.5))
                for a,b in edges:p.drawLine(pts[a],pts[b])
                p.setPen(Qt.NoPen);p.setBrush(tone(95))
                for point in pts:p.drawEllipse(point,3.,3.)
        else:
            p.fillRect(target,tone(9));p.setPen(tone(79))
            p.drawText(target,Qt.AlignCenter,'Kameranı bekliyorum…\nBağlantıyı kontrol edebilirsin. Esc ile çıkış.')
        p.restore()
    def caption(self,p,title,detail,y,opacity=1.,scale=1.):
        p.save();p.setOpacity(opacity);font=p.font();font.setPointSizeF(25*scale);font.setBold(True);p.setFont(font);p.setPen(tone(97))
        p.drawText(QRectF(50,y,self.width()-100,60),Qt.AlignCenter|Qt.TextWordWrap,title)
        font.setPointSizeF(15*scale);font.setBold(False);p.setFont(font);p.setPen(tone(100))
        p.drawText(QRectF(self.width()*.15,y+65,self.width()*.7,80),Qt.AlignHCenter|Qt.TextWordWrap,detail);p.restore()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);w,h=self.width(),self.height();now=time.monotonic();t=now-self.born
        p.fillRect(self.rect(),tone(2))
        if self.outro_at is not None:
            age=now-self.outro_at;u=self.ease((age-1.)/1.6)
            point=self.outro_start+(self.outro_target-self.outro_start)*u
            if not self.outro_handoff:self.draw_zero(p,point.x(),point.y(),t)
            self.caption(p,'Ben buradayım.','İhtiyacın olduğunda köşede olacağım.',h*.22,1-self.ease((age-1.8)/1.2))
            return
        if self.intro<5:
            age=now-self.intro_at;fade=self.ease(age/.9)
            if self.intro==0:return
            if self.intro==1:
                morph=self.ease((age-1.1)/1.7)
                font=p.font();font.setPointSize(48);font.setBold(False);p.setFont(font);fm=QFontMetricsF(font)
                start=(w-fm.horizontalAdvance('ZeroTouch'))/2;baseline=h*.45
                ox=start+fm.horizontalAdvance('Zer')+fm.horizontalAdvance('o')/2
                oy=baseline-fm.xHeight()/2
                p.setPen(tone(97));p.setOpacity(fade*(1-morph))
                p.drawText(QPointF(start,baseline),'Zer');p.drawText(QPointF(start+fm.horizontalAdvance('Zero'),baseline),'Touch')
                center=QPointF(ox+(w*.5-ox)*morph,oy+(h*.43-oy)*morph)
                # The letter itself becomes the ring: no fade-out / separate spawn.
                radius=fm.xHeight()/2+(42*1.65-fm.xHeight()/2)*morph
                color=tone(round(97-33*morph))
                p.setOpacity(fade);p.setPen(QPen(color,4+(8*1.65-4)*morph));p.setBrush(Qt.NoBrush)
                p.drawEllipse(center,radius,radius)
                self.glasses=self.ease((age-3.)/.9)
                old_size=self.display_size;self.display_size=radius/(42*1.65)
                self.intro_face_opacity=morph
                self.draw_zero(p,center.x(),center.y(),t,face_only=True)
                self.display_size=old_size;p.setOpacity(1.)
                self.caption(p,'Selam! Ben Zero.','Artık bilgisayarını ellerinle kontrol edebilirsin. Yemek yerken, film izlerken veya sunum yaparken fare yerine ellerini kullanabilirsin.',h*.68,self.ease((age-3.)/.8))
            else:
                large=QRectF(w*.5-min(w*.52,h*.62*4/3)/2,h*.14,min(w*.52,h*.62*4/3),min(w*.52*3/4,h*.62))
                if self.intro==4:
                    u=self.ease(age/2.5);small=QRectF(w-310,h-310,280,210)
                    target=QRectF(large.x()+(small.x()-large.x())*u,large.y()+(small.y()-large.y())*u,large.width()+(small.width()-large.width())*u,large.height()+(small.height()-large.height())*u)
                else:target=large
                self.camera_scene(p,target,fade if self.intro==2 else 1.,self.ease(age/1.4) if self.intro==3 else (1. if self.intro==4 else 0.))
                self.glasses=1.;self.draw_zero(p,w*(.5+.34*fade if self.intro==2 else .84),h*.45,t)
                if self.intro==2:self.caption(p,'Bu sensin.','Ellerini kameraya göster; seni nasıl gördüğümü göstereyim.',h*.78,fade)
                elif self.intro==3:self.caption(p,'Ellerini böyle görüyorum.','Her elindeki 21 noktayı takip ediyorum. Görüntün bilgisayarında işleniyor; bu görüntüyü internete göndermiyoruz.',h*.78,fade)
                else:self.caption(p,'Şimdi ilk hareketimizi yapalım.','Ben göstereceğim. Sen hazır olduğunda denersin.',h*.75,fade)
            return
        enter=self.ease((now-self.entry_at)/.9);out=self.ease((self.success_until-now)) if self.success_until else 1.
        p.setOpacity(enter)
        if self.shot and not self.finished_scene:
            bounds=QRectF(w*.08,h*.2,w*.6,h*.5)
            ratio=min(1.,bounds.width()/self.shot.width(),bounds.height()/self.shot.height())
            target=QRectF(0,0,self.shot.width()*ratio,self.shot.height()*ratio)
            target.moveCenter(bounds.center())
            p.drawPixmap(target,self.shot,QRectF(self.shot.rect()))
        if not self.finished_scene and self.index<6:
            kind=LESSONS[self.index][0]
            if kind=='drag':
                p.setBrush(Qt.NoBrush);p.setPen(QPen(tone(66),3,Qt.DashLine));p.drawEllipse(QPointF(w*.61,h*.5),85,85)
            if kind in ('click','scroll'):self.draw_card(p)
            if self.pointer is not None:
                p.setPen(QPen(tone(80),2));p.setBrush(tone(66, 70));p.drawEllipse(QPointF(self.pointer.x()*w,self.pointer.y()*h),12,12)
        self.camera_scene(p,QRectF(w-310,h-310,280,210),.85)
        x=w*(.79 if self.index>=6 and not self.finished_scene else (.69 if self.index in (2,3) and not self.finished_scene else self.display_pos.x()));y=h*self.display_pos.y()
        self.draw_zero(p,x,y,t)
        if self.amount>0 and (self.finished_scene or self.index in (0,5)):
            p.setPen(QPen(tone(66),3));p.drawArc(QRectF(x-90,y-90,180,180),90*16,-int(5760*min(1,self.amount)))
        if self.success_until:
            u=1-max(0,self.success_until-now);p.setOpacity(1-u);p.setPen(QPen(tone(46),2));p.setBrush(Qt.NoBrush);r=90+u*110;p.drawEllipse(QPointF(x,y),r,r);p.setOpacity(1)
        if self.finished_scene:
            self.caption(p,'Bak, bunu birlikte yaptık.',f'{self.completed} aşama tamamlandı.'+(f' {self.skipped} aşamayı sonra deneyebiliriz.' if self.skipped else ' Öğretmenin seninle gurur duyuyor.'),h*.12,enter)
            self.caption(p,'Artık hazırsın!','Eğitimi bitirip masaüstüne dönmek için son bir kez iki elini yumruk yap ve 1 saniye tut.',h*.76,enter)
            for i in range(18):
                angle=i*math.tau/18+t*.15;r=130+20*math.sin(t+i);p.setBrush(tone(66));p.setPen(Qt.NoPen);p.drawEllipse(QPointF(x+math.cos(angle)*r,y+math.sin(angle)*r),2,2)
        else:
            age=now-self.entry_at
            if age<2.4:
                p.fillRect(self.rect(),tone(2, 235))
            u=self.ease((age-1.4)/1.)
            detail=tr(LESSONS[self.index][2])
            if self.index>=6:detail+='  '+tr('Sağ el kıskacını kapatıp bırakarak devam et.')
            self.caption(p,LESSONS[self.index][1],detail,h*.38+(h*.06-h*.38)*u,enter*out,1.25-.25*u)
            self.caption(p,'İşte bu!' if self.success_until else '',self.feedback,h*.76)
        for i in range(len(LESSONS)):
            p.setPen(Qt.NoPen);p.setBrush(tone(66) if i<self.index else tone(19));p.drawEllipse(QPointF(w*.5+(i-4.5)*22,h-37),3,3)
    def draw_zero(self,p,x,y,t,face_only=False):
        p.save();p.translate(x,y if face_only else y+math.sin(t*2)*4);scale=self.display_size*1.65;p.scale(scale,scale);p.rotate(math.sin(t*6)*4 if self.phase==2 else math.sin(t)*2)
        if self.success_until:
            age=max(0.,1.-(self.success_until-time.monotonic()));stretch=1.+.1*math.exp(-5*age)*math.sin(16*age);p.scale(1./stretch,stretch)
        if self.success_until or self.finished_scene:
            p.setPen(QPen(tone(43, 35),16));p.drawEllipse(QRectF(-45,-45,90,90))
        if not face_only:
            p.setPen(QPen(tone(66),8));p.setBrush(Qt.NoBrush);p.drawEllipse(QRectF(-42,-42,84,84))
        else:p.setOpacity(p.opacity()*self.intro_face_opacity)
        p.setPen(QPen(tone(98),4,Qt.SolidLine,Qt.RoundCap))
        for x in (-14,14):
            if self.success_until or self.finished_scene:p.drawArc(QRectF(x-6,-6,12,12),0,180*16)
            elif self.index==4 and self.size>1.2:p.drawEllipse(QPointF(x,-2),5,9)
            else:p.drawLine(QPointF(x,-7),QPointF(x,4))
        p.setOpacity(p.opacity()*self.glasses)
        if self.intro==1:p.translate(0,-16*(1-self.glasses))
        if self.outro_at is not None:p.setOpacity(1-self.ease((time.monotonic()-self.outro_at-1.)/1.3))
        p.setBrush(Qt.NoBrush);p.setPen(QPen(tone(87),2));p.drawRoundedRect(QRectF(-28,-16,25,29),6,6);p.drawRoundedRect(QRectF(3,-16,25,29),6,6);p.drawLine(QPointF(-3,-4),QPointF(3,-4));p.restore()
    def cleanup(self,result):
        if self.cleaned:return
        if result==QDialog.Accepted and self.finished_scene:
            from .app_storage import FIRST_RUN,atomic_bytes
            try:atomic_bytes(FIRST_RUN,(VERSION+'\n').encode('ascii'))
            except OSError:pass
        self.cleaned=True;self.timer.stop();self.worker.leave_tutorial()
        if not self.was_running:self.owner.request_stop();self.owner.preview.setChecked(self.old_preview)
        self.owner.keyboard.dry_run=self.old_dry;self.owner.tabs.setCurrentIndex(self.previous_tab);self.owner.quick_wheel.timer.start(25)
        self.owner.zero.teaching=False;self.owner.zero.enable(self.zero_visible)
        if self.zero_visible:self.owner.zero.say('İhtiyacın olduğunda buradayım.','happy',4)
