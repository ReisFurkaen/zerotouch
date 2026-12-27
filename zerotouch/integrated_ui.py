from PySide6.QtWidgets import QVBoxLayout, QFileDialog, QToolButton, QButtonGroup, QGridLayout
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from .tanilama import configure_logging, diagnostic_report
from .app_storage import profile_get, profile_set
import sys
import logging
from pathlib import Path
from .i18n_widgets import (QApplication,QPushButton,QLabel,QWidget,
    QHBoxLayout,QTabWidget,QScrollArea,QFrame,QCheckBox,QComboBox)
from PySide6.QtCore import QTimer, Qt, QSize
from .app_storage import Settings as QSettings
from .version import VERSION
from .updater import Updater
from .desktop_services import Services,Tray,EmergencyHotkey
from .app_storage import DATA_DIR,FIRST_RUN,resources,migrate_source_profiles,atomic_bytes
from PySide6.QtGui import QIcon,QDesktopServices,QPixmap
from PySide6.QtCore import QUrl
from .release_config import WEBSITE_URL,SOURCE_URL
from PySide6.QtCore import QLockFile
from .i18n import LANGUAGE
from .mfy.kamera_kontrolu import KameraPanel
from .quick_wheel import QuickWheel
from .season_desktop import DesktopEffect
from .gesture_editor import GestureEditor
from .zero import Zero
from .tutorial import Tutorial
from .i18n_widgets import QPainter
from .i18n import tr

from .modern_dialogs import MessageBox
from . import theme
STYLE = theme.stylesheet(theme.BASE)
from .surfaces import ControlDock, backdrop, brand_mark, icon
from .window_frame import WindowFrame


def label(text,name=None):
    w=QLabel(text); w.setWordWrap(True)
    if name: w.setObjectName(name)
    return w

def card(title,description=None):
    box=QFrame(); box.setObjectName('card'); layout=QVBoxLayout(box)
    layout.setContentsMargins(22,18,22,18); layout.setSpacing(12)
    layout.addWidget(label(title,'heading'))
    if description: layout.addWidget(label(description,'muted'))
    return box,layout

def scroll_page():
    area=QScrollArea(); area.setWidgetResizable(True)
    page=QWidget(); layout=QVBoxLayout(page); layout.setContentsMargins(0,16,8,8); layout.setSpacing(16)
    area.setWidget(page)
    page.setAutoFillBackground(False)
    area.viewport().setAutoFillBackground(False)
    return area,layout

class HeaderAction(QToolButton):
    def __init__(self, title, code, action):
        super().__init__()
        self.setObjectName('headerAction')
        self.setText(title)
        self.theme_icon = (code,88)
        self.setIcon(icon(code))
        self.setIconSize(QSize(17,17))
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(action)

    def setText(self, text):
        super().setText(tr(text))
        self.setToolTip(self.text())
        self.setAccessibleName(self.text())


