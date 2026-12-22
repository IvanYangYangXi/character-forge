import sys,json,hashlib,unittest,tempfile,subprocess
from pathlib import Path
import numpy as np
from PIL import Image
R=Path(__file__).resolve().parents[1]
S=R/'skills'/'character-forge'
sys.path.insert(0,str(S/'scripts'))
from geometry import rail,frames,triangulate,groom,loft
from measure import bounds,linear,zones
from skin import solve


class Forge(unittest.TestCase):
    def test_original_measurements(self):
        def data(name):
            return np.loadtxt(R/'tests/fixtures'/(name+'.csv'),delimiter=',',skiprows=1)
        for row in data('Results'):
            n=data('Nasal'+str(int(row[0])))
            n=n[(n[:,0]>=528)&(n[:,0]<=565)]
            lid=data('Lids'+str(int(row[0])))
            values=[n[:,3].mean(),n[:,6].mean(),abs(lid[:,1]-data('Lids31')[:,1]).mean()]
            np.testing.assert_allclose(values,row[4:7],atol=.0001)
    def test_archive(self):
        folder=S/'references/courier'
        for f,h in json.loads((folder/'sha256.json').read_text()).items():
            self.assertEqual(hashlib.sha256((folder/f).read_bytes()).hexdigest(),h)
    def test_lift(self):
        a=[[1,0,0,30],[0,1,0,0]]
        b=[[0,0,1,0],[0,1,0,0]]
        q,_=triangulate([(a,[35,6],10),(b,[8,6],2),(a,[200,200],.01)],[4,6,2])
        np.testing.assert_allclose(q,[5,6,8],atol=.05)
        self.assertAlmostEqual(triangulate([(a,[35,6],1)],[1,1,12])[0][2],12)
    def test_rails(self):
        p=json.loads((S/'assets/example.json').read_text())
        for obj in p['parts']:
            m=loft(obj['rows'])
            self.assertTrue(np.isfinite(m).all())
            self.assertTrue((np.diff(m[:,:,1],axis=0)>0).all())
        with self.assertRaises(ValueError):rail([[1,4,6,0,1],[2,2,1,0,1]])
        for g in p['hair']:
            arr=np.array(list(groom(g['points'],g['width'],30,6)))
            self.assertLess(arr[:,-1].std(0).sum(),arr[:,0].std(0).sum())
            u,v=frames(arr[0])
            self.assertTrue((np.sum(u[1:]*u[:-1],axis=1)>0).all())
            np.testing.assert_allclose((u*v).sum(1),0,atol=1e-7)
    def test_skin_and_zones(self):
        rgb=np.ones((5,150,3))*[170,118,90]
        wt=np.ones((5,150)); wt[:,0]=0
        n=np.zeros_like(rgb);n[:,:,2]=1
        rgb[0,1]=255
        m=solve(rgb,wt,n,n,np.ones(150))
        self.assertEqual(m['confidence'][0],0)
        np.testing.assert_allclose(m['linear_base'][1],linear([170,118,90]),atol=.01)
        r=np.zeros((12,24,3));r[:,8:16]=255
        self.assertEqual(zones(r,{'x':[0,0,24,12]})['x']['bright_width_px']['72'],8)
    def test_measure_cli(self):
        with tempfile.TemporaryDirectory(dir=R) as tmp:
            path=Path(tmp)
            px=np.zeros((24,30,4),dtype=np.uint8)
            px[1:22,10:20,3]=255
            Image.fromarray(px).save(path/'a.png')
            cmd=[sys.executable,str(S/'scripts/forge.py'),str(path/'a.png'),str(path/'out')]
            subprocess.run(cmd,check=True)
            self.assertEqual(json.loads((path/'out/source.json').read_text())['box'],[10,1,20,22])
            self.assertNotEqual(subprocess.run(cmd,stderr=subprocess.PIPE).returncode,0)

if __name__=='__main__':unittest.main()

