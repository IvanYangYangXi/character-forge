import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
import joint_review as j
class PixelReview(unittest.TestCase):
 def test_pixels(self):
  keys=j.VIEWS+j.updo_keys('pixels')
  files={k:dict(sha256=k) for k in keys}
  j.check_updo_files(files,'pixels')
  with self.assertRaises(ValueError):j.check_updo_files(files)
  for k in j.updo_keys('pixels'):
   with self.assertRaises(ValueError):j.check_updo_files({a:b for a,b in files.items() if a!=k},'pixels')
   with self.assertRaises(ValueError):j.check_updo_files(dict(files,**{k:files['front']}),'pixels')
 def test_bad_mode(self):
  with self.assertRaisesRegex(ValueError,'unknown updo'):j.validate(dict(review_updo=True,updo_mode='bad'))
  with self.assertRaisesRegex(ValueError,'without updo'):j.validate(dict(updo_mode='pixels'))
  with self.assertRaisesRegex(ValueError,'frozen patches'):j.validate(dict(updo_mode='pixels',review_updo=True))
import head_regions as h
import numpy as np
class Exposure(unittest.TestCase):
 def test_gaps(self):
  mask=np.ones((6,9),bool);ref=mask.copy();ref[:,1:]=False
  r=h.exposure(mask,ref)
  self.assertTrue(h.check_exposure(r,r))
  self.assertFalse(h.check_exposure(r,h.exposure(mask,mask)))
  mask[1]=False
  with self.assertRaises(ValueError):h.check_exposure(r,h.exposure(mask,ref))
  with self.assertRaises(ValueError):h.check_exposure(r,None)
