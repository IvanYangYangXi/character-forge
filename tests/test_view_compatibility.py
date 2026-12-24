import importlib.util
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills'/'character-forge'/'scripts'))
from view_compatibility import allowed, assess


class ViewCompatibility(unittest.TestCase):
    def test_linear_interpolation(self):
        self.assertEqual([allowed(n,90) for n in (295,148,270,10,1)], [30,15,27,1,0])

    def setUp(self):
        self.data={}
        for k in ['a','b']:
            self.data[k+'_M']=np.eye(3,2)
            self.data[k+'_xy']=np.zeros((10,2))
            self.data[k+'_d']=np.zeros(2)
            self.data[k+'_vis']=np.ones(10,bool)
        self.h={'a':100.,'b':100.}

    @unittest.skipUnless(importlib.util.find_spec('scipy'),'needs optional scipy')
    def test_conflicts_and_units(self):
        self.data['b_xy'][:3,0]=.3
        self.assertEqual(assess(self.data,self.h)['verdict'],'incompatible')
        self.assertEqual(assess(self.data,{'a':200.,'b':200.})['verdict'],'not_ruled_out')
        self.data['b_vis'][:3]=False
        self.assertEqual(assess(self.data,self.h)['above_target'],0)

    @unittest.skipUnless(importlib.util.find_spec('scipy'),'needs optional scipy')
    def test_no_shared_observations(self):
        self.data['a_vis'][:5]=False
        self.data['b_vis'][5:]=False
        self.assertEqual(assess(self.data,self.h)['verdict'],'inconclusive')

    @unittest.skipUnless(importlib.util.find_spec('scipy'),'needs optional scipy')
    def test_malformed(self):
        self.data['b_xy'][0,1]=np.nan
        with self.assertRaises(ValueError):
            assess(self.data,self.h)
        self.data['b_xy']=np.zeros((8,2))
        with self.assertRaises(ValueError):
            assess(self.data,self.h)


if __name__=='__main__':
    unittest.main()
