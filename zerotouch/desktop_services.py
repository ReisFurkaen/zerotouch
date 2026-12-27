"""Background update checks, global hotkey, and tray lifecycle."""
import ctypes,json,threading
from ctypes import wintypes
from urllib.request import Request,urlopen
from PySide6.QtCore import QObject,Signal,QTimer,QAbstractNativeEventFilter
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QSystemTrayIcon,QMenu
from .release_config import API_URL
from .app_storage import resources
from .version import VERSION
from .i18n import tr

class Services(QObject):
    completed=Signal(object)
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;self.running=False;self.completed.connect(self.finish)
        QTimer.singleShot(5000,self.owner.updater.check)
    def start(self):
        if self.running:return False
        self.running=True
        def work():
            try:result=self.check_version()
            except Exception:result=None
            try:self.completed.emit(result)
            except RuntimeError:pass
        threading.Thread(target=work,name='ZeroTouch-version',daemon=True).start();return True
    @staticmethod
    def check_version():
        url=API_URL+'/version'
        request=Request(url,headers={'Accept':'application/json','User-Agent':'ZeroTouch/'+VERSION})
        with urlopen(request,timeout=12) as response:
            if response.url!=url:return None
            raw=response.read(65537)
        if len(raw)>65536:return None
        data=json.loads(raw)
        return data if isinstance(data,dict) else None
    def finish(self,result):
        self.running=False
        self.owner.updater.check_finished(result)

class EmergencyHotkey(QAbstractNativeEventFilter):
    ID=0x5A54
    def __init__(self,callback):
        super().__init__();self.callback=callback
        self.registered=bool(ctypes.windll.user32.RegisterHotKey(None,self.ID,0x0002|0x0004|0x4000,ord('Z')))
    def nativeEventFilter(self,event_type,message):
        msg=wintypes.MSG.from_address(int(message))
        if msg.message==0x0312 and msg.wParam==self.ID:self.callback();return True,0
        return False,0
    def close(self):
        if self.registered:ctypes.windll.user32.UnregisterHotKey(None,self.ID);self.registered=False

class Tray:
    def __init__(self,owner):
        self.owner=owner;self.icon=QSystemTrayIcon(QIcon(str(resources()/'zerotouch.ico')),owner)
        self.menu=QMenu()
        for title,fn in [('ZeroTouch',self.show),('Duraklat',owner.emergency_stop),('Devam et',owner.enable_control),('Zero Akademisi',owner.start_tutorial),('Çıkış',owner.quit_app)]:
            action=self.menu.addAction(tr(title));action.triggered.connect(fn)
        self.icon.setContextMenu(self.menu);self.icon.setToolTip('ZeroTouch '+VERSION)
        self.icon.activated.connect(lambda reason:self.show() if reason==QSystemTrayIcon.DoubleClick else None);self.icon.show()
    def show(self):self.owner.showNormal();self.owner.raise_();self.owner.activateWindow()
    def close(self):self.icon.hide();self.menu.close()
