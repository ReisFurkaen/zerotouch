"""ZeroTouch için odağı çalmayan yerel Türkçe ekran klavyesi."""
import ctypes
from ctypes import wintypes
import difflib
import time
from ..theme import stylesheet
from .window_geometry import corner_rect
from PySide6.QtCore import Qt, Signal, QEvent, QPoint, QRect
from ..app_storage import Settings as QSettings
from PySide6.QtGui import QCursor
from ..i18n_widgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QCheckBox, QSlider, QLabel, QSizeGrip, QApplication, QSizePolicy
from ..i18n_widgets import QPainter
from ..i18n import tr, LANGUAGE

WORDS = 'merhaba nasılsın iyiyim teşekkür ederim tamam evet hayır bugün yarın şimdi sonra önce güzel çok biraz daha bir bu şu ben sen biz için ile ve veya ama nasıl neden nerede ne zaman proje bilgisayar klavye kamera kontrol pencere aç kapat yaz dosya yeni çalışma çalışıyor geliştirme gerekiyor olabilir istiyorum yap yapalım lütfen gün günaydın iyi akşamlar görüşürüz dünya mesaj gönder bana yardım eder misin'.split()

if LANGUAGE=='en':
    WORDS='hello thanks please yes no today tomorrow now later before good more this that you we computer keyboard camera control window open close write file new work message help'.split()

def lower(text):
    if LANGUAGE=='en':return text.lower()
    return text.replace('I','ı').replace('İ','i').lower()

def correction(word):
    normalized = lower(word)
    if len(normalized) < 4 or not normalized.isalpha() or normalized in WORDS:
        return word
    matches = difflib.get_close_matches(normalized, WORDS, n=2, cutoff=.82)
    if not matches:
        return word
    if len(matches)>1 and abs(difflib.SequenceMatcher(None,normalized,matches[0]).ratio()-difflib.SequenceMatcher(None,normalized,matches[1]).ratio())<.08:
        return word
    return matches[0].capitalize() if word[0].isupper() else matches[0]

