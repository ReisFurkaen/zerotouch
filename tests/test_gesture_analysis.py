"""Yalnızca sentetik ölçümler. Kamera ve masaüstü girdisi kullanılmaz."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from zerotouch.mfy.jest_analizi import GestureHistory, SessionFit, depth_features
from zerotouch.mfy.kamera_kalibrasyon import DEFAULT, load_profile_sources


def point(x,y,z=0.):
    return SimpleNamespace(x=x,y=y,z=z)


def world_hand():
    pts = [point(0.,0.) for _ in range(21)]
    for start,x in ((1,-.05),(5,-.03),(9,0.),(13,.015),(17,.03)):
        for i in range(4):
            pts[start+i] = point(x,.08+.02*i)
    return SimpleNamespace(world=pts)


class GestureAnalysisTests(unittest.TestCase):
    def test_projected_overlap_with_depth_is_not_a_click(self):
        hand = world_hand()
        hand.world[4] = point(-.03,.14,.06)
        angles,pinch,_ = depth_features(hand,[145]*5,.01,.4,True)
        self.assertGreater(pinch,DEFAULT['pinch_open'])
        self.assertGreater(angles[0],145)

    def test_missing_or_invalid_world_falls_back(self):
        raw = ([165]*5,.3,.4)
        hand = world_hand()
        hand.world[4].z = float('nan')
        for source in (hand,[],SimpleNamespace(world=[])):
            self.assertEqual(depth_features(source,*raw,False),raw)

    def test_saved_profile_even_if_equal_to_default_is_protected(self):
        with patch('zerotouch.mfy.kamera_kalibrasyon.profile_get',return_value={'Left':DEFAULT.copy()}):
            _,missing = load_profile_sources()
        self.assertEqual(missing,{'Right'})

    def test_relaxed_open_hand_adjusts_only_local_profile(self):
        fit,profile = SessionFit(),DEFAULT.copy()
        for i in range(9):
            fit.learn(profile,[158,161,156,145,145],1.,.95,i*.05)
        self.assertTrue(fit.done)
        self.assertLess(profile['open'][3],DEFAULT['open'][3])
        self.assertLess(profile['pinch_close'],profile['pinch_open'])
        self.assertEqual(DEFAULT['open'][3],155)

    def test_low_quality_or_pinched_hand_does_not_train(self):
        fit,profile = SessionFit(),DEFAULT.copy()
        for i in range(24):
            fit.learn(profile,[170]*5,1. if i%2 else .15,.5 if i%2 else 1.,i*.05)
        self.assertFalse(fit.done)
        self.assertEqual(profile,DEFAULT)

    def test_single_frame_transition_is_not_confirmed(self):
        history = GestureHistory()
        for i in range(4):
            history.observe([True]*5,1.,DEFAULT,1.,i*.04)
        self.assertFalse(history.observe([True]*5,.1,DEFAULT,1.,.16)[2])
        history.observe([True]*5,.1,DEFAULT,1.,.20)
        self.assertTrue(history.observe([True]*5,.1,DEFAULT,1.,.24)[2])

    def test_sudden_position_jump_blocks_measurement(self):
        history = GestureHistory()
        pts = [point(.2+i*.004,.4+i*.003) for i in range(21)]
        self.assertGreater(history.quality(pts,(480,640),1.),.55)
        for p in pts:
            p.x += .5
        self.assertLess(history.quality(pts,(480,640),1.04),.55)
