import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
from head_regions import lift_profile
class Arc(unittest.TestCase):
 def test_spacing(self):
  r=lift_profile([[[0,0,0],[1,0,0],[1,3,0]],[[0,0,0],[0,1,0],[0,2,0]]],[[0,1,4],[0,1,2]],[0,1.5,3,5])
  self.assertEqual([k['n']for k in r],[2,2,1,0])
  self.assertEqual(r[1]['q10_50_90'][1],1.5)
  self.assertEqual(r[2]['q10_50_90'][1],3.)
 def test_finite(self):
  with self.assertRaises(ValueError):lift_profile([[[0,1,2],[0,0,0]]],[[1,float('nan')]])
