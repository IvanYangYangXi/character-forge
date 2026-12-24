"""Offline stage gate. Each state change is a new ledger entry. Rollback moves the active pointer only."""
import argparse, hashlib, json, math, os, re, subprocess, sys, time
from pathlib import Path
from datetime import datetime, timezone

VIEWS=('front','left45','right45','left90','right90','back')
CHECKS=('ear_left','ear_right','neck_shoulders','topology','rig','holdout','white_model')
def digest(f):
    result=hashlib.sha256()
    with Path(f).open('rb') as stream:
        for block in iter(lambda:stream.read(1048576), b''):result.update(block)
    return result.hexdigest()
def read(f):return json.loads(Path(f).read_text('utf-8-sig'))
def require(v,msg):
    if not v:raise ValueError(msg)
def number(x):return type(x) in (int,float) and math.isfinite(x) and x>=0
def key(v):
    require(isinstance(v,str) and re.fullmatch('[A-Za-z0-9_-]{1,80}',v),'unsafe or empty version')
    return v
def updo_keys(mode):
    if mode=='pixels':
        return ('updo_top','pixel_reference','pixel_regions','id_oblique','updo_oblique','actual_paths','fit_log')
    require(mode=='guides','unknown updo mode')
    return ('updo_top','guide_profile','guide_oblique','updo_oblique','guide_paths')
def check_updo_files(files,mode='guides'):
    keys=updo_keys(mode)
    require(all(k in files for k in keys),'missing updo evidence')
    hashes=[files[k]['sha256'] for k in keys+VIEWS]
    require(len(set(hashes))==len(hashes),'updo evidence reused')

def validate(plan):
    if 'structure' in plan:
        from structure_review import validate as validate_structure
        validate_structure(plan['structure'])
        require(plan.get('protocol_version',1)>=2,'structure needs protocol 2 or later')
        require(re.fullmatch('[a-f0-9]{64}',plan.get('camera_set','')), 'lock camera file hash')
        require(type(plan.get('lab_only',False)) is bool,'invalid lab flag')
        require(not (plan.get('lab_only') and plan['stage']=='final'),'lab cannot be final')
    if 'updo_mode' in plan:
        require(plan.get('review_updo') is True,'updo mode without updo review')
        updo_keys(plan['updo_mode'])
        if plan['updo_mode']=='pixels':
            require(isinstance(plan.get('updo_patches'),dict) and plan['updo_patches'],'pixel review needs frozen patches')
    if 'updo_patches' in plan:require(plan.get('review_updo') is True,'patches require updo review')
    require(type(plan.get('review_updo',False)) is bool,'invalid updo flag')
    if plan.get('review_updo'):
        require(plan.get('protocol_version',1)>=3 and plan.get('review_hair') is True,'updo needs v3 hair review')
    require(plan.get('stage') in ('anatomy','final'),'stage required')
    require(plan.get('approved_views') is True or (plan['stage']=='anatomy' and plan.get('lab_only') is True),'reference views not confirmed')
    require(len(plan.get('camera_set',''))>=8,'lock cameras and scale')
    if plan.get('protocol_version',1)>=3:
        from head_regions import validate_limits
        require(type(plan.get('review_hair')) is bool,'set review_hair explicitly')
        validate_limits(plan.get('head_limits'),plan['review_hair'],plan.get('review_updo',False))
    rules=plan['rules']
    require(len({r['view'] for r in rules.values() if r['source']!='design'})>=2,'need two distinct evaluation views')
    require(any(r['source']=='observed' for r in rules.values()),'need observed target')
    for r in rules.values():
        require(r['source'] in ('observed','holdout','geometry','design') and r['unit'] and r['view'],'invalid source, unit or view')
        require(number(r['limit']) and number(r['drift']),'invalid threshold')
        require(type(r.get('hard',False)) is bool and not (r.get('hard') and r['source']=='design'),'invalid hard limit')
    if 'structure' in plan:
        fit={r['view'] for r in rules.values() if r['source']=='observed'}
        blind={r['view'] for r in rules.values() if r['source']=='holdout'}
        require(not fit & blind,'holdout also used for fitting')
        require(len(fit | blind)>=2 or plan.get('lab_only'), 'need two reference views for production')

