import sys
import unittest
from pathlib import Path
from io import StringIO
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/character-forge/scripts"))
from hair_cards import audit


class HairCards(unittest.TestCase):
    def test_budget(self):
        with patch.object(Path, "open") as source:
            path = "cards.csv"
            header = "id,layer,rows,columns,triangles,weighted_mm\n"
            a = "a,Inner,8,3,28,4\n"
            b = "b,Outer,6,2,10,4\n"
            source.side_effect = lambda *a_, **kw: StringIO(header+a+b)
            data = audit(path, 40, 2)
            self.assertTrue(data["within_budget"])
            self.assertEqual(data["pair_weighted_mm"], 4)
            self.assertEqual(audit(path, 39, 2)["remaining"], -1)
            for case in ("", a+a, a.replace("28", "14"), b.replace(",4\n", ",NaN\n")):
                source.side_effect = lambda *a_, **kw: StringIO(header+case)
                with self.assertRaises(ValueError):
                    audit(path, 40, 2)
