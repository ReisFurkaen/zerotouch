import os
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from zerotouch.tanilama import Performance
from zerotouch.mfy.kontrol_durumu import ControlState
from zerotouch.mfy.kamera_imlec import AdaptiveCursorFilter


class PerformanceTests(unittest.TestCase):
    def test_idle_load_and_resume(self):
        camera, worker = Mock(), SimpleNamespace()
        image = SimpleNamespace(shape=(480,640,3))
        vision = SimpleNamespace(reason='',environment='')
        with patch('zerotouch.tanilama.SystemLoad') as load, patch('zerotouch.tanilama.time.monotonic') as clock:
            clock.return_value = 0
            monitor = Performance()
            monitor.level = 3
            load.return_value.values = (95,None,50)
            for t,active,level in [(4,False,0),(9,True,2),(18,True,1)]:
                clock.return_value = t
                camera.captured_at = t-.05
                self.assertTrue(monitor.record(camera,active,image,worker,vision))
                camera.configure.assert_called_with(level)
                self.assertEqual(worker.metrics["fps_limit"], {0:8,1:15,2:24}[level])
                self.assertEqual("Bekleme modu" in monitor.status, not active)
            self.assertAlmostEqual(worker.metrics['latency_ms'],50)
            self.assertIsNone(worker.metrics['gpu'])
            monitor.close()
            load.return_value.close.assert_called_once()

    @unittest.skipUnless(os.getenv('ZEROTOUCH_SOAK')=='1','Uzun kontrol isteğe bağlı')
    def test_two_hours_of_control_samples(self):
        state = ControlState()
        cursor = AdaptiveCursorFilter()
        start = time.perf_counter()
        for i in range(2*3600*30):
            t = i/30
            if i%900 == 0:
                self.assertFalse(state.update([],False,t,'Takip kayıp'))
                cursor.reset()
            elif state.update(['Right'],True,t,''):
                pos = cursor.update((i%1920,i%1080),t)
                self.assertTrue(0<=pos[0]<1920 and 0<=pos[1]<1080)
        self.assertTrue(state.ready)
        self.assertLess(time.perf_counter()-start,2*3600)