class MainWindow(KameraPanel):
    def __init__(self):
        self.exiting=False
        super().__init__()
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.setWindowIcon(QIcon(str(resources()/"zerotouch.ico")))
        self.quick_wheel=QuickWheel(self)
        self.desktop_effect=DesktopEffect(self)
        # Reuse existing controls/signals; retire only their original presentation.
        self.legacy=QWidget(); self.legacy.setLayout(self.layout()); self.legacy.hide()
        self.setWindowTitle(tr('ZeroTouch')); self.resize(1040,790); self.setMinimumSize(680,480)
        available=self.screen().availableGeometry();self.resize(min(1040,available.width()),min(790,available.height()))
        self._backdrop=None
        root=QVBoxLayout(self); root.setContentsMargins(24,18,24,20); root.setSpacing(14)
        header=QHBoxLayout(); header.setSpacing(10)
        self.mark=QLabel(); self.mark.setPixmap(brand_mark()); header.addWidget(self.mark)
        self.brand=label('ZeroTouch','brand')
        self.brand.setWordWrap(False)
        header.addWidget(self.brand)
        header.addStretch()
        self.home_update=HeaderAction('Güncelleme hazır',0xE896,lambda:self.updater.click())
        self.home_update.hide()
        header.addWidget(self.home_update)
        self.academy=HeaderAction('Zero Akademisi',0xE8F1,self.start_tutorial)
        header.addWidget(self.academy)
        self.caption=WindowFrame(self,self.mark)
        header.addWidget(self.caption); root.addLayout(header)
        self.tabs=QTabWidget(); self.tabs.setDocumentMode(True); self.tabs.setUsesScrollButtons(False); self.tabs.setElideMode(Qt.ElideRight)
        self.tabs.tabBar().setObjectName('navigation'); self.tabs.tabBar().setExpanding(True)
        self.tabs.tabBar().setDrawBase(False); self.tabs.tabBar().setCursor(Qt.PointingHandCursor)
        self.tabs.setIconSize(QSize(17,17)); root.addWidget(self.tabs,1)
        home=QWidget(); home_layout=QVBoxLayout(home); home_layout.setContentsMargins(0,16,0,0); home_layout.setSpacing(14)
        self.image.setMinimumSize(320,180); self.image.setObjectName('preview')
        self.standby_text=self.standby_message()
        self.image.setText(self.standby_text)
        self.home_preview_layout=home_layout
        home_layout.addWidget(self.image,1)
        dock=ControlDock(); home_layout.addWidget(dock)
        panel=QVBoxLayout(dock); panel.setContentsMargins(16,13,16,17); panel.setSpacing(11)
        info=QHBoxLayout(); info.setSpacing(9)
        self.source=QLabel(); self.source.setPixmap(icon(0xE714,74).pixmap(17,17))
        info.addWidget(self.source)
        self.status.setText('Kamera kapalı'); self.status.setObjectName('status')
        info.addWidget(self.status,1)
        info.addWidget(label('Esc ile istediğin an duraklatabilirsin.','muted'))
        panel.addLayout(info)
        self.telemetry=label('','muted'); self.telemetry.hide(); panel.addWidget(self.telemetry)
        controls=QHBoxLayout(); self.start.setText('Kamerayı aç'); self.start.setObjectName('primary'); self.stop.setText('Kamerayı kapat')
        controls.setSpacing(12); self.stop.setObjectName('stop'); self.stop.hide()
        self.activate=QPushButton('Etkinleştir'); self.activate.clicked.connect(self.enable_control)
        self.pause=QPushButton('Duraklat'); self.pause.clicked.connect(self.pause_control)
        self.keyboard_button=QPushButton('Klavye'); self.keyboard_button.clicked.connect(self.toggle_keyboard)
        dock.add_key(controls,self.start,0xE714,12)
        dock.add_key(controls,self.stop,0xE71A,92)
        dock.add_key(controls,self.activate,0xE768)
        dock.add_key(controls,self.pause,0xE769)
        dock.add_key(controls,self.keyboard_button,0xE765)
        panel.addLayout(controls)
        self.activate.setEnabled(False); self.pause.setEnabled(False)
        self.tabs.addTab(home,'Kamera')
        gestures,gl=scroll_page(); self.tabs.addTab(gestures,'Jestler')
        event_box,event_layout=card('Doomsday','Parmakların yukarı bakarken avuçlarını göğüs hizasında 1 saniye birleştir. Kamerada metal maske belirir, masaüstü hafifçe kararır ve köşelerde mühürler görünür. Kapatmak için ellerini ayırıp hareketi tekrarla.')
        event_layout.addWidget(label('İki elin de kamerada görünsün. Normal komutlar hareket boyunca bekler.','muted'))
        gl.addWidget(event_box)
        groups=[('Tek el · sağ veya sol',[
            ('İşaret parmağını hareket ettir','İmleç'),('Kısa kıskaç kapat / aç','Sol tık'),
            ('Kıskacı 250 ms tut veya hareket ettir','Pencereyi taşı'),('Başparmağı bük / aç','Sağ tık'),
            ('Yalnız işaret açık','Seçim / sürükleme'),('İki yakın parmak, dikey / yatay','Kaydırma / sekme'),
            ('150–450 ms yumruk yapıp avucunu aç','Klavye')]),
            ('Çift el', [('Sağ işaret / başparmak','İmleç / sağ tık'),('Sol kıskaç','Sol tık'),
            ('Sağ kıskacı tutup hareket ettir','Pencereyi taşı'),('Sağ kıskaç + sol iki parmak','Sol elle pencereyi taşı'),
            ('İki kıskaç','Sol üst / sağ alt köşe: bağımsız boyutlandır'),('Sağ kısa kıskaç iki kez','Büyüt / geri yükle'),
            ('Sol iki parmak, dikey / yatay','Kaydırma / sekme'),('Sağ yalnız işaret açık','Seçim / sürükleme'),
            ('Sağ yumruk · 150–450 ms, sonra avucunu aç','Klavye'),
            ('Sol yumruk · 150–450 ms, sonra aç','ZeroTouch’u öne getir'),
            ('Sol yumruğu en az 600 ms tut','Tekerleği aç / kapat'),
            ('Tekerlek açıkken sol yumruğu hareket ettir','Tekerleği taşı')]),
            ('Başlatma ve durdurma',[('Herhangi bir el · 1 saniye','Otomatik etkinleştir'),('İkinci el kadrajda','Çift el kontrolü'),
            ('Esc / Duraklat düğmesi / iki yumruk 1 sn','Kontrolü durdur'),
            ('Ellerini kadrajdan çıkarıp tekrar göster','Yeniden etkinleştir')])]
        self.directions=[]
        arrow=icon(0xE72A,71).pixmap(14,14)
        for title,items in groups:
            box,bl=card(title)
            for gesture,action in items:
                direction=QLabel(); direction.setPixmap(arrow)
                self.directions.append(direction)
                gesture_label=label(gesture)
                row=QHBoxLayout(); row.setSpacing(16); row.addWidget(gesture_label,3)
                action_label=label(action,'action')
                row.addWidget(direction); row.addWidget(action_label,2); bl.addLayout(row)
            gl.addWidget(box)
        gl.addWidget(label('Durdurduktan sonra otomatik başlatmak için ellerini çıkarıp tekrar göster. İlk görünüşte sağ elini görüntünün sağında, sol elini solunda tanıt.','muted')); gl.addStretch()
        self.gesture_editor=GestureEditor(self); self.tabs.addTab(self.gesture_editor,'Jest editörü')
        self.settings_page,sl=scroll_page(); self.tabs.addTab(self.settings_page,'Ayarlar')
        box,bl=card('Tema rengi')
        grid=QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        self.theme_buttons=QButtonGroup(self)
        for i,(key,(name,_,_)) in enumerate(theme.THEMES.items()):
            button=QPushButton(name)
            button.setObjectName('swatch')
            button.setCheckable(True)
            button.setChecked(key==theme.current)
            button.setCursor(Qt.PointingHandCursor)
            button.setIconSize(QSize(20,20))
            button.setProperty('themeKey',key)
            button.clicked.connect(lambda checked=False,k=key:self.change_theme(k))
            self.theme_buttons.addButton(button)
            grid.addWidget(button,i//3,i%3)
        self.refresh_swatches()
        bl.addLayout(grid)
        sl.addWidget(box)
        self.event_toggle=QCheckBox('Doomsday jestini etkinleştir')
        self.event_toggle.setChecked(QSettings('ZeroTouch','Preferences').value('doomsday',True,type=bool))
        self.event_toggle.toggled.connect(self.enable_season)
        bl.addWidget(self.event_toggle)
        bl.addWidget(label('Avuçlarını 1 saniye birleştir. Maske için yüz takibi yalnızca efekt görünürken cihazında çalışır.','muted'))
        box,bl=card('Kamera','Kamera seçimini ve deneme modunu değiştirmek için kamerayı kapat.')
        self.camera.setPrefix(tr('Kamera')+' ')
        self.camera.setAccessibleName(tr('Kamera numarası'))
        self.sensitivity.setAccessibleName(tr('İmleç hassasiyeti'))
        bl.addWidget(self.camera); self.preview.setText('Deneme modu'); self.preview.setChecked(False); bl.addWidget(self.preview)
        bl.addWidget(label('Açıkken jestler algılanır; fare, pencere ve yazım komutları gönderilmez. Varsayılan: kapalı.','muted')); sl.addWidget(box)
        old_tabs=self.advanced.findChild(QTabWidget)
        for title in ('İmleç hassasiyeti','El kalibrasyonu'):
            page=old_tabs.widget(0); old_tabs.removeTab(0)
            box,bl=card(title); bl.addWidget(page); page.show(); sl.addWidget(box)
        box,bl=card('Uygulama profilleri','Seçtiğin program öndeyken kayıtlı hassasiyet ve yorgunluk ayarları uygulanır.')
        self.adaptive_cursor = QCheckBox('Hıza ve el boyutuna göre uyarlanabilir imleç')
        self.adaptive_cursor.setChecked(self.settings.value('adaptive_cursor',True,type=bool))
        self.adaptive_cursor.toggled.connect(self.set_adaptive_cursor)
        bl.addWidget(self.adaptive_cursor)
        self.fatigue = QCheckBox('Yorgunluk azaltma • Daha küçük ve alçak el hareketleri')
        self.fatigue.setChecked(self.settings.value('fatigue',False,type=bool))
        self.fatigue.toggled.connect(self.set_fatigue)
        bl.addWidget(self.fatigue)
        self.profiles = QComboBox()
        self.profiles.setAccessibleName(tr('Uygulama profilleri'))
        bl.addWidget(self.profiles)
        save_profile=QPushButton('Mevcut ayarları bir programa kaydet')
        save_profile.clicked.connect(self.save_application)
        bl.addWidget(save_profile)
        self.remove_profile=QPushButton('Seçili profili kaldır')
        self.remove_profile.clicked.connect(self.remove_application)
        bl.addWidget(self.remove_profile)
        self.refresh_profiles()
        sl.addWidget(box)
        self.zero=Zero(self)
        box,bl=card('Zero','Masaüstündeki küçük yardımcın. Tek tıkla yardımcı menüyü aç. Basılı tutup hareket ettirerek taşı.')
        self.zero_toggle=QCheckBox('Zero’yu göster');self.zero_toggle.setChecked(self.zero.enabled)
        self.zero_toggle.toggled.connect(self.zero.enable);bl.addWidget(self.zero_toggle)
        teach=QPushButton('Zero Akademisi · birlikte öğren');teach.clicked.connect(self.start_tutorial);bl.addWidget(teach);sl.addWidget(box)
        language_page,language_layout=card('Uygulama dili')
        language_choice=QComboBox();language_choice.addItem('Türkçe','tr');language_choice.addItem('English','en')
        language_choice.setCurrentIndex(max(0,language_choice.findData(LANGUAGE)))
        language_choice.currentIndexChanged.connect(lambda index:QSettings('ZeroTouch','Preferences').setValue('language',language_choice.itemData(index)))
        language_layout.addWidget(language_choice)
        language_layout.addWidget(label('Dil değişikliği uygulamayı yeniden açtığınızda uygulanır.','muted'))
        sl.addWidget(language_page)
        about,al=scroll_page();self.tabs.addTab(about,'Hakkında')
        self.set_tab_icons()
        box,bl=card('ZeroTouch','Açık kaynaklı, yerel kamera tabanlı el kontrolü')
        bl.addWidget(label(tr('Sürüm')+': '+VERSION));bl.addWidget(label('Windows · CPU · Offline'));al.addWidget(box)
        box,bl=card('Güncellemeler')
        self.check_updates=QPushButton('Güncellemeleri denetle')
        self.check_updates.clicked.connect(lambda:self.updater.check())
        bl.addWidget(self.check_updates)
        self.update_button=QPushButton('Yeni sürümü indir');self.update_button.hide();self.update_button.clicked.connect(lambda:self.updater.click());bl.addWidget(self.update_button)
        self.update_error=label('','muted')
        bl.addWidget(self.update_error)
        al.addWidget(box)
        box,bl=card('Tanılama','Rapor sürüm, donanım yükü ve kamera ölçümlerini içerir. Görüntü içermez.')
        report=QPushButton('Tanılama raporu oluştur')
        report.clicked.connect(self.create_report)
        bl.addWidget(report)
        self.report_result=label('','muted')
        self.report_result.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bl.addWidget(self.report_result)
        sl.addWidget(box)
        box,bl=card('Gizlilik','Kamera görüntüleri cihazda işlenir; eğitim görüntüleri diske kaydedilmez.')
        bl.addWidget(label('Ayarlar ve kalibrasyon profilleri yerel olarak saklanır.'));al.addWidget(box)
        box,bl=card('Açık kaynak','Apache-2.0 · Mehmet Furkan Yelkaya')
        website=QPushButton('İnternet sitesi');website.setToolTip(WEBSITE_URL);website.clicked.connect(lambda:QDesktopServices.openUrl(QUrl(WEBSITE_URL)));bl.addWidget(website)
        source=QPushButton('GitHub’da kaynak kodu');source.setToolTip(SOURCE_URL)
        source.clicked.connect(lambda:QDesktopServices.openUrl(QUrl(SOURCE_URL)));bl.addWidget(source);al.addWidget(box)
        box,bl=card('Üçüncü taraf bileşenler','PySide6 / Qt · MediaPipe · OpenCV · NumPy · pywin32')
        bl.addWidget(label('Bileşenlerin lisansları ve bildirimleri kendi paketlerinde bulunur.','muted'));al.addWidget(box);al.addStretch()
        sl.addStretch(); self.keyboard.dry_run=False
        self.preview.toggled.connect(lambda enabled:setattr(self.keyboard,'dry_run',enabled))
        self.updater=Updater(self)
        self.services=Services(self);self.tray=Tray(self)
        self.hotkey=EmergencyHotkey(self.emergency_stop);QApplication.instance().installNativeEventFilter(self.hotkey)
        if not self.hotkey.registered:self.status.setText('Ctrl+Shift+Z başka bir uygulama tarafından kullanılıyor. Esc veya tepsi menüsünü kullanın.')
        self.caption.install()
        if not FIRST_RUN.exists():QTimer.singleShot(700,self.offer_tutorial)

    def refresh_swatches(self):
        for button in self.theme_buttons.buttons():
            key=button.property('themeKey')
            sample=QPixmap(60,60)
            sample.fill(Qt.transparent)
            with QPainter(sample) as painter:
                painter.setRenderHint(QPainter.Antialiasing)
                painter.setPen(Qt.NoPen)
                painter.setBrush(theme.tone(72,theme=key))
                painter.drawEllipse(3,3,54,54)
                if button.isChecked():
                    from PySide6.QtGui import QPen
                    painter.setPen(QPen(theme.tone(12,theme=key),5,Qt.SolidLine,Qt.RoundCap))
                    painter.drawLine(17,31,26,40)
                    painter.drawLine(26,40,44,20)
            button.setIcon(QIcon(sample))

    def compact_tabs(self):
        return self.width() < (900 if self.tabs.count()>5 else 775)

    def set_tab_icons(self):
        bar=self.tabs.tabBar()
        compact=self.compact_tabs()
        if bar.property('compact')!=compact:
            bar.setProperty('compact',compact)
            bar.style().unpolish(bar)
            bar.style().polish(bar)
        for index,code in enumerate((0xE714,0xE815,0xE70F,0xE713,0xE946,0xE722)):
            if index<self.tabs.count():
                self.tabs.setTabIcon(index,QIcon() if compact else icon(code))
                self.tabs.setTabToolTip(index,self.tabs.tabBar().tabText(index))

    def change_theme(self,key):
        if theme.current==key:return
        try:theme.select(key)
        except OSError as exc:
            for button in self.theme_buttons.buttons():
                if button.property('themeKey')==theme.current:button.setChecked(True)
            MessageBox.warning(self,'Kaydedilemedi',str(exc))
            return

        self.apply_palette()

    def enable_season(self,enabled):
        try:QSettings('ZeroTouch','Preferences').setValue('doomsday',enabled)
        except OSError as exc:
            self.event_toggle.blockSignals(True)
            self.event_toggle.setChecked(not enabled)
            self.event_toggle.blockSignals(False)
            MessageBox.warning(self,'Kaydedilemedi',str(exc))
            return
        if self.worker:
            self.worker.season_enabled=enabled
        if not enabled:self.set_event_palette(False)

    def season_changed(self,active):
        if self.sender() is not self.worker or self.exiting:return
        if active and (not self.event_toggle.isChecked() or self.stop_requested):return
        self.set_event_palette(active)

    def set_event_palette(self,active):
        if theme.doomsday==active:return
        if not active:self.desktop_effect.stop()
        theme.doomsday=active
        self.brand.setText('DOOMSDAY' if active else 'ZeroTouch')
        for button in self.theme_buttons.buttons():
            button.setEnabled(not active)
        self.apply_palette()
        if active:self.desktop_effect.start()

    def apply_palette(self):
        self._backdrop=None
        app=QApplication.instance()
        app.setStyleSheet(theme.stylesheet(theme.BASE+(theme.EVENT_STYLE if theme.doomsday else "")))
        self.refresh_swatches()
        self.set_tab_icons()
        self.mark.setPixmap(brand_mark())
        self.source.setPixmap(icon(0xE714,74).pixmap(17,17))
        for button in (self.academy,self.home_update,self.start,self.stop,self.activate,self.pause,self.keyboard_button):
            button.setIcon(icon(*button.theme_icon))
        arrow=icon(0xE72A,71).pixmap(14,14)
        for direction in self.directions:direction.setPixmap(arrow)
        self.keyboard.style()
        for window in app.topLevelWidgets():window.update()

    def offer_tutorial(self):
        if self.exiting or not self.isVisible() or self.worker or getattr(self,'tutorial',None):return
        box=MessageBox(self)
        box.setWindowTitle('Zero Akademisi')
        box.setText('Eğitim için kamerayı açmak ister misin?')
        box.setInformativeText('Görüntü kaydedilmez. Hayır dersen tekrar sormayacağız. Akademi’yi üst çubuktan açabilirsin.')
        box.setStandardButtons(MessageBox.Yes|MessageBox.No)
        answer=box.exec()
        try:atomic_bytes(FIRST_RUN,(VERSION+'\n').encode('ascii'))
        except OSError:logging.exception('İlk açılış tercihi kaydedilemedi')
        if answer==MessageBox.Yes and not self.exiting:self.start_tutorial()

    def nativeEvent(self,event_type,message):
        if event_type == b'windows_generic_MSG' and hasattr(self,'caption'):
            result=self.caption.handle_message(message)
            if result is not None:
                return True,result
        return super().nativeEvent(event_type,message)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        width=event.size().width()
        if hasattr(self,'calibration_description'):
            self.calibration_description.setVisible(event.size().height()>=580)
        if self.tabs.tabBar().property("compact")!=self.compact_tabs():
            self.set_tab_icons()
        for button,threshold in ((self.academy,760),(self.home_update,910)):
            button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if width>=threshold else Qt.ToolButtonIconOnly)

    def paintEvent(self,event):
        ratio=self.devicePixelRatioF()
        if (self._backdrop is None or self._backdrop.size()!=self.size()*ratio
                or self._backdrop.devicePixelRatio()!=ratio):
            self._backdrop=backdrop(self)
        with QPainter(self) as painter:
            painter.drawPixmap(0,0,self._backdrop)

    def show_telemetry(self,text):
        self.telemetry.setText(text)
        self.telemetry.setVisible(bool(text))

    def set_adaptive_cursor(self, enabled):
        self.settings.setValue('adaptive_cursor',enabled)
        if self.worker:
            self.worker.motion.adaptive = enabled

    def set_fatigue(self, enabled):
        self.settings.setValue('fatigue',enabled)
        if self.worker:
            self.worker.motion.fatigue = enabled

    def refresh_profiles(self):
        apps = profile_get('applications',{})
        self.profiles.clear()
        self.profiles.setEnabled(bool(apps))
        self.remove_profile.setEnabled(bool(apps))
        if not apps:
            self.profiles.addItem('Kayıtlı profil yok')
        from collections import Counter
        counts=Counter(Path(key).name for key in apps)
        for name,values in sorted(apps.items()):
            duplicate=counts[Path(name).name]>1
            title=f"{Path(name).name}  ({Path(name).parent})" if duplicate else Path(name).name
            self.profiles.addItem(f"{title}  ·  {values['sensitivity']} %" + ('  ·  '+tr('Yorgunluk azaltma') if values['fatigue'] else ''),name)
            self.profiles.setItemData(self.profiles.count()-1,name,Qt.ToolTipRole)
        if self.worker:
            self.worker.motion.apps = apps

    def save_application(self):
        filename,_ = QFileDialog.getOpenFileName(self,tr('Program seç'),'', 'Windows (*.exe)')
        if filename:
            apps = profile_get('applications',{})
            apps[str(Path(filename)).casefold()] = dict(sensitivity=self.sensitivity.value(),fatigue=self.fatigue.isChecked())
            profile_set('applications',apps)
            self.refresh_profiles()

    def remove_application(self):
        name = self.profiles.currentData()
        if name:
            apps = profile_get('applications',{})
            if MessageBox.question(self,'Seçili profili kaldır',tr('Bu profil silinsin mi?')+'\n'+name)!=MessageBox.Yes:return
            apps.pop(name,None)
            profile_set('applications',apps)
            self.refresh_profiles()

    def create_report(self):
        try:
            path = diagnostic_report(self.worker,self.update_error.text())
            self.report_result.setText(str(path))
        except OSError:
            logging.exception('Tanılama raporu kaydedilemedi')
            self.report_result.setText('Tanılama raporu kaydedilemedi')

    def standby_message(self):
        hint = 'Kamerayı aç. Herhangi bir elini bir saniye göster.'
        return tr('Kontrol sende.')+'\n'+tr(hint)

    def emergency_stop(self):
        if self.worker and self.worker.isRunning():self.worker.emergency_pause()
        self.set_event_palette(False)
        self.quick_wheel.hide();self.keyboard.hide();self.status.setText('Duraklatıldı')
    def quit_app(self):
        self.exiting=True;self.close()
    def start_tutorial(self):
        if getattr(self,'tutorial',None) and self.tutorial.isVisible():
            self.tutorial.raise_();return
        if self.worker and (self.worker.calibrating or self.worker.gaze_calibrating):
            MessageBox.information(self,'Zero Akademisi','Önce kalibrasyonu onayla veya iptal et.')
            return
        if self.stop_requested:return
        self.tutorial=Tutorial(self);self.tutorial.show()

    def show_calibration_tab(self):
        if not hasattr(self,'calibration_page'):
            self.calibration_page=QWidget()
            self.calibration_layout=QVBoxLayout(self.calibration_page)
            self.calibration_layout.addWidget(label('El kalibrasyonu','heading'))
            self.calibration_hint=label('Yönergeler hazırlanıyor…')
            self.calibration_hint.setStyleSheet('font-size:18px; padding:12px;')
            self.calibration_layout.addWidget(self.calibration_hint)
            self.calibration_description=label('Yalnızca istenen eli göster. Rahat hareket et; parmaklarını zorlamana gerek yok. Her pozu 3 kez ölçeceğiz.','muted')
            self.calibration_description.setVisible(self.height()>=580)
            self.calibration_layout.addWidget(self.calibration_description)
            self.calibration_actions=QHBoxLayout()
            for title,command in [('Yeniden başlat','start'),('Profili onayla','accept'),('İptal et','cancel')]:
                button=QPushButton(title)
                button.clicked.connect(lambda checked=False,c=command:self.calibration_command(c))
                self.calibration_actions.addWidget(button)
            self.calibration_layout.addLayout(self.calibration_actions)
            self.tabs.addTab(self.calibration_page,icon(0xE722),'Kalibrasyon kamerası')
            self.set_tab_icons()
            self.tabs.currentChanged.connect(self.move_camera_preview)
        self.tabs.setCurrentWidget(self.calibration_page)
        self.move_camera_preview()

    def move_camera_preview(self,*args):
        if self.tabs.currentWidget() is self.calibration_page:
            self.image.setMinimumHeight(104)
            self.calibration_layout.insertWidget(3,self.image,1)
            self.image.show()
        elif self.tabs.currentIndex()==0:
            self.image.setMinimumHeight(180)
            self.home_preview_layout.insertWidget(0,self.image,1)
            self.image.show()

    def calibration_command(self,command):
        if getattr(self,'tutorial',None) and self.tutorial.isVisible():
            self.calibration_label.setText('Kalibrasyon için önce Zero eğitimini bitir veya kapat.');return
        if command=='start':
            if not self.worker or not self.worker.isRunning():
                self.begin()
            self.show_calibration_tab()
        super().calibration_command(command)

    def calibration_instruction(self,text):
        self.zero.calibration(text)
        if hasattr(self,'calibration_hint'):
            self.calibration_hint.setText(text.replace(' • ','\n'))

    def begin(self):
        already_running=bool(self.worker and self.worker.isRunning())
        super().begin()
        if self.worker and not already_running:
            self.worker.calibration_status.connect(self.calibration_instruction)
            self.worker.status.connect(self.zero.status)
            self.worker.telemetry.connect(self.show_telemetry)
            self.image.setText('Kamera hazırlanıyor…')
            self.status.setText('Kamera açılıyor')
        self.start.hide(); self.stop.show()
        self.keyboard.dry_run=self.preview.isChecked()
        self.activate.setEnabled(True); self.pause.setEnabled(True)
    def enable_control(self):
        if self.worker and self.worker.isRunning():
            if self.worker.tutorial_active or self.worker.calibrating:return
            self.worker.commands.put('activate')
            self.status.setText('Kontrol etkinleştiriliyor • Görünen elinizi açın')
    def pause_control(self):
        self.emergency_stop()
    def request_stop(self):
        super().request_stop()
        self.set_event_palette(False)
    def worker_finished(self):
        self.set_event_palette(False)
        self.show_telemetry('')
        self.image.setText(self.standby_text)
        super().worker_finished(); self.image.current_frame=None; self.image.update(); self.stop.hide(); self.start.show(); self.activate.setEnabled(False); self.pause.setEnabled(False)
    def closeEvent(self,event):
        if not self.exiting and self.tray.icon.isSystemTrayAvailable():
            self.hide();event.ignore();return
        if getattr(self,'tutorial',None) and self.tutorial.isVisible():self.tutorial.force_close()
        self.updater.cancel_event.set()
        self.zero.shutdown()
        self.quick_wheel.shutdown()
        self.request_stop()
        if self.worker and self.worker.isRunning():
            event.ignore(); QTimer.singleShot(200,self.close); return
        self.preview_timer.stop();self.hotkey.close();self.tray.close(); self.keyboard.close(); self.advanced.close(); event.accept();QApplication.instance().quit()

