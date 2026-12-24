from pathlib import Path
import sys,unittest,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
from groom_diagnostics import *
class Groom(unittest.TestCase):
 def test_cohorts(self):
  self.assertEqual(check_cohorts({'new':5},[('new',5)]),5)
  for bad in [[('old',5)],[('new',5),('new',5)],[]]:
   with self.assertRaises(ValueError):check_cohorts({'new':5},bad)
 def test_width(self):
  u=np.arange(-16,11,.25)
  a=progression([np.clip((4-u)/13,0,1)],u)
  b=progression([(u<-4)*1.],u)
  self.assertGreater(a['width'],b['width'])
  self.assertGreater(a['outer'],0)
  with self.assertRaises(ValueError):progression([u],u)
 def test_normals(self):
  self.assertEqual(roots([[[0,0,0],[1,0,0],[1,2,0]]],[[1,0,0]])['initial_deg'][1],0.)
  with self.assertRaises(ValueError):roots([[[0,0,0]]*4],[[1,0,0]])
 def test_bend(self):
  self.assertEqual(curvature_energy([[0,0,0],[0,1,0],[0,5,0]]),0.)
  self.assertGreater(curvature_energy([[0,0,0],[1,1,0],[0,2,0]]),0.)

class Crown(unittest.TestCase):
 def test_vertical(self):
  ref=np.zeros((22,7),bool);ref[8:,:]=True
  trial=ref.copy();trial[3:8]=True
  p=crown_profile(ref,trial,0,7)
  self.assertEqual(p['excess'],5)
  self.assertEqual(p['mae'],5)
  self.assertFalse(p['touches_top'])
  self.assertEqual(crown_profile(trial,ref,0,7)['excess'],-5)
 def test_missing(self):
  a=np.eye(7,dtype=bool);b=a.copy();b[:,1:4]=False
  self.assertEqual(crown_profile(a,b,0,7)['columns'],4)
  self.assertTrue(crown_profile(a,b,0,7)['touches_top'])
  for m in [b[:3],a*1,b&False]:
   with self.assertRaises(ValueError):crown_profile(a,m,0,7)

class EnvelopeCheck(unittest.TestCase):
 def test_opposite(self):
  a=np.column_stack((np.arange(100),np.ones(100)))
  b=np.vstack((a,[70,5]))
  t=contour_limit(a,b,3,800)
  self.assertLess(t['mean_px'],.1)
  self.assertFalse(t['passed'])
  self.assertEqual(t['max_percent'],.5)
  self.assertEqual(t['origin'],'model')
  self.assertTrue(contour_limit(b,a,4,800)['passed'])
 def test_empty(self):
  for b in [[],[1,2],[[0,float('inf')]]]:
   with self.assertRaises(ValueError):contour_limit([[0,1]],b,3,100)

class ContourCrossCheck(unittest.TestCase):
 def test_alpha_vs_background(self):
  a=np.array([[1,1],[2,1]])
  r=contour_crosscheck(a,{'gray':a,'alpha':a+[0,4]},3,100)
  self.assertFalse(r['passed'])
  self.assertEqual(r['worst_method'],'alpha')
  self.assertEqual(r['peak_span_px'],4.)
  with self.assertRaises(ValueError):contour_crosscheck(a,{'gray':a},3,100)
