import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
import head_regions as h
class Layers(unittest.TestCase):
 def test_extents(self):
  y=h.edge_transition([np.arange(101),np.zeros(101)])
  self.assertTrue(np.isnan(y['core'][1]))
  self.assertAlmostEqual(y['outer'][0]-y['core'][0],y['width'][0])
  self.assertLess(y['core'][0],0)
 def test_shell(self):
  a=np.r_[np.eye(3),np.zeros((1,3))]
  self.assertLess(h.rigid_residual(a,a[:,[1,2,0]]+3),1.e-8)
  self.assertGreater(h.rigid_residual(a,-a),.1)
  with self.assertRaises(ValueError):h.rigid_residual(a,a[:3])
