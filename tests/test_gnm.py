import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
from contact_guard import measure
from gnm_probe import stats,compare

class TestSignals(unittest.TestCase):
    def test_sigmas(self):
        xy=np.zeros((3,3,2));xy[-1,1,1]=10
        sd=np.ones((3,3,1));sd[:,2,0]=4
        center,noise,jitter,w=stats(xy,sd,500)
        self.assertTrue(w[0]>w[1] and w[0]>w[2])
        np.testing.assert_allclose(center,0)
        a=dict(model_sha256='a',box=[0,0,500,500],ids=[1,2,3],size=[500,500],xy=center,weight=w)
        self.assertEqual(compare(a,a)['weighted_px'],0.)
        with self.assertRaises(ValueError):compare(a,dict(a,box=[]))
    def test_contacts(self):
        p=np.array([[0,0,1],[1,0,1],[2,0,1]])
        q=p+[0,0,-1]
        g=dict(base_a=p,base_b=q,new_a=p+[[0,0,1],[0,0,-2],[1,0,0]],new_b=q,normal=p-q,tolerance_mm=.15)
        r=measure(dict(lip=g))['lip']
        self.assertEqual((r['added_gap'],r['added_intrusion'],r['sign_crossings']),(1,1,1))
        self.assertEqual(r['outlier_ids'],[0,1,2])
if __name__=='__main__':unittest.main()
