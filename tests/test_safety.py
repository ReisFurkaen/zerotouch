import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from zerotouch.mfy.kamera_akis import LatestCamera, _capture
from zerotouch.mfy.kontrol_durumu import InputGuard


class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.worker = SimpleNamespace(preview=False, emergency_event=threading.Event(),
            isInterruptionRequested=lambda:False, _cursor=Mock())
        self.api = Mock()
        self.api.GetAsyncKeyState.return_value = 0
        self.guard = InputGuard(self.worker,self.api)
        self.guard.allow(time.monotonic())

    def test_emergency_releases_owned_inputs_only(self):
        self.guard.mouse(2)
        self.api.GetAsyncKeyState.side_effect = lambda k: 0x8000 if k==17 else 0
        self.api.keybd_event.side_effect = lambda *args: self.worker.emergency_event.set()
        self.guard.chord([17,65,66])
        self.guard.stop()
        self.guard.click()
        self.assertEqual([c.args[0] for c in self.api.mouse_event.call_args_list],[2,4])
        self.assertEqual([c.args[:3] for c in self.api.keybd_event.call_args_list],[(65,0,0),(65,0,2)])
        self.worker._cursor.freeze.assert_called_once()

    def test_stale_frame_cancels_drag(self):
        self.guard.mouse(2)
        self.guard.deadline = time.monotonic()-1
        self.guard.watchdog()
        self.assertTrue(self.guard.expired)
        self.assertFalse(self.guard.allow(time.monotonic()))
        self.api.mouse_event.assert_called_with(4,0,0,0,0)

    def test_driver_timeout_and_reconnect(self):
        camera = LatestCamera(0)
        process = camera.process = Mock()
        camera.stop = SimpleNamespace(value=0)
        camera.deadline = 0
        camera.lock = threading.Lock()
        camera.meta = [0,0,0,0]
        process.is_alive.side_effect = [True,True,False,False]
        self.assertEqual(camera.read(),(False,None))
        process.terminate.assert_called_once()
        self.assertEqual(camera.backend,1)
        self.assertEqual(camera.restarts,1)
        camera.retry_at = 0
        def reconnect():
            camera.process = Mock()
            camera.deadline = time.monotonic()+1
            camera.lock = threading.Lock()
            camera.meta = [1,time.monotonic(),1,1]
            camera.sequence = 0
            camera.buffer = bytearray([1,2,3])
        with patch.object(camera,'_start',reconnect):
            ok, frame = camera.read()
        self.assertTrue(ok)
        self.assertEqual(frame.tolist(),[[[1,2,3]]])

    def test_delayed_consumer_keeps_fresh_camera(self):
        camera = LatestCamera(0)
        camera.deadline = 0
        camera.process = Mock()
        camera.lock = threading.Lock()
        camera.meta = [2,time.monotonic(),1,1]
        camera.buffer = bytearray(3)
        self.assertTrue(camera.read()[0])
        self.assertEqual(camera.restarts,0)
        camera.process.terminate.assert_not_called()

    def test_short_read_failure_does_not_reopen_driver(self):
        import numpy as np
        stop = SimpleNamespace(value=0)
        def read():
            if driver.read.call_count == 1:
                return False,None
            stop.value = 1
            return True,np.zeros((480,640,3),np.uint8)
        driver = Mock()
        driver.read.side_effect = read
        meta = [0]*4
        with patch('cv2.VideoCapture',return_value=driver) as create, \
             patch('multiprocessing.parent_process',return_value=Mock()),patch('time.sleep'):
            _capture(0,SimpleNamespace(value=0),bytearray(640*480*3),meta,threading.Lock(),stop)
        create.assert_called_once()
        driver.set.assert_not_called()
        driver.release.assert_called_once()
        self.assertEqual(meta[0],1)