def evaluate(plan,old,new,seconds,*,structure_result=None):
    validate(plan)
    require(number(seconds),'duration')
    require(new['camera_set']==plan['camera_set'],'camera changed')
    require(set(new['errors'])==set(plan['rules']),'incomplete metric set')
    require(all(number(v) for v in new['errors'].values()),'invalid errors')
    failed=[k for k in CHECKS if new['checks'].get(k) is not True]
    if 'structure' in plan:
        if structure_result is None:
            failed.append('structure_not_measured')
        else:
            failed.extend('structure.'+item for item in structure_result['failed'])
    if plan['stage']=='final':
        failed.extend(k for k in ('clothes','hair_review','hands','feet','appearance') if new['checks'].get(k) is not True)
        if new.get('hair') not in ('cards','curves','mixed','intentionally_bald'):failed.append('hair_representation')
    if plan.get('protocol_version',1)>=3:
        from head_regions import assess
        if new['head_review'].get('experimental') and not plan.get('lab_only'):
            failed.append('experimental_head_review')
        if plan['stage']=='final' and not plan['review_hair']:
            require(new.get('hair')=='intentionally_bald','final hair audit missing')
        need=['jaw_clay','jaw_opposite']
        if plan['review_hair']:
            need+=['rear_overlap','flow_continuity','top_part','roots_isolated','post_smooth_clearance','local_bends','shared_accessories']
        if plan.get('review_updo'):
            need+=['pixel_alignment' if plan.get('updo_mode')=='pixels' else 'guide_order','side_return','crossing_depth','frontal_variation']
        failed.extend(k for k in need if new['checks'].get(k) is not True)
        failed.extend(assess(plan['head_limits'],new['head_review'],plan['review_hair'],
                             old['head_review'] if old else None,updo=plan.get('review_updo',False)))
        if 'updo_patches' in plan:
            from head_regions import check_locks
            failed.extend(check_locks(plan['updo_patches'],new['head_review']['locks'],old['head_review']['locks'] if old else None))
    # Never silently discard an explicit veto, even for an optional inspection.
    failed.extend(k for k,v in new['checks'].items() if v is False and k not in failed)
    worse=[];miss=[];gain=False
    for k,r in plan['rules'].items():
        val=new['errors'][k]
        if r['source']=='design':continue
        if val>r['limit']:
            miss.append(k)
            if r.get('hard'):failed.append('limit.'+k)
        if old is not None:
            delta=val-old['errors'][k]
            if delta>r['drift']+1e-10:worse.append(k)
            if delta< -1e-10:gain=True
    accept=not failed and not worse and (old is None or gain)
    status='target_met' if accept and not miss else ('budget_review' if seconds>=7200 else 'continue')
    return dict(accept=accept,failed=failed,regressed=worse,unmet=miss,status=status)
def snapshot(path):
    path=Path(path).resolve(strict=True)
    require(path.is_file() and path.stat().st_size>0,'missing evidence')
    return dict(path=str(path),sha256=digest(path))
def verify(row):
    for item in row['files'].values():
        require(digest(item['path'])==item['sha256'],'archived file modified: '+item['path'])
def commit(root,state,action):
    state['history'].append(dict(utc=datetime.now(timezone.utc).isoformat(),active=state['active'],**action))
    tmp=root/'pending.json'
    tmp.write_text(json.dumps(state,ensure_ascii=False,indent=2,allow_nan=False),'utf8')
    os.replace(tmp,root/'ledger.json')
