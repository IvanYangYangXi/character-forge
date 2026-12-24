import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
from trace_transfer import transfer,ledger,thin_ridges
class Transfer(unittest.TestCase):
 def test_direction(self):
  p=[[0,0],[1,0],[2,0]]
  r=transfer(p,p[::-1])
  self.assertEqual((r['axis_deg'],r['directed_deg']),(0.,180.))
 def test_smoothing(self):
  r=transfer([[0,0],[1,1],[2,0]],[[0,0],[1,0],[2,0]])
  self.assertTrue(r['observed_turn_deg']>85 and r['built_turn_deg']==0)
 def test_missing(self):
  self.assertEqual(ledger([1,2],[2])['missing'],[1])
  with self.assertRaises(ValueError):ledger([1],[1,1])
 def test_invalid(self):
  with self.assertRaises(ValueError):transfer([[1,0]]*3,[[1,1]]*3)
 def test_translucency(self):
  a=np.full((40,40,3),194.)
  a[:,19:21]-=7.
  z,c,h,g=thin_ridges(a)
  self.assertTrue(c[20,19]>.12 and z[20,19].real<-.9 and c[20,5]<.01)

 def test_seam(self):
  from trace_transfer import dark_edge_jump
  x=np.linspace(-11,11,89)
  a=np.tile(130+70*np.tanh(x*.26),(70,1))
  b=a.copy()
  b[32:40]=130+70*np.tanh(x*1.8)
  z=dark_edge_jump(b)[0]
  self.assertTrue(z[35]>2*z[8])
  with self.assertRaises(ValueError):dark_edge_jump([[1,2,3]])
