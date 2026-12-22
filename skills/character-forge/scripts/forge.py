"""Single-image entrypoint. Agent authors the view-dependent reconstruction plan."""
import argparse,sys,shutil,subprocess,json,os,hashlib
from pathlib import Path
from geometry import triangulate
from measure import bounds,zones,crop,pigment,load,compare,linear

HERE=Path(__file__).resolve().parent

def dump(f,v):
    f.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')


def blender_path(override):
    for value in [override,os.environ.get('BLENDER'),shutil.which('blender'),
                  r'C:\Program Files\Blender Foundation\Blender 5.1\blender.exe',
                  '/Applications/Blender.app/Contents/MacOS/Blender']:
        if value and Path(value).is_file():return str(Path(value).resolve())
    raise FileNotFoundError('Pass --blender PATH or set BLENDER')


def main():
    p=argparse.ArgumentParser()
    p.add_argument('image',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--plan',type=Path)
    p.add_argument('--blender')
    p.add_argument('--turn',type=int,default=0,help='evenly spaced views')
    args=p.parse_args()
    source=args.image.resolve(strict=True)
    image=load(source)
    ref=bounds(image)
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    ref['sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
    dump(out/'source.json',ref)
    shutil.copyfile(HERE.parent/'assets/review.csv',out/'review.csv')
    print('Image',ref['size'],'foreground estimate',ref['box'],ref['method'],flush=True)
    if not args.plan:
        print('Measurement only. Author plan.json per references/plan.md, then use --plan and a NEW output path.')
        return
    plan=json.loads(args.plan.read_text(encoding='utf-8-sig'))
    dump(out/'plan.json',plan)
    if plan['size']!=ref['size']: raise ValueError('plan must use EXIF-corrected source pixels')
    if not plan.get('parts') or not plan.get('inferred') or plan['m_per_pixel']<=0:
        raise ValueError('require parts, inferred geometry notes and positive scale')
    if args.turn:
        if not 3<=args.turn<=360:raise ValueError('turn must be 3..360')
        plan['angles']=[round(k*360/args.turn,5) for k in range(args.turn)]
        plan['angles'][0]=0
    angles=plan.setdefault('angles',[0,45,-45,90,-90,180])
    if 0 not in angles or not all(type(v) in (float,int) and -360<=v<=360 for v in angles):
        raise ValueError('need numeric angles including 0')
    report=dict(inferred=plan['inferred'],reference=zones(image,plan.get('zones',{})),lift={})
    for key,item in plan.get('landmarks',{}).items():
        xyz,error=triangulate(item['views'],item['prior'])
        report['lift'][key]=dict(xyz=xyz.tolist(),errors_px=error.tolist())
    for line in plan.get('lines',[])+plan.get('hair',[]):
        line['points']=[report['lift'][v]['xyz'] if isinstance(v,str) else v for v in line['points']]
    for mat in plan['materials'].values():
        if 'swatch' in mat:mat['linear']=pigment(crop(image,mat['swatch']))
        elif 'rgb' in mat:mat['linear']=linear(mat['rgb']).tolist()
        else:raise ValueError('material needs swatch or rgb')
    dump(out/'resolved.json',plan)
    dump(out/'measure.json',report)
    exe=blender_path(args.blender)
    def run(scene,script,arg):
        cmd=[exe,'-b','--factory-startup','--disable-autoexec',*scene,
             '--python-exit-code','1','-P',str(HERE/script),'--',str(arg)]
        log=out/(script+'.log')
        with log.open('wb') as f:
            result=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT)
        if result.returncode:raise RuntimeError('Inspect '+str(log))
    run([],'build.py',out)
    run([str(out/'character.blend')],'audit.py',out/'audit.json')
    check=json.loads((out/'audit.json').read_text(encoding='utf8'))
    if check['missing']:raise RuntimeError(check['missing'])
    for name in ['clay']+['view_'+str(a) for a in angles]:
        frame=load(out/(name+'.png'))
        if frame.shape!=image.shape or not frame[:,:,3].any():raise ValueError('invalid render '+name)
    shot=load(out/'view_0.png')
    report['candidate']=zones(shot,plan.get('zones',{}))
    report['silhouette']=compare(ref,bounds(shot))
    report['note']='Inferred depth. Verify mask, shadows, occlusions and side views; not a readiness certificate.'
    dump(out/'measure.json',report)
    print('Reopened',out/'character.blend','views',len(angles),'objects',len(check['objects']))
if __name__=='__main__':main()