def update(root,operation,arg):
    root=Path(root)
    if operation=='init':
        plan=read(arg);validate(plan)
        root.mkdir(parents=True,exist_ok=False)
        state=dict(plan=plan,active=None,seconds=0,versions={},history=[])
        commit(root,state,dict(operation='init'));return state
    state=read(root/'ledger.json');plan=state['plan']
    if operation=='run':
        require(arg and arg[0]!='--','missing solver command')
        start=time.monotonic()
        result=subprocess.run(arg,check=False)
        elapsed=time.monotonic()-start
        if result.returncode==0:state['seconds']+=elapsed
        commit(root,state,dict(operation='run',elapsed=elapsed,exit_code=result.returncode,program=arg[0]))
        result.check_returncode();return state
    if operation=='rollback':
        row=state['versions'][key(arg)]
        require(row['decision']['accept'],'cannot select a rejected version')
        verify(row);state['active']=arg
        commit(root,state,dict(operation='rollback',to=arg));return state
    require(operation=='check','unknown operation')
    src=Path(arg).resolve();new=read(src);version=key(new['version'])
    require(version not in state['versions'],'duplicate version')
    require('parent' in new and new['parent']==state['active'],'stale candidate')
    old=state['versions'].get(state['active'])
    if old:verify(old)
    paths=new['evidence']
    require(all(v in paths for v in VIEWS+('ear_left','ear_right','white_model','model','measurements')),'missing views or supporting files')
    files={k:snapshot(src.parent/p) for k,p in paths.items()}
    require(len({files[k]['sha256'] for k in VIEWS})==6,'duplicate views')
    if 'camera' in files:require(files['camera']['sha256']==plan['camera_set'],'camera file mismatch')
    if plan.get('review_updo'):check_updo_files(files,plan.get('updo_mode','guides'))
    files['manifest']=snapshot(src)
    if plan['stage']=='final' or plan.get('formal_reconstruction') or not plan.get('lab_only',False) and plan.get('protocol_version',1)>=2:
        required=('ai360','ai360_review','reference_views','video_measurements','occlusion_review')
        require(all(k in files for k in required),'formal review requires AI 360 video, measured angles, source views and layer review')
        vid=read(files['ai360_review']['path'])
        require(vid.get('kind')=='ai360' and vid.get('eligible') is True and
                vid.get('video_sha256')==files['ai360']['sha256'] and
                vid.get('three_view_sha256')==files['reference_views']['sha256'],'stale or rejected AI turn')
        from video_check import audit
        require(audit(files['ai360']['path'],read(files['video_measurements']['path']))==vid,'AI turn measurements changed')
        occ=read(files['occlusion_review']['path'])
        require(occ.get('kind')=='paired_layers' and occ.get('stable') is True and
                occ.get('model_sha256')==files['model']['sha256'] and
                occ.get('calibration',{}).get('eligible',True) is True,'isolated layers changed or unverified')
    if plan['stage']=='final' and new.get('hair')!='intentionally_bald':
        require('hair_close' in files and 'hair_source' in files,'missing final hair evidence')
    if plan.get('protocol_version',1)>=3:
        extra=['camera','head_review','jaw_clay','jaw_opposite']
        if plan['review_hair']:extra+=['top_part','roots_isolated','rear_overlap']
        require(all(k in files for k in extra),'missing head evidence')
        report=read(files['head_review']['path'])
        require(report['model_sha256']==files['model']['sha256'] and
                report['camera_set']==plan['camera_set'],'wrong head audit source')
        for k in VIEWS:
            require(report['renders'][k]==files[k]['sha256'],'wrong head render '+k)
        require(len({files[k]['sha256'] for k in extra[2:]+list(VIEWS)})==len(extra)-2+len(VIEWS),'duplicate head evidence')
        if 'updo_patches' in plan:
            require('lock_id' in files and files['lock_id']['sha256']==report.get('lock_id_sha256'),'missing or stale lock ID pass')
            require(files['lock_id']['sha256'] not in {files[k]['sha256'] for k in VIEWS+updo_keys(plan.get('updo_mode','guides'))},'reused lock ID pass')
        new['head_review']=report
    structure_result=None
    if 'structure' in plan:
        from structure_review import review
        require(all(k in files for k in ('camera','structure_base','structure_sample')), 'missing independent structure evidence')
        structure_result=review(plan['structure'],files['structure_base']['path'],
                                files['structure_sample']['path'],files['model']['sha256'])
    verdict=evaluate(plan,old,new,state['seconds'],structure_result=structure_result)
    if plan.get('lab_only') and verdict['status']=='target_met':
        verdict['status']='lab_target_met'
    row=dict(errors=new['errors'],files=files,decision=verdict,parent=new['parent'])
    if structure_result is not None:row['structure']=structure_result
    if plan.get('protocol_version',1)>=3:row['head_review']=new['head_review']
    state['versions'][version]=row
    if verdict['accept']:state['active']=version
    commit(root,state,dict(operation='check',version=version,decision=verdict))
    return state
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder');parser.add_argument('action',choices=['init','run','check','rollback'])
    parser.add_argument('args',nargs=argparse.REMAINDER)
    a=parser.parse_args()
    if a.action!='run' and len(a.args)!=1:parser.error('need one plan, candidate or rollback ID')
    out=update(a.folder,a.action,a.args if a.action=='run' else a.args[0])
    current=out['versions'].get(out['active'])
    print(json.dumps(dict(last=out['history'][-1],seconds=out['seconds'],model=current['files']['model'] if current else None),ensure_ascii=False))
if __name__=='__main__':main()
