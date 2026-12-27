"""User-initiated, signed full-installer updates. No unattended installation."""
import logging
import hashlib,json,os,re,subprocess,sys,threading,time
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlparse
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from PySide6.QtCore import QObject,Signal,QTimer
from .modern_dialogs import MessageBox as QMessageBox
from .app_storage import DATA_DIR,Settings,write_json,read_json
from .release_config import ED25519_PUBLIC_KEY_HEX
from .version import VERSION
from .i18n import tr,LANGUAGE

class DownloadCancelled(Exception):pass
class UpToDate(Exception):pass

class Updater(QObject):
    progress=Signal(int);done=Signal(object,str);verified=Signal(bool)
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;self.manifest=None;self.package=None;self.busy=False;self.cancel_event=threading.Event()
        self.progress.connect(self.show_progress);self.done.connect(self.finished)
        self.verified.connect(self.launch_installer)
        QTimer.singleShot(2500,self.show_notes)
        QTimer.singleShot(1000,self.cleanup_packages)
    def label(self,text,enabled=True):
        for button in (self.owner.update_button,self.owner.home_update):button.setText(text);button.setEnabled(enabled);button.show()
    def show_progress(self,n):
        if self.busy and not self.cancel_event.is_set():self.label(tr('İndiriliyor…')+f' %{n} · '+tr('İptal et'))
    def cleanup_packages(self):
        if self.busy:return
        folder=DATA_DIR/'updates'
        if not folder.is_dir() or folder.is_symlink():return
        current=tuple(map(int,VERSION.split('.')))
        for path in folder.iterdir():
            match=re.fullmatch(r'ZeroTouch-(\d+\.\d+\.\d+)\.(exe|part)',path.name)
            if not match or path.is_symlink() or not path.is_file():continue
            if self.package and path==self.package:continue
            try:
                age=time.time()-path.stat().st_mtime
                version=tuple(map(int,match[1].split('.')))
                # Only our own packages, never settings, profiles or pending notes.
                if age>86400 and (match[2]=='part' or version<=current or age>30*86400):path.unlink()
            except OSError:pass
    @staticmethod
    def verify(response):
        raw=response['manifest_json'];m=json.loads(raw)
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(ED25519_PUBLIC_KEY_HEX)).verify(bytes.fromhex(response['signature']),raw.encode('utf-8'))
        if m.get('purpose')!='zerotouch-update-v1':raise ValueError('manifest purpose')
        if not re.fullmatch(r'\d+\.\d+\.\d+',m['version']):raise ValueError('version')
        if tuple(map(int,m['version'].split('.')))<=tuple(map(int,VERSION.split('.'))):raise UpToDate()
        url=urlparse(m['download_url'])
        if url.scheme!='https' or url.hostname!='github.com' or not url.path.startswith('/ReisFurkaen/zerotouch-releases/releases/download/'):raise ValueError('URL')
        if not re.fullmatch('[0-9a-fA-F]{64}',m['sha256']) or type(m['size']) is not int or not 0<m['size']<=2_000_000_000:raise ValueError('package')
        if not isinstance(m['notes'],dict) or not all(isinstance(v,str) for v in m['notes'].values()):raise ValueError('notes')
        return m
    def failure(self, message):
        logging.error('Güncelleme: %s', message)
        self.owner.update_error.setText(message)

    def check(self):
        if self.busy or self.package:return
        if self.owner.services.start():
            self.owner.update_error.clear()
            self.owner.check_updates.setEnabled(False)
            self.owner.check_updates.setText(tr('Denetleniyor…'))

    def check_finished(self,response):
        self.owner.check_updates.setEnabled(True)
        self.owner.check_updates.setText(tr('Güncellemeleri denetle'))
        if not response:
            self.failure('Güncelleme denetlenemedi. Bağlantınızı kontrol edin.')
            return
        self.offer(response)

    def offer(self,response):
        if self.busy or self.package:return
        try:
            if response=={'update_available':False}:raise UpToDate()
            self.manifest=self.verify(response)
        except UpToDate:
            self.manifest=None
            self.owner.update_button.hide()
            self.owner.home_update.hide()
            self.owner.update_error.clear()
            self.owner.check_updates.setText(tr('Yeni sürüm yok · Tekrar denetle'))
            return
        except Exception:
            logging.exception('Güncelleme bildirimi geçersiz')
            self.failure('Güncelleme bilgisi doğrulanamadı.')
            return
        self.owner.update_error.clear()
        self.owner.check_updates.hide()
        self.label(tr('Güncelleme hazır')+' · '+self.manifest['version'])
    def click(self):
        if self.busy:
            self.cancel_event.set();self.label(tr('İptal ediliyor…'),False);return
        if not self.manifest:return
        if self.package:self.install();return
        notes=self.manifest['notes'].get(LANGUAGE,self.manifest['notes'].get('en',''))
        box=QMessageBox(self.owner);box.setWindowTitle(tr('Güncelleme hazır'));box.setTextFormat(__import__('PySide6.QtCore',fromlist=['Qt']).Qt.PlainText);box.setText(self.manifest['version']+'\n\n'+notes);box.setInformativeText(tr('Güncelleme arka planda indirilsin mi?'));box.setStandardButtons(QMessageBox.Yes|QMessageBox.No)
        if box.exec()!=QMessageBox.Yes:return
        self.owner.update_error.clear()
        self.cancel_event.clear();self.busy=True;self.label(tr('İndiriliyor…')+' · '+tr('İptal et'));threading.Thread(target=self.download,daemon=True).start()
    def download(self):
        part=None
        try:
            m=self.manifest;folder=DATA_DIR/'updates';folder.mkdir(parents=True,exist_ok=True)
            target=folder/('ZeroTouch-'+m['version']+'.exe');part=target.with_suffix('.part');digest=hashlib.sha256();count=0;last=-1
            with urlopen(Request(m['download_url'],headers={'User-Agent':'ZeroTouch/'+VERSION}),timeout=30) as response,part.open('wb') as stream:
                final=urlparse(response.url)
                if final.scheme!='https' or final.hostname not in ('github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'):raise ValueError('redirect')
                while True:
                    if self.cancel_event.is_set():raise DownloadCancelled()
                    chunk=response.read(256*1024)
                    if not chunk:break
                    count+=len(chunk)
                    if count>m['size']:raise ValueError('size')
                    stream.write(chunk);digest.update(chunk);pct=int(count*100/m['size'])
                    if pct!=last:self.progress.emit(pct);last=pct
            if self.cancel_event.is_set():raise DownloadCancelled()
            if count!=m['size'] or digest.hexdigest().lower()!=m['sha256'].lower():raise ValueError('integrity')
            os.replace(part,target);self.done.emit(target,'')
        except Exception:
            if not self.cancel_event.is_set():
                logging.exception('Güncelleme paketi indirilemedi')
            if part:
                try:part.unlink(missing_ok=True)
                except OSError:pass
            self.done.emit(None,'' if self.cancel_event.is_set() else tr('İndirme veya doğrulama başarısız. Bağlantınızı kontrol edip tekrar deneyin.'))
    def finished(self,path,error):
        if self.cancel_event.is_set() and path:
            try:path.unlink(missing_ok=True)
            except OSError:pass
            path=None
        self.busy=False;self.package=path
        self.label(tr('Yeniden başlat ve güncelle') if path else tr('Güncellemeyi tekrar indir'))
        if error:
            self.failure(error)
            QMessageBox.warning(self.owner,tr('Güncelleme'),error)
    def install(self):
        exe=Path(sys.executable).resolve()
        if exe.name.lower()!='zerotouch.exe':
            QMessageBox.information(self.owner,tr('Güncelleme'),tr('Otomatik kurulum yalnızca kurulu ZeroTouch sürümünde kullanılabilir.'));return
        if QMessageBox.question(self.owner,tr('Güncelleme'),tr('ZeroTouch kapanıp güncellenecek. Devam edilsin mi?'))!=QMessageBox.Yes:return
        self.busy=True;self.label(tr('Paket doğrulanıyor…'),False)
        threading.Thread(target=self.verify_package,daemon=True).start()
    def verify_package(self):
        try:
            digest=hashlib.sha256()
            with self.package.open('rb') as stream:
                for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
            valid=digest.hexdigest().lower()==self.manifest['sha256'].lower()
        except Exception:
            logging.exception('Kurulum paketi okunamadı')
            valid=False
        self.verified.emit(valid)
    def launch_installer(self,valid):
        if self.owner.exiting:return
        self.busy=False
        self.label(tr('Yeniden başlat ve güncelle'))
        if not valid:
            self.failure('Paket doğrulanamadı. Güncellemeyi tekrar indirin.')
            self.package=None;self.label(tr('Güncellemeyi tekrar indir'));QMessageBox.warning(self.owner,tr('Güncelleme'),tr('Paket doğrulanamadı. Güncellemeyi tekrar indirin.'));return
        exe=Path(sys.executable).resolve()
        try:
            folder=DATA_DIR/'updates';helper=folder/'apply-update.ps1'
            helper.write_text("""param([int]$AppPid,[string]$Installer,[string]$AppExe,[string]$ExpectedHash,[string]$ResultFile,[string]$TargetVersion)
$ErrorActionPreference = 'Stop'
$code = -1
try {
    Wait-Process -Id $AppPid -ErrorAction SilentlyContinue
    if ((Get-FileHash -LiteralPath $Installer -Algorithm SHA256).Hash -ne $ExpectedHash) { throw 'Package verification failed' }
    $installDir = Split-Path -LiteralPath $AppExe
    $argsList = @('/SILENT','/SUPPRESSMSGBOXES','/NORESTART',('/DIR="' + $installDir + '"'))
    $process = Start-Process -FilePath $Installer -ArgumentList $argsList -Wait -PassThru -WindowStyle Hidden
    $code = $process.ExitCode
} catch { $code = -1 }
try {
    $result = @{version=$TargetVersion;exit_code=$code} | ConvertTo-Json -Compress
    [System.IO.File]::WriteAllText($ResultFile + '.tmp', $result, (New-Object System.Text.UTF8Encoding($false)))
    Move-Item -LiteralPath ($ResultFile + '.tmp') -Destination $ResultFile -Force
} finally {
    if (Test-Path -LiteralPath $AppExe) { Start-Process -FilePath $AppExe -WindowStyle Hidden }
}
exit $code
""",encoding='utf-8-sig')
            write_json(folder/'pending.json',self.manifest)
            write_json(folder/'install-result.json',{'version':self.manifest['version'],'exit_code':None})
            subprocess.Popen(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(helper),'-AppPid',str(os.getpid()),'-Installer',str(self.package),'-AppExe',str(exe),'-ExpectedHash',self.manifest['sha256'],'-ResultFile',str(folder/'install-result.json'),'-TargetVersion',self.manifest['version']],creationflags=subprocess.CREATE_NO_WINDOW)
            self.owner.emergency_stop();self.owner.quit_app()
        except Exception:
            logging.exception('Kurulum başlatılamadı')
            self.failure('Kurulum başlatılamadı. Tekrar deneyin.')
            QMessageBox.warning(self.owner,tr('Güncelleme'),tr('Kurulum başlatılamadı. Tekrar deneyin.'))
    def show_notes(self):
        if getattr(self.owner.worker,'tutorial_active',False):QTimer.singleShot(5000,self.show_notes);return
        result_path=DATA_DIR/'updates'/'install-result.json';result=read_json(result_path,{})
        if result and (result.get('exit_code')!=0 or result.get('version')!=VERSION):
            logging.error('Kurulum çıkış kodu: %s',result.get('exit_code'))
            self.failure('Güncelleme tamamlanamadı.')
            QMessageBox.warning(self.owner,tr('Güncelleme'),tr('Güncelleme tamamlanamadı. Mevcut sürümünüzü kullanmaya devam edebilir, yeniden deneyebilirsiniz.'))
            result_path.unlink(missing_ok=True);return
        if result:result_path.unlink(missing_ok=True)
        settings=Settings('ZeroTouch','Updates');m=read_json(DATA_DIR/'updates'/'pending.json',{})
        if m.get('version')!=VERSION or settings.value('notes_seen','')==VERSION:return
        if getattr(self.owner.worker,'tutorial_active',False):QTimer.singleShot(5000,self.show_notes);return
        notes=m.get('notes',{});box=QMessageBox(self.owner);box.setWindowTitle(tr('ZeroTouch yenilendi'));box.setTextFormat(__import__('PySide6.QtCore',fromlist=['Qt']).Qt.PlainText);box.setText(VERSION+'\n\n'+notes.get(LANGUAGE,notes.get('en','')));box.exec();settings.setValue('notes_seen',VERSION)
