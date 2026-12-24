import sys,unittest,tempfile,json,copy
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
from joint_review import evaluate,update,VIEWS,CHECKS
from protect import protect
from rest_check import check

class JointReview(unittest.TestCase):
    def setUp(self):
        self.plan=dict(stage='anatomy',camera_set='abcd1234',approved_views=True,rules={k:dict(limit=2,drift=.1,source=s,view=k,unit='px')for k,s in [('front','observed'),('side','holdout'),('rear','design')]})
        self.c=dict(version='a',parent=None,camera_set='abcd1234',checks={k:True for k in CHECKS},errors=dict(front=1.3,side=1,rear=30))
    def test_reject_cross_view(self):
        n=copy.deepcopy(self.c);n['errors'].update(front=.2,side=1.2)
        self.assertEqual(evaluate(self.plan,self.c,n,30)['regressed'],['side'])
    def test_time(self):
        self.assertEqual(evaluate(self.plan,None,self.c,1)['status'],'target_met')
        self.c['errors']['side']=9
        self.assertEqual(evaluate(self.plan,None,self.c,7199)['status'],'continue')
        self.assertEqual(evaluate(self.plan,None,self.c,7200)['status'],'budget_review')
        self.c['checks']['neck_shoulders']=False
        self.assertFalse(evaluate(self.plan,None,self.c,8300)['accept'])
    def test_cards(self):
        self.plan['stage']='final'
        self.c['checks'].update(hands=True,feet=True,hair_review=True,appearance=True,clothes=True)
        self.c['hair']='mesh'
        self.assertFalse(evaluate(self.plan,None,self.c,9000)['accept'])
        self.c['hair']='curves'
        self.assertTrue(evaluate(self.plan,None,self.c,20)['accept'])
    def test_bad_metrics(self):
        for val in [float('nan'),-1,float('inf'),True]:
            self.c['errors']['front']=val
            with self.assertRaises(ValueError):evaluate(self.plan,None,self.c,0)
        del self.c['errors']['front']
        with self.assertRaises(ValueError):evaluate(self.plan,None,self.c,0)
    def test_rollback_and_integrity(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as td:
            d=Path(td);root=d/'db'
            def file(n,v):
                p=d/n;p.write_text(json.dumps(v));return p
            update(root,'init',file('p',self.plan))
            self.c['evidence']={k:file(k,k).name for k in VIEWS+('ear_left','ear_right','white_model','measurements','model')}
            update(root,'check',file('A',self.c))
            self.c.update(version='b',parent='a');self.c['errors']['front']=1
            self.c['evidence']['model']=file('b.blend','B').name
            self.assertEqual(update(root,'check',file('B',self.c))['active'],'b')
            self.assertEqual(update(root,'rollback','a')['active'],'a')
            file('b.blend','changed')
            with self.assertRaises(ValueError):update(root,'rollback','b')
    def test_geometry(self):
        v=np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0.]],float)
        r=check(v,v[::-1],np.array([[0,1,2,3]]),{'ear':[1,1,1,1]})
        self.assertEqual(r['ear']['inverted_or_degenerate_quads'],1)
        p=protect(v,v+1,np.array([[0,1],[1,2],[2,3]]),np.array([True,False,False,False]),2)
        np.testing.assert_allclose(p[0],v[0]);np.testing.assert_allclose(p[1],v[1]+.5);np.testing.assert_allclose(p[2],v[2]+1)
    def test_fit_blocks_validation_leak(self):
        from fit_basis import fit_basis
        v=np.zeros((3,3));a=np.zeros((1,3,3));a[0,:,0]=.001
        params=(v,a,np.arange(3),v+a[0])
        with self.assertRaises(ValueError):fit_basis(*params,[dict(role='holdout')],[.01])
        z,fit=fit_basis(*params,[],[.01])
        self.assertAlmostEqual(z[0],1,places=3)
    def test_non_design_view(self):
        self.plan['rules']['side']['source']='design'
        with self.assertRaises(ValueError):evaluate(self.plan,None,self.c,0)
