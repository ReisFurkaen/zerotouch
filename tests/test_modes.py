import unittest
from zerotouch.mfy.control_modes import SinglePinch
from zerotouch.mfy.kamera_jestleri import ExtraGestures,WindowPinch

class Modes(unittest.TestCase):
    def test_pinch_drag_is_not_click(self):
        p = SinglePinch()
        for stamp in (0,.05):
            p.update(1,.3,.5,(0,0),stamp)
        p.update(.1,.3,.5,(0,0),.1)
        self.assertEqual(p.update(.1,.3,.5,(0,0),.14),'pending')
        self.assertEqual(p.update(.1,.3,.5,(.1,0),.2),'pending')
        self.assertEqual(p.update(.1,.3,.5,(.1,0),.26),'drag')
        p.update(1,.3,.5,(.1,0),.3)
        self.assertIsNone(p.update(1,.3,.5,(.1,0),.36))
    def test_single_pinch_threshold(self):
        p = SinglePinch()
        for stamp,ratio in ((0,1),(.05,1),(.1,.1),(.15,.1)):
            p.update(ratio,.3,.5,(0,0),stamp)
        self.assertEqual(p.update(.1,.3,.5,(0,0),.39),'pending')
        self.assertEqual(p.update(.1,.3,.5,(0,0),.40),'drag')

    def test_double_pinch_toggles_window(self):
        p = WindowPinch()
        for i,ratio in enumerate((1,.1,1,.1,1)):
            for offset in (0,.06):
                action = p.update(ratio,.3,.5,(0,0),i*.12+offset,1)
        self.assertEqual(action,'toggle')

    def test_secondary_actions(self):
        e=ExtraGestures(); e.left(True,1); self.assertEqual(e.left(False,1.2),'show')
        e=ExtraGestures(); e.left(True,1); self.assertEqual(e.left(True,1.61),'wheel')
        self.assertIsNone(e.left(False,1.7))
        e=ExtraGestures(); e.swipe((0,0),1); self.assertEqual(e.swipe((.1,0),1.1),('tab',1))

if __name__=='__main__': unittest.main()
