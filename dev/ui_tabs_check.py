"""Isolated Qt regression checks. No camera, hotkey, network or profile writes outside temp."""
import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch


def main():
    with tempfile.TemporaryDirectory() as folder:
        os.environ['LOCALAPPDATA']=folder
        os.environ['QT_QPA_PLATFORM']='offscreen'
        from PySide6.QtCore import QAbstractNativeEventFilter
        from PySide6.QtGui import QFontDatabase
        from PySide6.QtWidgets import QApplication
        from zerotouch import app_storage as store
        store.DATA_DIR.mkdir()
        store.FIRST_RUN.touch()
        store.write_json(store.SETTINGS,{'Zero':{'enabled':False},'KameraKontrolu':None})
        store.write_json(store.PROFILES,{'gestures':{'rules':[]},'applications':{'sample.exe':{'sensitivity':160}}})
        store.LegacySettings=lambda *args: Mock(value=lambda k,d:d,allKeys=lambda:[])
        from zerotouch import integrated_ui as ui
        from zerotouch.mfy.kamera_kontrolu import CameraWorker

        class TestKey(QAbstractNativeEventFilter):
            registered=True
            def __init__(self,*args):super().__init__()
            def nativeEventFilter(self,*args):return False,0
            def close(self):pass

        def idle(worker):
            while not worker.isInterruptionRequested():worker.msleep(5)

        app=QApplication([])
        for name in ('segoeui','seguisb','segoeuib','segmdl2'):
            QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+name+'.ttf')
        app.setStyle('Fusion')
        app.setStyleSheet(ui.STYLE)
        with (patch.object(ui,'EmergencyHotkey',TestKey),patch.object(ui,'Tray'),
              patch.object(ui.Services,'start',return_value=False),patch.object(ui.WindowFrame,'install'),
              patch.object(CameraWorker,'run',idle)):
            w=ui.MainWindow()
            try:
                w.show()
                app.processEvents()
                assert not w.preview.isChecked() and not w.keyboard.dry_run
                assert not w.camera.isVisible() and not w.preview.isVisible()
                assert w.remove_profile.isEnabled()
                assert w.grab().save(str(Path(folder)/'home.png'))
                w.tabs.setCurrentWidget(w.settings_page)
                app.processEvents()
                assert all(x.isVisible() for x in (w.camera,w.preview,w.sensitivity,w.hand_choice))
                w.preview.setChecked(True)
                assert w.keyboard.dry_run
                w.preview.setChecked(False)
                for button in sorted(w.theme_buttons.buttons(),key=lambda b:b.isChecked()):
                    button.click()
                    app.processEvents()
                    assert ui.theme.current==button.property('themeKey')
                    assert store.read_json(store.SETTINGS,{})['Preferences']['theme']==ui.theme.current
                    assert not w.grab().isNull()
                w.updater.check_finished({'update_available':False})
                assert not w.update_error.text() and w.update_button.isHidden()
                with patch('zerotouch.updater.logging.error'):
                    w.updater.check_finished(None)
                assert w.update_error.text() and w.check_updates.isEnabled()
                w.tabs.setCurrentWidget(w.gesture_editor)
                assert w.tabs.currentWidget() is w.gesture_editor
                w.resize(680,480)
                w.show_calibration_tab()
                w.calibration_instruction('SAĞ EL • Tekrar 1/3 • Açık avuç')
                app.processEvents()
                assert w.tabs.tabBar().tabRect(w.tabs.count()-1).right()<w.tabs.width()
                assert w.image.geometry().bottom()<w.calibration_actions.itemAt(0).widget().geometry().top()
                w.tabs.setCurrentIndex(0)
                assert w.image.minimumHeight()==180
                with patch.object(ui.MessageBox,'exec',return_value=ui.MessageBox.No):
                    store.FIRST_RUN.unlink()
                    w.offer_tutorial()
                    assert store.FIRST_RUN.exists() and w.worker is None
                w.begin()
                app.processEvents()
                assert w.worker.motion.apps['sample.exe']['sensitivity']==160
                w.worker.calibrating=True
                with patch.object(ui.MessageBox,'information') as info:
                    w.start_tutorial()
                    info.assert_called_once()
                w.worker.calibrating=False
                for _ in range(2):
                    w.start_tutorial()
                    assert w.worker.tutorial_active and w.keyboard.dry_run
                    w.tutorial.force_close()
                    assert not w.worker.tutorial_active and not w.keyboard.dry_run
                w.request_stop()
                assert w.worker.wait(2000)
                app.processEvents()
                assert w.status.text()==ui.tr('Kamera kapalı') and w.start.isEnabled()
            finally:
                w.shutdown()
                w.quit_app()
                app.processEvents()
        print('PASS: isolated UI, six themes, startup, tabs, profiles, updates, tutorial and camera lifecycle')


if __name__=='__main__':
    main()
