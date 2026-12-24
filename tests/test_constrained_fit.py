import unittest
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
from constrained_fit import pose_block, gravity_guide


class ConstrainedFit(unittest.TestCase):
    def test_rotates_without_sculpting_or_following_bad_landmark(self):
        a = np.array([[1,2,8],[0,22,2],[10,20,30],[2,10,13]],float)
        p, q = np.array([3,1,9]), np.array([5,4,2])
        b = (a-p) @ [[0,1,0],[-1,0,0],[0,0,1]] + q
        m,t,d = pose_block(a,b,p,q,limit_deg=90)
        np.testing.assert_allclose(a@m+t,b,atol=1e-8)
        with self.assertRaises(ValueError):
            pose_block(a,b,p,q,limit_deg=10)
        b[-1] += 20
        m,t,d = pose_block(a,b,p,q,limit_deg=100,weights=[1,1,1,.001])
        np.testing.assert_allclose(p@m+t,q)
        np.testing.assert_allclose(m.T@m,np.eye(3),atol=1e-8)
        self.assertAlmostEqual(np.linalg.det(m),1)
        self.assertGreater(d["peak_mm"],30)
        with self.assertRaises(ValueError):
            pose_block(b,b,p,q,limit_deg=100,weights=[1,1,0,1])

    def test_free_fall(self):
        a = [[0,0,5],[2,0,5],[2,1,5],[2,1,2]]
        result,d = gravity_guide(a,bend_length_mm=0)
        np.testing.assert_allclose(result,[[0,0,5],[2,0,5],[2,0,4],[2,0,1]])
        self.assertLess(d["energy_after"],d["energy_before"])

    def test_bending(self):
        a = np.column_stack((np.arange(21)*10,np.zeros((21,2))))
        flexible,d = gravity_guide(a,bend_length_mm=22)
        stiff,e = gravity_guide(a,bend_length_mm=60)
        for b, report in [(flexible,d),(stiff,e)]:
            self.assertLess(report["length_error_mm"],1e-9)
            self.assertLess(report["energy_after"],report["energy_before"])
            np.testing.assert_allclose(a[:2],b[:2])
            self.assertTrue(np.all(np.diff(b[1:,2])<0))
        self.assertGreater(stiff[-1,0],flexible[-1,0])
        self.assertGreater(stiff[-1,2],flexible[-1,2])
        with self.assertRaises(ValueError):
            gravity_guide(a,bend_length_mm=60,max_iter=1)
        with self.assertRaises(ValueError):
            gravity_guide(a*0,bend_length_mm=60)


if __name__ == '__main__':
    unittest.main()
