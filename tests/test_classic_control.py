"""Klasik imleç yolu. Kamera, klavye ve gerçek fare kullanılmaz."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from zerotouch.mfy.hareket_profili import MotionProfile
from zerotouch.mfy.el_takibi import HandTracker
from zerotouch.mfy.kontrol_durumu import ClassicControl, InputGuard


class ClassicControlTests(unittest.TestCase):
    def test_visible_hand_then_point_without_full_palm(self):
        state = ClassicControl()
        for i in range(11):
            self.assertFalse(state.update(['Right'],False,i/10,''))
        self.assertTrue(state.active)
        state.update(['Right'],True,1.1,'')
        self.assertTrue(state.update(['Right'],True,1.15,''))
        self.assertFalse(state.update([],False,1.2,''))
        self.assertFalse(state.ready)

    def test_manual_enable_and_original_cursor_range(self):
        state = ClassicControl()
        state.enable()
        tracker = HandTracker()
        hand = [SimpleNamespace(x=.65,y=.45) for _ in range(21)]
        cursor = Mock()
        worker = SimpleNamespace(preview=False,emergency_event=Mock(is_set=lambda:False),
                                 isInterruptionRequested=lambda:False,_cursor=cursor)
        guard = InputGuard(worker,Mock())
        with patch('zerotouch.mfy.hareket_profili.profile_get',return_value={}):
            motion = MotionProfile()
            motion.adaptive = False
        with patch('zerotouch.mfy.kontrol_durumu.time.monotonic',return_value=1.):
            for i,x in enumerate((.65,.65,.775)):
                hand[8].x = x
                now = 1.+i*.05
                hands = tracker.update([hand],state.active,now)
                if state.update(hands,True,now,'') and guard.allow(now):
                    guard.perform(cursor.move,motion.target(hands['Right'],'Right',160,now))
        self.assertEqual([call.args[0] for call in cursor.move.call_args_list],
                         [(.5,.5),(1.,.5)])

    def test_pause_requires_clear_or_manual_enable(self):
        state = ClassicControl()
        state.pause()
        for i in range(16):
            self.assertFalse(state.update(['Left'],True,i/10,''))
        state.update([],False,1.6,'')
        self.assertFalse(state.paused)
        for i in range(14):
            state.update(['Left'],True,2.+i/10,'')
        self.assertTrue(state.ready)
