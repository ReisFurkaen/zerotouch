import unittest
from zerotouch.mfy.control_modes import PinchMotion,ModeStability,SinglePinch
from zerotouch.mfy.kamera_kalibrasyon import AutoCalibration,load_profiles,valid_profile

class Ergonomics(unittest.TestCase):
    def test_spike_then_click(self):
        p = SinglePinch()
        for stamp in (0,.05):
            p.update(1,.3,.5,(0,0),stamp,scale=.1)
        for stamp in (.1,.14):
            p.update(.1,.3,.5,(0,0),stamp,scale=.1)
        self.assertEqual(p.update(.1,.3,.5,(.04,0),.16,scale=.1),'pending')
        p.update(.1,.3,.5,(0,0),.19,scale=.1)
        p.update(1,.3,.5,(0,0),.2,scale=.1)
        self.assertEqual(p.update(1,.3,.5,(0,0),.25,scale=.1),'click')
    def test_scale_and_sustained_movement(self):
        for scale in (.1,.2):
            m=PinchMotion(); self.assertFalse(m.moved(scale*.25,1,scale))
            self.assertTrue(m.moved(scale*.25,1.06,scale))
    def test_long_hold_still_drags(self):
        p = SinglePinch()
        for stamp in (0,.05):
            p.update(1,.3,.5,(0,0),stamp)
        for stamp in (.1,.14):
            p.update(.1,.3,.5,(0,0),stamp)
        self.assertEqual(p.update(.1,.3,.5,(0,0),.51),'drag')
        p.update(1,.3,.5,(0,0),.55)
        self.assertIsNone(p.update(1,.3,.5,(0,0),.61))
    def test_brief_loss_preserves_mode(self):
        m=ModeStability(); self.assertTrue(m.update(['Left','Right'],0))
        self.assertFalse(m.update(['Right'],.1)); self.assertTrue(m.update(['Left','Right'],.15))
        self.assertEqual(m.current,frozenset(['Left','Right']))
    def test_confirmed_switch(self):
        m=ModeStability(); m.update(['Left'],0)
        self.assertFalse(m.update(['Left','Right'],.1)); self.assertTrue(m.update(['Left','Right'],.29))
        self.assertFalse(m.update(['Right'],.3)); self.assertTrue(m.update(['Right'],.53))
    def test_relaxed_calibration_and_existing_profiles(self):
        c=AutoCalibration(['Right'],0)
        self.assertTrue(c.matches([140,145,143,141,130,.9,.5],'Right','open'))
        self.assertFalse(c.matches([80,85,90,80,100,.9,.5],'Right','open'))
        self.assertTrue(all(valid_profile(p) for p in load_profiles().values()))

if __name__=='__main__': unittest.main()