def run():
    DATA_DIR.mkdir(parents=True,exist_ok=True)
    app=QApplication(sys.argv)
    instance_lock=QLockFile(str(DATA_DIR/'instance.lock'))
    instance_lock.setStaleLockTime(0)
    if not instance_lock.tryLock(0):
        import ctypes
        info = instance_lock.getLockInfo()
        pid = info[-3] if info else 0
        if pid > 0:
            ctypes.windll.user32.AllowSetForegroundWindow(pid)
            socket = QLocalSocket()
            socket.connectToServer(f'ZeroTouch-{pid}')
            if socket.waitForConnected(1500):
                socket.disconnectFromServer()
        return
    import os
    configure_logging()
    server = QLocalServer(app)
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    if not server.listen(f'ZeroTouch-{os.getpid()}'):
        logging.error('Pencere etkinleştirme kanalı açılamadı: %s',server.errorString())
    migrate_source_profiles()
    app.setStyle('Fusion')
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    app.setStyleSheet(STYLE)
    window=MainWindow()
    def foreground():
        while server.hasPendingConnections():
            server.nextPendingConnection().deleteLater()
        window.bring_forward()
    server.newConnection.connect(foreground)
    if server.hasPendingConnections():
        foreground()
    app.aboutToQuit.connect(window.shutdown)
    window.show()
    try:
        return app.exec()
    finally:
        server.close()
        instance_lock.unlock()
