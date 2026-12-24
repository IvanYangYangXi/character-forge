import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
from coverage_mask import evaluate,cover_observed
class TestMask(unittest.TestCase):
 def setUp(self):
  self.profile=dict(front=[[0,1200],[100,1350],[200,1500]],back=[[0,1400],[150,1450]],transition_y_mm=[-20,30],margin_mm=5,symmetric=True)
 def test_asymmetric(self):
  a=dict(self.profile,symmetric=False,front=[[-100,1250],[100,1300]])
  self.assertGreater(evaluate([[-100,-70,1270]],a)[0],evaluate([[100,-70,1270]],a)[0])
 def test_measured_points_and_no_mutation(self):
  points=np.array([[0,-90,1192],[40,-60,1258],[-90,-10,1360],[150,45,1447]])
  p=cover_observed(self.profile,points,7)
  self.assertTrue(np.all(evaluate(points,p)>=.535-1e-6))
  self.assertEqual(self.profile['front'][0][1],1200)
  self.assertEqual(np.ptp(evaluate([[60,-40,1310],[-60,-40,1310]],p)),0)
 def test_registration_guard(self):
  with self.assertRaises(ValueError):cover_observed(self.profile,[[0,-90,800]]*3,7)
  with self.assertRaises(ValueError):evaluate([[1,2,float('nan')]],self.profile)
 def test_high_and_continuous(self):
  pt=[[0,-50,1300]]
  self.assertEqual(evaluate(pt,dict(mode='continuous'))[0],1)
  self.assertLess(evaluate(pt,dict(self.profile,front=[[0,1450],[70,1480]]))[0],.5)
  self.assertGreater(evaluate(pt,self.profile)[0],.5)

