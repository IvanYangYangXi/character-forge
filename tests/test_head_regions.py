import copy,sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
import head_regions as h
import joint_review as j
class HeadAudit(unittest.TestCase):
 def setUp(self):
  self.limits={k:dict(max_p90=12,min_coverage=.5,drift=1) for k in h.requirements(True)}
  self.report={'regions':{k:dict(view='oblique' if k.startswith(('jaw','temple')) else 'back' if k.startswith('rear') else 'front',unit='px' if k in h.JAW else 'deg',method='internal_transition' if k in h.JAW else 'dark_tangent',**h.stats([3,5],2)) for k in self.limits}}
 def test_omitted_back(self):
  del self.limits['rear_left']
  with self.assertRaises(ValueError):h.validate_limits(self.limits,True)
 def test_wrong_edge(self):
  self.report['regions']['jaw_body']['method']='rightmost'
  with self.assertRaises(ValueError):h.assess(self.limits,self.report,True)
 def test_regression(self):
  x=copy.deepcopy(self.report)
  x['regions']['rear_center']['p90']=7
  self.assertEqual(h.assess(self.limits,x,True,self.report),['rear_center_regression'])
 def test_empty(self):
  a=np.ones((4,4));m=a>0
  self.assertEqual(h.flow(a,-a,m)['p90'],90)
  self.assertEqual(h.flow(a,0*a,m)['valid'],0)
  self.report['regions']['fringe_left'].update(h.flow(a,0*a,m))
  self.assertIn('fringe_left_coverage',h.assess(self.limits,self.report,True))
 def test_transition(self):
  try:import scipy
  except ImportError:self.skipTest('optional scipy')
  a=np.zeros((70,70));a[:34]=180
  p,g=h.trace(a,[[10,32],[30,32],[50,32]])
  self.assertTrue(np.all((p>=1)&(p<=2)) and min(g)>0)
 def test_gate(self):
  plan=dict(stage='anatomy',protocol_version=3,review_hair=True,head_limits=self.limits,approved_views=True,camera_set='01234567',rules={k:dict(view=k,unit='px',limit=1,drift=0,source='observed')for k in ['front','side']})
  c=dict(camera_set=plan['camera_set'],checks={k:True for k in j.CHECKS},errors=dict(front=0,side=0),head_review=self.report)
  self.assertFalse(j.evaluate(plan,None,c,1)['accept'])
  c['checks'].update(jaw_clay=True,jaw_opposite=True,flow_continuity=True,roots_isolated=True,post_smooth_clearance=True,local_bends=True,top_part=True,rear_overlap=True)
  self.assertIn('shared_accessories',j.evaluate(plan,None,c,1)['failed'])
  c['checks']['shared_accessories']=True
  self.assertTrue(j.evaluate(plan,None,c,1)['accept'])
  c['head_review']['regions']['jaw_chin']['p90']=14
  self.assertFalse(j.evaluate(plan,None,c,1)['accept'])

 def test_inferred(self):
  self.report['regions']['temple_right']['source']='mirrored_diagnostic'
  self.assertIn('temple_right_unverified',h.assess(self.limits,self.report,True))
 def test_missing_observation(self):
  del self.report['regions']['rear_right']
  with self.assertRaises(ValueError):h.assess(self.limits,self.report,True)
 def test_updo(self):
  limits=copy.deepcopy(self.limits)
  with self.assertRaises(ValueError):h.validate_limits(limits,True,True)
  for k in h.UPDO:
   limits[k]=dict(max_p90=10,min_coverage=.7,drift=.5)
   self.report['regions'][k]=dict(view='profile',unit='deg',method='dark_tangent',**h.stats([4,5],2))
  plan=dict(protocol_version=3,review_updo=True,review_hair=True,stage='anatomy',head_limits=limits,approved_views=True,camera_set='01234567',rules={k:dict(view=k,unit='deg',limit=4,drift=1,source='observed') for k in ['front','side']})
  c=dict(head_review=self.report,camera_set='01234567',errors=dict(front=3,side=4),checks={k:True for k in j.CHECKS})
  fail=j.evaluate(plan,None,c,1)['failed']
  self.assertTrue({'guide_order','side_return','crossing_depth','frontal_variation'}<=set(fail))
  c['checks'].update({k:True for k in fail})
  self.assertTrue(j.evaluate(plan,None,c,1)['accept'])
  self.report['regions']['profile_fold']['p90']=12
  self.assertIn('profile_fold_limit',j.evaluate(plan,None,c,1)['failed'])
 def test_reused_guide(self):
  a={k:dict(sha256=k) for k in j.VIEWS+('updo_top','guide_profile','guide_oblique','guide_paths','updo_oblique')}
  j.check_updo_files(a)
  top=a.pop('updo_top')
  with self.assertRaises(ValueError):j.check_updo_files(a)
  a['updo_top']=top
  a['guide_profile']=a['left90']
  with self.assertRaises(ValueError):j.check_updo_files(a)
 def test_hidden_lock(self):
  limits={k:dict(layer=k,min_coverage=.55,min_visible=.6,max_median=18,drift=3) for k in ['bridge','clasp']}
  report={k:dict(layer=k,coverage=.95,visible=.81,median=6.,mask_sha256=k) for k in limits}
  old=copy.deepcopy(report)
  report['bridge']['visible']=.15
  report['clasp']['median']=14.
  self.assertEqual(h.check_locks(limits,report,old),['bridge_hidden','clasp_regression'])
  report['bridge']['mask_sha256']='moved'
  with self.assertRaises(ValueError):h.check_locks(limits,report,old)
 def test_missing_patch(self):
  with self.assertRaises(ValueError):h.check_locks({'a':{},'b':{}},{'a':{}})
