"""Regression checks using synthetic input, isolated storage and mock Windows calls."""
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from zerotouch import app_storage as storage
from zerotouch import gesture_editor as editor
from zerotouch import tanilama
from zerotouch.mfy.kamera_kalibrasyon import DEFAULT, restore_profiles, save_profiles
from zerotouch.mfy.kamera_kontrolu import CameraWorker, fit_frame
from zerotouch.mfy.kisi_takibi import OwnerLock, Person
from zerotouch.mfy.kontrol_durumu import ClassicControl, InputGuard
from zerotouch.mfy.window_geometry import desktop_point, drag_window


class ControlRegression(unittest.TestCase):
    def test_tutorial_reentry_never_sends_input(self):
        worker=SimpleNamespace(preview=False,tutorial_active=False,emergency_event=threading.Event(),
                               isInterruptionRequested=lambda:False,_cursor=None,commands=Mock())
        worker.emergency_pause=lambda:CameraWorker.emergency_pause(worker)
        api=Mock()
        guard=worker.inputs=InputGuard(worker,api)
        guard.allow(time.monotonic())
        guard.mouse(2)
        CameraWorker.enter_tutorial(worker)
        self.assertEqual([c.args[0] for c in api.mouse_event.call_args_list],[2,4])
        CameraWorker.leave_tutorial(worker)
        CameraWorker.enter_tutorial(worker)
        worker.emergency_event.clear()
        guard.allow(time.monotonic())
        api.reset_mock()
        guard.click()
        guard.chord([17,67])
        guard.perform(api.SetCursorPos,(5,5))
        self.assertFalse(api.mock_calls)
        self.assertFalse(any(isinstance(c.args[0],tuple) for c in worker.commands.put.call_args_list))

    def test_lost_person_cannot_be_renewed_by_a_hand(self):
        lock=OwnerLock()
        person=Person((.5,.4),.3,(80,80,80),{})
        for t in (0,.25,.5):lock.select([person],t)
        frame=SimpleNamespace(hand_landmarks=[[SimpleNamespace(x=.7,y=.4)]*21],
            handedness=[[SimpleNamespace(category_name='Right',score=.99)]])
        self.assertTrue(lock.hands_only(frame,.7))
        self.assertFalse(lock.hands_only(frame,1.25))
        self.assertTrue(lock.lost)
        self.assertIsNone(lock.select([person],1.3))

    def test_long_loss_requires_activation_and_neutral(self):
        state=ClassicControl()
        for i in range(45):state.update(['Left','Right'],True,i/30,'')
        self.assertTrue(state.ready)
        state.update([],False,12.,'')
        for i in range(40):
            self.assertFalse(state.update(['Left','Right'],False,13+i/30,''))
        self.assertFalse(state.ready)
        state.update(['Left','Right'],True,14.5,'')
        self.assertTrue(state.update(['Left','Right'],True,14.55,''))

    def test_closed_window_is_released(self):
        with patch('win32gui.IsWindow',return_value=False):
            self.assertEqual(drag_window(123,Mock(),(.5,.5),None,'right_move',Mock()),(None,None))

    def test_secondary_monitor_and_aspect(self):
        bounds=(-1920,-240,4480,1680)
        self.assertEqual(desktop_point((0,0),bounds),(-1920,-240))
        self.assertEqual(desktop_point((1,1),bounds),(2559,1439))
        for h,w,expected in [(720,1280,(360,640)),(600,800,(480,640)),(640,480,(480,360))]:
            self.assertEqual(fit_frame(np.zeros((h,w,3),np.uint8),640,480).shape[:2],expected)


class StorageRegression(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        self.enterContext(patch.multiple(storage,PROFILES=self.folder/'profiles.json',
                                         SETTINGS=self.folder/'settings.json'))

    def test_invalid_sections_preserve_other_data(self):
        storage.write_json(storage.SETTINGS,{'Test':None,'Other':{'keep':1}})
        settings=storage.Settings('ZeroTouchTest','Test')
        self.assertEqual(settings.value('unknown',12),12)
        settings.setValue('new',2)
        self.assertEqual(storage.read_json(storage.SETTINGS,{})['Other']['keep'],1)
        storage.write_json(storage.PROFILES,[])
        self.assertEqual(storage.profile_get('applications',{}),{})
        storage.write_json(storage.PROFILES,{'gestures':{'rules':[None,{}]},
            'applications':{'a.exe':{'sensitivity':135},'b.exe':None}})
        self.assertEqual(editor.load(),{'disabled':[],'rules':[]})
        self.assertEqual(storage.profile_get('applications',{}),{'a.exe':{'sensitivity':135,'fatigue':False}})

    def test_bad_calibration_does_not_replace_backup(self):
        storage.profile_set('hands_backup',DEFAULT)
        storage.profile_set('hands',{'Right':{}})
        self.assertTrue(save_profiles({'Right':DEFAULT,'Left':DEFAULT}))
        self.assertTrue(restore_profiles())
        self.assertEqual(storage.profile_get('hands',None),DEFAULT)

    def test_failed_edit_is_not_applied(self):
        view=SimpleNamespace(data={'disabled':[],'rules':[]},items=Mock(currentRow=lambda:0),
                             keys=['cursor'],owner=Mock())
        view.commit=lambda data:editor.GestureEditor.commit(view,data)
        with patch.object(editor,'save',side_effect=OSError()),patch.object(editor.QMessageBox,'warning'):
            editor.GestureEditor.remove(view)
        self.assertEqual(view.data['disabled'],[])

    def test_overlap(self):
        rule=dict(hand='Right',pose='index',trigger='hold',direction='none')
        self.assertTrue(editor.conflicts(rule,{**rule,'hand':'Either'}))
        self.assertFalse(editor.conflicts(rule,{**rule,'hand':'Left'}))

    def test_unique_reports(self):
        with patch.object(tanilama,'DATA_DIR',self.folder),patch.object(tanilama.time,'strftime',return_value='same'):
            self.assertNotEqual(tanilama.diagnostic_report(None,'a'),tanilama.diagnostic_report(None,'b'))

