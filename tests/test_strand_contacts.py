import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
import strand_contacts
class Contacts(unittest.TestCase):
 def test_prefixes(self):
  for v in [[],[''],['Hair','Hair L'],['Back','Back']]:
   with self.assertRaises(ValueError):strand_contacts.validate(dict(hair=v,cloth=['Robe']))
 def test_bounds(self):
  for v in [[3,3],[3,1],[float('inf'),20]]:
   with self.assertRaises(ValueError):strand_contacts.validate(dict(hair=['A'],cloth=['B'],z_mm=v))
  strand_contacts.validate(dict(hair=['A'],cloth=['B']))
