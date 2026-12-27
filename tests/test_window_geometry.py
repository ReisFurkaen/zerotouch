import unittest
from zerotouch.mfy.window_geometry import corner_rect,WindowGeometry

class WindowGeometryTests(unittest.TestCase):
    rect=(100,200,900,800)
    left=(.2,.3); right=(.7,.7); screen=(1000,1000)
    def test_horizontal_only(self):
        self.assertEqual(corner_rect(self.rect,self.left,self.right,self.left,(.8,.7),self.screen),(100,200,1000,800))
    def test_vertical_only(self):
        self.assertEqual(corner_rect(self.rect,self.left,self.right,self.left,(.7,.8),self.screen),(100,200,900,900))
    def test_left_corner_keeps_right_fixed(self):
        self.assertEqual(corner_rect(self.rect,self.left,self.right,(.1,.2),self.right,self.screen),(0,100,900,800))
    def test_parallel_motion_translates(self):
        self.assertEqual(corner_rect(self.rect,self.left,self.right,(.3,.4),(.8,.8),self.screen),(200,300,1000,900))
    def test_crossing_has_positive_minimum(self):
        r=corner_rect(self.rect,self.left,self.right,(.9,.9),(.1,.1),self.screen)
        self.assertGreaterEqual(r[2]-r[0],200); self.assertGreaterEqual(r[3]-r[1],120)
    def test_left_move_and_handoff(self):
        g=WindowGeometry()
        self.assertEqual(g.update('left_move',self.rect,self.right,self.left,self.screen),self.rect)
        moved=g.update('left_move',self.rect,(.9,.9),(.3,.4),self.screen)
        self.assertEqual(moved,(200,300,1000,900))
        self.assertEqual(g.update('corners',moved,self.right,self.left,self.screen),moved)
        self.assertEqual(g.update('right_move',moved,self.right,None,self.screen),moved)

if __name__=='__main__': unittest.main()
