import unittest,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
from fabric_diagnostics import profile,contact_gaps

class ClothCheck(unittest.TestCase):
 def test_strip(self):
  a=np.ones((5,60))*180;a[:,8::12]-=12
  self.assertEqual(profile(a)['spacing'],12)
  m=np.ones_like(a,bool);m[:,20:50]=False
  self.assertIsNone(profile(a,m)['spacing'])
  self.assertIsNone(profile(np.ones_like(a))['spacing'])
 def test_contact(self):
  self.assertFalse(contact_gaps([0,0,9],1)['passed'])
  self.assertTrue(contact_gaps([.02,1],1)['passed'])
  with self.assertRaises(ValueError):contact_gaps([float('nan')],2)
  with self.assertRaises(ValueError):profile(np.empty((0,10)))

from fabric_diagnostics import layer_review
class LayerCheck(unittest.TestCase):
 def test_reopen(self):
  p=np.zeros((3,3))
  r=layer_review(p,p+.01,[1,2,51],[1,1,0],3)
  self.assertFalse(r['reopened'])
  self.assertEqual(r['common_mm'][-1],2)
  self.assertEqual(r['pairs'],3)
  self.assertTrue(layer_review(p,p,[0,1,2],[1,1,1],0)['reopened'])
 def test_missing(self):
  p=np.zeros((2,3))
  for z in [[],[0,0]]:
   with self.assertRaises(ValueError):layer_review(p,p,[2,2],z,0)

from fabric_diagnostics import contact_coverage
class CoverageCheck(unittest.TestCase):
    def test_skipped_waist(self):
        r=contact_coverage([('silk','sleeve'),('sleeve','sash')],[('sleeve','silk',0)])
        self.assertFalse(r['clear'])
        self.assertEqual(r['missing'],[('sash','sleeve')])
    def test_scope(self):
        self.assertTrue(contact_coverage([('a','b')],[('b','a',0)])['clear'])
        self.assertFalse(contact_coverage([('a','b')],[('b','a',3)])['clear'])
        for rows in [[('a','b',0),('b','a',1)],[('a','b',-1)],[('a','b',False)]]:
            with self.assertRaises(ValueError): contact_coverage([('a','b')],rows)

from fabric_diagnostics import floor_review
class FloorTest(unittest.TestCase):
 def test_contact(self):
    r=floor_review([1.,2.,4.,8.],2.,3.)
    self.assertEqual(r['below'],1)
    self.assertEqual(r['near'],.5)
 def test_invalid(self):
    for h in [[],[1,2,float('nan')],[[0,0,0]]]:
        with self.assertRaises(ValueError):floor_review(h)