class Keyboard(QWidget):
    visibility_changed = Signal(bool)
    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.gesture_origin=None; self.gesture_armed=False; self.gesture_stamp=None; self.resize_origin=None
        self.setMinimumSize(900,400)
        self.settings=QSettings('ZeroTouch','Keyboard')
        self.word=''; self.last_word=''; self.undo=None; self.shift=False; self.caps=False; self.symbols=False; self.target=None
        self.layout=QVBoxLayout(self)
        self.surface=QWidget(); self.surface.setObjectName('keyboardSurface'); self.layout.addWidget(self.surface)
        self.body=QVBoxLayout(self.surface)
        self.body.setContentsMargins(20,14,20,16); self.body.setSpacing(10)
        self.opacity=245
        self.style()
        bar=QHBoxLayout(); self.body.addLayout(bar)
        self.handle=QLabel('ZeroTouch   /   KLAVYE     |     Sağ kıskaçla taşı')
        self.handle.mousePressEvent=self.drag_start; self.handle.mouseMoveEvent=self.drag_move
        bar.addWidget(self.handle,1)
        self.button(bar,'Ayarlar',lambda:self.options.setVisible(not self.options.isVisible()))
        self.button(bar,'Daralt',self.collapse)
        self.button(bar,'×',self.hide)
        for i in range(1,bar.count()):
            bar.itemAt(i).widget().setFixedSize(36 if i==3 else 85,34)
        self.options=QWidget(); options=QHBoxLayout(self.options); self.body.addWidget(self.options); self.options.hide()
        self.adaptive=QCheckBox('Hedef desteği'); self.adaptive.setChecked(True); options.addWidget(self.adaptive)
        self.predict=QCheckBox('Öneriler'); self.predict.setChecked(True); options.addWidget(self.predict)
        self.correct=QCheckBox('Boşlukta düzelt'); self.correct.setToolTip(tr('Kod, parola ve dosya yolu yazarken kapatın.')); self.correct.setChecked(False); options.addWidget(self.correct)
        slider=QSlider(Qt.Horizontal); slider.setRange(100,245); slider.setValue(190); slider.valueChanged.connect(self.alpha); options.addWidget(QLabel('Şeffaflık')); options.addWidget(slider)
        self.notice=QLabel('Düzeltme yalnızca boşlukta uygulanır.'); self.body.addWidget(self.notice)
        suggestions=QHBoxLayout(); self.body.addLayout(suggestions)
        self.suggestions=[self.button(suggestions,'',lambda checked=False,i=i:self.complete(i)) for i in range(3)]
        for b in self.suggestions: b.setFixedHeight(44); b.setProperty('_no_translate',True)
        self.keys=QWidget(); self.grid=QVBoxLayout(self.keys); self.body.addWidget(self.keys,1)
        self.render_keys()
        self.body.addWidget(QSizeGrip(self),0,Qt.AlignRight)
        screen=QApplication.primaryScreen().availableGeometry()
        self.resize(int(screen.width()*.8),int(screen.height()*.34)); self.move(screen.x()+int(screen.width()*.1),screen.bottom()-self.height())
        geometry=self.settings.value('geometry')
        from PySide6.QtCore import QByteArray
        if isinstance(geometry,QByteArray) and geometry:self.restoreGeometry(geometry)
        self.predict.toggled.connect(self.refresh)
        self.adaptive.toggled.connect(self.refresh)
        self.refresh()
    def style(self):
        self.surface.setStyleSheet(stylesheet(f"""
            QWidget#keyboardSurface {{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 @17/{self.opacity},stop:0.54 @12/{self.opacity},stop:1 @21/{self.opacity});border:1px solid @83/80;border-top-color:@91/125;border-radius:20px;}}
            QLabel,QCheckBox {{background:transparent;color:@94;font-family:'Segoe UI';font-size:12px;border:0;}}
            QWidget {{color:@94;font-family:'Segoe UI';}}
            QPushButton {{background:qlineargradient(x1:0,y1:0,x2:0.25,y2:1,stop:0 @30/240,stop:1 @19/240);border:1px solid @31;border-top-color:@49;border-bottom-color:@12;border-radius:10px;padding:7px 10px;font-size:16px;font-weight:500;}}
            QPushButton[likely="true"] {{border-color:@59;background:@23;color:@89;}}
            QPushButton:hover {{background:@34;border-color:@70;}}
            QPushButton:pressed {{background:@14;border-color:@11;border-bottom-color:@53;color:@77;}}
            QPushButton:disabled {{color:@60;background:@100/60;}}
            QToolTip {{background:@21;color:@100;border:1px solid @43;padding:8px;}}
        """))
    def alpha(self,value): self.opacity=value; self.style()
    def button(self,row,label,callback):
        b=QPushButton(label); b.setFocusPolicy(Qt.NoFocus); b.setAutoDefault(False); b.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding); b.clicked.connect(callback); row.addWidget(b); return b
    def drag_start(self,event): self.offset=event.globalPosition().toPoint()-self.pos()
    def drag_move(self,event):
        if event.buttons() & Qt.LeftButton: self.move(event.globalPosition().toPoint()-self.offset)
    def collapse(self):
        expanded=self.keys.isVisible()
        if expanded: self.expanded_size=self.size()
        for widget in (self.keys,self.options,self.notice,*self.suggestions): widget.setVisible(not expanded)
        if expanded: self.setMinimumSize(420,70); self.resize(420,70)
        else: self.setMinimumSize(900,400); self.resize(self.expanded_size)
    def showEvent(self,event):
        super().showEvent(event)
        self.gesture_origin=None; self.gesture_armed=False
        self.visibility_changed.emit(True)
        user=ctypes.windll.user32; hwnd=int(self.winId())
        user.SetWindowLongW(hwnd,-20,user.GetWindowLongW(hwnd,-20)|0x08000000)
        self.target=self.foreground(); self.word=''; self.undo=None; self.refresh()
    def hideEvent(self,event):
        self.visibility_changed.emit(False)
        self.settings.setValue('geometry',self.saveGeometry()); self.word=''; self.undo=None
        super().hideEvent(event)
    def render_keys(self):
        while self.grid.count():
            row=self.grid.takeAt(0).layout()
            while row.count(): row.takeAt(0).widget().deleteLater()
        self.letters=[]
        rows=(['1234567890','qwertyuiop','asdfghjkl','zxcvbnm'] if LANGUAGE=='en' else ['1234567890','qwertyuıopğü','asdfghjklşi','zxcvbnmöç']) if not self.symbols else ['1234567890','!@#$%&*()[]','+-_=/:;,.?','<>\\|{}~`']
        for chars in rows:
            row=QHBoxLayout(); self.grid.addLayout(row,1)
            for c in chars:
                label=(c.upper() if LANGUAGE=='en' else c.replace('i','İ').replace('ı','I').upper()) if self.shift or self.caps else c
                button=self.button(row,label,lambda checked=False,v=label:self.type(v))
                button.setToolTip(tr('<span style="font-size:30pt">'+label+'</span>'))
                button.installEventFilter(self); self.letters.append(button)
        row=QHBoxLayout(); self.grid.addLayout(row,1)
        for label,key in [('Shift','shift'),('Caps','caps'),('123 / ABC','symbols'),('Geri sil','back'),('Kelime sil','wordback'),('Boşluk',' '),('Enter','enter'),('Geri al','undo')]:
            button=self.button(row,label,lambda checked=False,v=key:self.type(v))
            if key==' ': row.setStretchFactor(button,4)
    def send(self,text=None,vk=None):
        if getattr(self,"dry_run",False):
            self.notice.setText("Deneme modu: yazım gönderilmedi."); return False
        # SendInput Unicode: clipboard ve aktif pencere odağı değişmez.
        class KEY(ctypes.Structure): _fields_=[('vk',wintypes.WORD),('scan',wintypes.WORD),('flags',wintypes.DWORD),('time',wintypes.DWORD),('extra',ctypes.c_size_t)]
        class UNION(ctypes.Union): _fields_=[('key',KEY),('padding',ctypes.c_byte*(32 if ctypes.sizeof(ctypes.c_void_p)==8 else 24))]
        class INPUT(ctypes.Structure): _fields_=[('kind',wintypes.DWORD),('data',UNION)]
        units=[(vk,0,0)] if vk else [(0,int.from_bytes(text.encode('utf-16-le')[i:i+2],'little'),4) for i in range(0,len(text.encode('utf-16-le')),2)]
        for key,scan,flags in units:
            events=(INPUT*2)(INPUT(1,UNION(key=KEY(key,scan,flags,0,0))),INPUT(1,UNION(key=KEY(key,scan,flags|2,0,0))))
            sent = ctypes.windll.user32.SendInput(2,events,ctypes.sizeof(INPUT))
            if sent != 2:
                if sent == 1:
                    ctypes.windll.user32.SendInput(1,ctypes.byref(events[1]),ctypes.sizeof(INPUT))
                self.notice.setText('Bu uygulamaya yazı gönderilemedi.'); return False
        return True
    def type(self,key):
        target=self.foreground()
        if target!=self.target: self.word=''; self.undo=None; self.target=target
        if target == int(self.winId()):
            self.notice.setText('Önce yazacağınız metin alanını seçin.'); return
        if key in ('shift','caps','symbols'):
            setattr(self,key,not getattr(self,key)); self.render_keys(); return
        if key=='undo' or (key=='back' and self.undo):
            if self.undo:
                old,new=self.undo
                for _ in new+' ':
                    if not self.send(vk=8): self.word=''; self.undo=None; self.refresh(); return
                if not self.send(old): self.word=''; self.undo=None; self.refresh(); return
                self.word=old; self.undo=None
        elif key=='back':
            if not self.send(vk=8): return
            self.word=self.word[:-1]
        elif key=='wordback':
            for _ in self.word:
                if not self.send(vk=8): self.word=''; self.undo=None; self.refresh(); return
            self.word=''; self.undo=None
        elif key=='enter':
            if not self.send(vk=13): return
            self.word=''; self.undo=None
        elif key==' ':
            fixed=correction(self.word) if self.correct.isChecked() else self.word
            self.undo=None
            if fixed!=self.word:
                for _ in self.word:
                    if not self.send(vk=8): self.word=''; self.undo=None; self.refresh(); return
                if not self.send(fixed): self.word=''; self.undo=None; self.refresh(); return
                self.undo=(self.word,fixed); self.notice.setText(f'{self.word} → {fixed} • Sil ile geri al')
            if not self.send(vk=0x20): self.word=fixed; self.undo=None; self.refresh(); return
            self.last_word=fixed; self.word=''
        else:
            self.undo=None
            if self.send(key): self.word+=key
            if self.shift: self.shift=False; self.render_keys()
        self.refresh()
    def refresh(self):
        words=[w for w in WORDS if w.startswith(lower(self.word))] if self.predict.isChecked() else []
        if self.word and not words and self.predict.isChecked():
            words=difflib.get_close_matches(lower(self.word),WORDS,n=3,cutoff=.55)
        if not self.word and self.predict.isChecked():
            words={'merhaba':['nasılsın','iyi','bugün'],'teşekkür':['ederim'],'iyi':['günler','akşamlar','çalışmalar'],'yardım':['eder','istiyorum']}.get(lower(self.last_word),words)
        self.likely={w[len(self.word)] for w in words if len(w)>len(self.word)} if self.word else set()
        for b in self.letters:
            likely=lower(b.text()) in self.likely and self.adaptive.isChecked()
            if b.property('likely') != likely:
                b.setProperty('likely',likely); b.style().unpolish(b); b.style().polish(b)
        for i,b in enumerate(self.suggestions):
            b.setText(words[i] if i<len(words) else ''); b.setEnabled(i<len(words))
    def complete(self,index):
        target=self.foreground()
        if target!=self.target and self.target is not None:
            self.word=''; self.undo=None; self.target=target; self.refresh(); return
        if target == int(self.winId()):
            self.notice.setText('Önce yazacağınız metin alanını seçin.'); return
        self.target=target
        word=self.suggestions[index].text()
        if not word: return
        for _ in self.word:
            if not self.send(vk=8): self.word=''; self.undo=None; self.refresh(); return
        if not self.send(word): self.word=''; self.undo=None; self.refresh(); return
        if not self.send(vk=0x20): self.word=word; self.refresh(); return
        self.last_word=word; self.word=''; self.undo=None; self.refresh()

    def eventFilter(self, watched, event):
        # Tuşun merkezine bilinçli basış değişmez. Sadece kenar belirsizliği
        # komşu olası harfe verilir; hedef basış anında sabitlenir.
        if watched in getattr(self,'letters',[]) and self.adaptive.isChecked():
            if event.type()==QEvent.MouseButtonPress and event.button()==Qt.LeftButton:
                self.pressed_target=watched
                x=event.position().x(); w=watched.width()
                if x < w*.12 or x > w*.88:
                    candidates=[b for b in self.letters if b.parent()==watched.parent() and abs(b.y()-watched.y())<3 and lower(b.text()) in self.likely]
                    position=watched.mapTo(self,event.position().toPoint())
                    for b in candidates:
                        center=b.mapTo(self,b.rect().center())
                        if abs(center.x()-position.x()) < b.width()*.7:
                            self.pressed_target=b; break
                self.pressed_target.setDown(True)
                return True
            if event.type()==QEvent.MouseButtonRelease and event.button()==Qt.LeftButton:
                target=getattr(self,'pressed_target',None)
                if target:
                    target.setDown(False); target.click(); self.pressed_target=None
                return True
        return super().eventFilter(watched,event)

    @staticmethod
    def foreground():
        import win32gui
        return win32gui.GetForegroundWindow()

    def nativeEvent(self, eventType, message):
        msg=wintypes.MSG.from_address(int(message))
        if msg.message==0x21:  # WM_MOUSEACTIVATE: odağı hedef uygulamada bırak.
            return True, 3  # MA_NOACTIVATE
        return super().nativeEvent(eventType,message)

    def consume_gesture(self,sample):
        if not self.isVisible() or sample is None or time.monotonic()-sample[0]>.3:
            self.gesture_origin=None; self.resize_origin=None; self.gesture_armed=False
            return
        stamp,right,left=sample
        if stamp==self.gesture_stamp: return
        self.gesture_stamp=stamp
        if right is None:
            self.gesture_origin=None; self.resize_origin=None; self.gesture_armed=False; return
        x,y,closed,opened=right
        if opened:
            self.gesture_origin=None; self.resize_origin=None; self.gesture_armed=True; return
        if closed and self.gesture_armed:
            self.gesture_armed=False
            if self.handle.rect().contains(self.handle.mapFromGlobal(QCursor.pos())):
                self.gesture_origin=((x,y),self.geometry())
        if self.gesture_origin is None: return
        screen=self.screen().availableGeometry()
        if left is not None:
            if self.resize_origin is None:
                rect=self.geometry()
                self.resize_origin=(left,(x,y),(rect.x(),rect.y(),rect.x()+rect.width(),rect.y()+rect.height()))
            left_start,right_start,rect=self.resize_origin
            nx,ny,rx,by=corner_rect(rect,left_start,right_start,left,(x,y),(screen.width(),screen.height()),(self.minimumWidth(),self.minimumHeight()))
            width=min(screen.width(),rx-nx); height=min(screen.height(),by-ny)
        else:
            if self.resize_origin is not None:
                self.gesture_origin=((x,y),self.geometry()); self.resize_origin=None
            origin,rect=self.gesture_origin
            width,height=rect.width(),rect.height()
            nx=round(rect.x()+(x-origin[0])*screen.width())
            ny=round(rect.y()+(y-origin[1])*screen.height())
        nx=max(screen.left(),min(screen.right()-width+1,nx)); ny=max(screen.top(),min(screen.bottom()-height+1,ny))
        self.setGeometry(nx,ny,width,height)

    def camera_click(self, x, y):
        """Kamera tuşları GUI iş parçacığında, pencere odağını değiştirmeden seçer."""
        point=self.mapFromGlobal(QPoint(x,y))
        if self.isVisible() and self.rect().contains(point):
            widget=self.childAt(point)
            while widget is not None and widget is not self:
                if isinstance(widget,(QPushButton,QCheckBox)):
                    if widget.isEnabled() and widget.isVisible():
                        if widget in self.letters and self.adaptive.isChecked():
                            local=widget.mapFromGlobal(QPoint(x,y))
                            if local.x()<widget.width()*.12 or local.x()>widget.width()*.88:
                                for candidate in self.letters:
                                    if abs(candidate.y()-widget.y())<3 and lower(candidate.text()) in self.likely:
                                        center=candidate.mapToGlobal(candidate.rect().center())
                                        if abs(center.x()-x)<candidate.width()*.7:
                                            widget=candidate; break
                        widget.click()
                    return
                widget=widget.parentWidget()
            return
        # Klavye dışındaki uygulama alanları normal sol tık almaya devam eder.
        import win32api,win32con
        win32api.SetCursorPos((x,y))
        try:
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN,0,0,0,0)
        finally:
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP,0,0,0,0)
