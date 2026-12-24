import unittest,sys
import numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
from head_regions import edge_transition
class Transition(unittest.TestCase):
 def test_ramp(self):
  a=np.linspace(-10,10,81);p=np.clip((a-1)/10+.5,0,1)*140
  r=edge_transition([p],.25)
  self.assertTrue(r['valid'][0]);self.assertAlmostEqual(r['position'][0],1)
  self.assertAlmostEqual(r['width'][0],8)
 def test_invalid_scans(self):
  s=np.arange(21);r=edge_transition([s,-s*6,90*(s%2),np.r_[np.zeros(6),np.ones(4)*120,np.zeros(5),np.ones(6)*120]])
  self.assertFalse(r['valid'].any());self.assertTrue(np.isnan(r['width']).all())
 def test_malformed(self):
  for p in ([[0]*7],[[float('nan')]*21],np.zeros(40)):
   with self.assertRaises(ValueError):edge_transition(p)
  with self.assertRaises(ValueError):edge_transition(np.zeros((3,21)),0)

 def test_main_opening(self):
  from head_regions import opening_components
  a=np.zeros((9,12),bool);b=a.copy()
  b[1,1]=True;a[:4,:6]=True;a[4,6]=True;a[6:9,7:10]=True;a[3,11]=True
  neck,patch=opening_components(a,b)
  self.assertEqual(25,int(neck.sum()));self.assertEqual(9,int(patch.sum()))
  with self.assertRaises(ValueError):opening_components(a,~a)
