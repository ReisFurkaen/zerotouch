"""Sentetik el ölçümleriyle kontrol. Kamera ve MediaPipe modeli açılmaz."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from zerotouch.mfy.el_takibi import FingerFilter, HandSearch, _crop_hands, _focus, _palm_shift, _tile
from zerotouch.mfy.kamera_kontrolu import hand_geometry, sample_calibration


def hand(x=.5, y=.5, radius=.05):
    points = [SimpleNamespace(x=x,y=y,z=-.02) for _ in range(21)]
    points[0].y += radius
    points[9].y -= radius
    points[5].x -= .3*radius
    points[17].x += .3*radius
    return points


class HandSearchTests(unittest.TestCase):
    def setUp(self):
        self.rgb = np.zeros((480,640,3),np.uint8)
        self.search = HandSearch()
        self.detect = Mock(return_value=[])

    def update(self, hands, now, delay=.01):
        with patch('zerotouch.mfy.el_takibi.time.monotonic',return_value=now+delay):
            return self.search.update(self.rgb,hands,now,self.detect)

    def test_new_tile_requires_confirmation_then_loss_returns_no_hand(self):
        # İlk kesit 336 px, odak kesiti 134 px. Aynı elin boyu yaklaşık 34 px.
        self.detect.side_effect = [[hand()],[hand(radius=.125)],[]]
        self.assertEqual(self.update([],1.),[])
        result = self.update([],1.04)
        self.assertEqual(len(result),1)
        self.assertAlmostEqual(result[0][9].x,168/640,places=3)
        self.assertEqual(self.update([],1.08),[])

    def test_full_frame_and_crop_do_not_count_one_hand_twice(self):
        main = hand(168/640,168/480,.035)
        self.detect.return_value = [hand()]
        self.assertEqual(self.update([main],1.),[main])
        self.assertIsNone(self.search.pending)

    def test_second_hand_recovered_from_current_frame_only(self):
        left,right = hand(.25),hand(.75)
        self.assertEqual(self.update([left,right],1.),[left,right])
        self.detect.assert_not_called()
        self.detect.return_value = [hand(.54,.5,.18)]
        recovered = self.update([left],1.04)
        self.assertEqual(len(recovered),2)
        self.assertGreater(recovered[1][9].x,right[9].x)
        self.assertEqual(self.update([left],1.08,delay=.10),[left])

    def test_expired_candidate_cannot_confirm(self):
        self.detect.side_effect = [[hand()],[hand(radius=.125)]]
        self.assertEqual(self.update([],1.),[])
        self.assertEqual(self.update([],1.31),[])

    def test_invalid_or_late_measurements(self):
        bad = hand()
        bad[8].x = float('nan')
        self.assertEqual(self.update([bad,hand()[:20]],1.,delay=.10),[])
        self.detect.assert_not_called()

    def test_movement_between_scans_gets_priority_once(self):
        self.update([],1.)
        self.rgb[100:190,460:560] = 220
        self.update([],1.04)
        self.update([],1.13)
        patch = self.detect.call_args.args[0]
        self.assertEqual(patch.shape[:2],(250,250))
        self.assertEqual(patch.max(),220)
        self.rgb[280:350,80:160] = 220
        self.update([],1.25)
        self.assertEqual(self.detect.call_args.args[0].shape[:2],(336,336))

    def test_exposure_change_does_not_redirect_scan(self):
        self.update([],1.)
        self.rgb.fill(110)
        self.update([],1.12)
        self.assertFalse(self.search.scanned_motion)
        self.assertEqual(self.search.tile,2)

    def test_stationary_search_interleaves_finer_regions_without_extra_calls(self):
        for i in range(10):
            self.update([],1.+i*.125)
        sizes = [call.args[0].shape[0] for call in self.detect.call_args_list]
        self.assertEqual(sizes,[336]*6+[221,336,336,221])

    def test_texture_shift_guides_search_but_never_creates_a_hand(self):
        previous = np.zeros((240,320),np.uint8)
        previous[90:150,130:190] = np.random.default_rng(1).integers(0,256,(60,60),dtype=np.uint8)
        current = np.roll(previous,(-7,19),axis=(0,1))
        shift = _palm_shift(previous,current,hand())
        self.assertEqual(shift,(19/320,-7/240))
        self.assertEqual(_palm_shift(current,current,hand()),(0.,0.))
        self.update([hand()],1.)
        with patch('zerotouch.mfy.el_takibi._palm_shift',return_value=shift):
            self.assertEqual(self.update([],1.04),[])

    def test_small_finger_noise_damped_without_delaying_palm(self):
        fingers = FingerFilter()
        fingers.update({'Right':hand()},1.,self.rgb.shape)
        moved = hand(.53)
        moved[8].x += 2/640
        moved[12].x += 12/640
        result = fingers.update({'Right':moved},1.04,self.rgb.shape)['Right']
        self.assertEqual(result[9].x,.53)
        self.assertTrue(.53 < result[8].x < moved[8].x)
        self.assertEqual(result[12].x,moved[12].x)
        self.assertEqual(moved[8].x,.53+2/640)

    def test_missing_hand_resets_finger_filter(self):
        fingers = FingerFilter()
        fingers.update({'Left':hand()},1.,self.rgb.shape)
        self.assertEqual(fingers.update({},1.04,self.rgb.shape),{})
        returned = hand()
        returned[8].x += .002
        self.assertIs(fingers.update({'Left':returned},1.08,self.rgb.shape)['Left'],returned)

    def test_stretched_crop_maps_back_to_original_frame(self):
        region = _focus(hand(.92,.85),640,480)
        x,y,side,sx,sy = region
        self.assertGreater(sx,sy)
        self.assertEqual(x+side,640)
        self.detect.return_value = [hand(.7,.6)]
        points, = _crop_hands(self.rgb,region,self.detect)
        self.assertAlmostEqual(points[8].x,(x+.7*side)/640)
        self.assertAlmostEqual(points[8].y,(y+.6*side)/480)

    def test_landscape_and_portrait_scan_cover_edges(self):
        for w,h in ((1280,720),(480,640)):
            covered = np.zeros((h,w),bool)
            for index in range(6):
                x,y,side,_,_ = _tile(w,h,index)
                covered[y:y+side,x:x+side] = True
            self.assertTrue(covered.all())

    def test_profile_geometry_consistent_across_aspects_and_calibration(self):
        for width,height in ((640,480),(1280,720)):
            aspect = width/height
            points = hand(radius=.1)
            points[5].x = points[17].x = .5
            points[4].x += .022/aspect
            points[6].x += .04/aspect
            points[6].y += .04
            points[8].x += .08/aspect
            points[4].x += .08/aspect
            angles,pinch,gap,scale = hand_geometry(points,aspect)
            self.assertAlmostEqual(angles[0],90.)
            self.assertAlmostEqual(scale,.11)
            self.assertAlmostEqual(pinch,.2)
            session = Mock(hand='Right')
            sample_calibration(session,{'Right':points},1.,(height,width,3))
            session.update.assert_called_once_with(angles+[pinch,gap],1.)
