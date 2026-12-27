import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import numpy as np
from zerotouch.mfy.kisi_takibi import OwnerLock, Person, Vision
from zerotouch.mfy.kontrol_durumu import ControlState
from zerotouch.mfy.kamera_kalibrasyon import StableHand


def person(x=.5, right=.68, left=.32):
    return Person((x,.32),.36,(100,120,115),{
        11:(x-.18,.32),12:(x+.18,.32),13:(x-.18,.6),14:(x+.18,.6),
        15:(left,.48),16:(right,.48)})


def hand(x):
    return [SimpleNamespace(x=x,y=.48)]*21


class TrackingTests(unittest.TestCase):
    def setUp(self):
        self.lock = OwnerLock()
        self.owner = person()
        for i in range(6):
            self.lock.select([self.owner],i*.1)

    def test_hand_only_without_elbow_and_without_body(self):
        vision = Vision()
        vision.mp = Mock()
        vision.hands = Mock()
        vision.pose = Mock()
        right = hand(.68)
        result = SimpleNamespace(hand_landmarks=[right],
            handedness=[[SimpleNamespace(category_name='Right',score=.95)]])
        vision.hands.detect_for_video.return_value = result
        self.owner.joints.pop(14)
        image = np.zeros((48,64,3),dtype=np.uint8)
        vision.pose.detect_for_video.return_value.pose_landmarks = [Mock()]
        with patch.object(Person,'from_pose',return_value=self.owner):
            self.assertEqual(vision.detect(image,1000,1.),{'Right':right})
        self.assertTrue(vision.hand_only)
        self.assertEqual(vision.detect(image,1100,1.1),{'Right':right})
        vision.pose.detect_for_video.assert_called_once()
        vision.pose.detect_for_video.return_value.pose_landmarks = []
        self.assertEqual(vision.detect(image,1800,1.8),{'Right':right})
        result.hand_landmarks = []
        self.assertEqual(vision.detect(image,1850,1.85),{})

    def test_relaxed_palm_with_high_thumb_threshold(self):
        profile = dict(open=[128,141,152,155,172],close=[83,106,131,141,165],pinch_open=1.05)
        palm = StableHand(profile)
        state = ControlState()
        for i in range(26):
            angles = [160,160,156,148,159+i%3]
            digits = palm.update(angles,i/20)
            state.update(['Left'],palm.relaxed_palm(1.2,angles[4],learn=True),i/20,'Kilitli')
        self.assertTrue(state.ready)
        self.assertTrue(digits[4])
        self.assertFalse(palm.relaxed_palm(.7,159))
        self.assertEqual(profile['open'][4],172)
        for i in range(3):
            digits = palm.update([160,160,90,90,110],1.4+i*.05)
        self.assertFalse(digits[4])
        self.assertFalse(palm.relaxed_palm(1.2,110))

    def test_short_dropout_requires_same_open_hand(self):
        for side,reason,fast in [('Right','Kilitli',True),('Left','Kilitli',False),
                                 ('Right','Eller belirsiz',False)]:
            state = ControlState()
            for i in range(30):
                state.update(['Right'],True,i/20,'Kilitli')
            self.assertFalse(state.update([],False,1.5,reason))
            self.assertFalse(state.ready)
            self.assertFalse(state.update([side],True,1.55,'Kilitli'))
            for i in range(32,42):
                state.update([side],True,i/20,'Kilitli')
            self.assertEqual(state.ready,fast)

    def test_brief_label_flip_needs_two_stationary_wrists(self):
        self.lock.associate(self.owner,[],[hand(.32),hand(.68)],.55)
        left,right = hand(.33),hand(.67)
        result = SimpleNamespace(hand_landmarks=[left,right],
            handedness=[[SimpleNamespace(category_name='Right',score=.9)]]*2)
        self.assertEqual(self.lock.hands_only(result,.6),{'Left':left,'Right':right})
        self.assertFalse(self.lock.hands_only(result,.81))

    def test_hand_only_overlap_freezes(self):
        result = SimpleNamespace(hand_landmarks=[hand(.48),hand(.52)],
            handedness=[[SimpleNamespace(category_name=side,score=.95)] for side in ('Left','Right')])
        self.assertFalse(self.lock.hands_only(result,.6))

    def test_no_acquisition_in_group(self):
        lock = OwnerLock()
        for i in range(10):
            self.assertIsNone(lock.select([self.owner,person(.7)],i*.1))
        self.assertIsNone(lock.anchor)

    def test_foreign_hand_and_reordered_poses(self):
        people = [person(.22,.22,.09),self.owner]
        self.assertIs(self.lock.select(people,.6),self.owner)
        right = hand(.68)
        self.assertEqual(self.lock.associate(self.owner,people,[hand(.22),right],.6),{'Right':right})
        self.assertFalse(self.lock.associate(self.owner,[self.owner,person(.72,.69,.9)],[right],.65))

    def test_partial_foreign_pose_blocks_nearby_wrist(self):
        self.assertFalse(self.lock.associate(self.owner, [self.owner], [hand(.68)], .6, [(.69,.48)]))

    def test_crossing_freezes_then_uses_arm_identity(self):
        self.lock.associate(self.owner,[],[hand(.68),hand(.32)],.6)
        overlap = person(right=.49,left=.51)
        self.assertFalse(self.lock.associate(overlap,[overlap],[hand(.49),hand(.51)],.7))
        crossed = person(right=.36,left=.64)
        right,left = hand(.36),hand(.64)
        self.assertEqual(self.lock.associate(crossed,[crossed],[left,right],.95),
                         {'Right':right,'Left':left})
        self.assertEqual(self.lock.associate(crossed,[crossed],[left],1.),{'Left':left})

    def test_loss_requires_new_lock(self):
        self.assertIsNone(self.lock.select([],1.3))
        self.assertTrue(self.lock.lost)
        self.assertIsNone(self.lock.select([self.owner],1.4))

    def test_neutral_gate_after_loss_and_mode_change(self):
        state = ControlState()
        for i in range(12):
            state.update(['Left'],True,i*.1,'')
        self.assertTrue(state.ready)
        self.assertFalse(state.update(['Left','Right'],False,1.2,''))
        self.assertFalse(state.update(['Left','Right'],False,1.4,''))
        self.assertFalse(state.update([],False,1.5,'Takip kayıp'))
        for i in range(20):
            self.assertFalse(state.update(['Right'],False,1.6+i*.1,''))
        state.pause()
        for i in range(20):
            self.assertFalse(state.update(['Right'],True,4+i*.1,''))
