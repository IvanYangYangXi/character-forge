import sys,unittest,copy,json,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
from layer_check import projected
from dcc_probe import route
from video_check import assess
from joint_review import update,VIEWS,CHECKS
class Layers(unittest.TestCase):
    def test_tools(self):
        f=dict(maya=[1],blender=[1],maya_metahuman_hint=[])
        self.assertIn('verify',route(f,'dna'))
        self.assertIn('Blender',route(f,'gnm'))
        f['maya_metahuman_hint']=[1]
        self.assertIn('test_maya',route(f,'dna'))
    def test_projection(self):
        a=[[1,1],[100,1],[50,50],[1,90]]
        p={k:dict(expected=a,candidate=copy.deepcopy(a),scale_px=100) for k in ('front','quarter','side')}
        self.assertTrue(projected(p)['eligible'])
        p['side']['candidate'][2][0]+=7
        self.assertFalse(projected(p)['eligible'])
        p['side']['candidate'][2][0]=float('nan')
        with self.assertRaises(ValueError):projected(p)
    def test_video(self):
        rows=[dict(yaw=(i*30)%360,p90_pct=0,max_pct=0,reviewed=True,pixel_sha256=str(i),frame=i) for i in range(13)]
        self.assertTrue(assess(rows,1)['eligible'])
        self.assertFalse(assess(rows,4)['eligible'])
        self.assertFalse(assess(rows[:10],1)['eligible'])
        for k,val in [('yaw',25),('pixel_sha256','3'),('reviewed',False),('max_pct',9)]:
            r=copy.deepcopy(rows);r[5][k]=val
            self.assertFalse(assess(r,0)['eligible'])
    def test_missing_video_blocks_formal(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            def file(k,data):
                f=d/k;f.write_text(json.dumps(data));return f
            plan=dict(approved_views=True,camera_set='12345678',protocol_version=2,rules={k:dict(view=k,source='observed',limit=2,drift=0,unit='px')for k in ['a','b']})
            ev={k:file(k,k).name for k in VIEWS+('model','white_model','ear_left','ear_right','measurements')}
            c=dict(parent=None,version='sample',evidence=ev,checks={k:True for k in CHECKS},errors=dict(a=1,b=1),camera_set='12345678')
            for stage in ['anatomy','final']:
                plan['stage']=stage
                update(d/stage,'init',file('p',plan))
                with self.assertRaisesRegex(ValueError,'AI 360'):update(d/stage,'check',file('c',c))
