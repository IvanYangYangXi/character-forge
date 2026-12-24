"""Read-only DCC inventory. A file match is not a working plug-in."""
import argparse, json, os, shutil, sys, re
from pathlib import Path

def probe(extra=()):
    pf=Path(os.getenv('ProgramFiles','C:/Program Files'))
    roots=[pf,Path('/Applications'),Path('/opt'),*map(Path,extra)]
    patterns={'blender':['Blender Foundation/Blender */blender.exe','Blender*.app/Contents/MacOS/Blender','blender*/blender','blender.exe'],
              'maya':['Autodesk/Maya*/bin/maya.exe','Autodesk/maya*/Maya.app/Contents/MacOS/Maya','bin/maya.exe'],
              'mayapy':['Autodesk/Maya*/bin/mayapy.exe','Autodesk/maya*/Maya.app/Contents/bin/mayapy','bin/mayapy.exe'],
              'ue_creator':['Epic Games/UE_*/Engine/Plugins/MetaHuman/MetaHumanCharacter/MetaHumanCharacter.uplugin','Engine/Plugins/MetaHuman/MetaHumanCharacter/MetaHumanCharacter.uplugin'],
              'maya_metahuman_hint':['Autodesk/ApplicationPlugins/*eta*uman*','*/modules/*eta*uman*.mod','*eta*uman*.mod']}
    roots.extend(Path(p) for p in os.environ.get('MAYA_MODULE_PATH','').split(os.pathsep) if p)
    roots.extend([Path.home()/'Documents/maya',Path(os.getenv('PROGRAMDATA','C:/ProgramData'))])
    result={}
    for key,pats in patterns.items():
        hits=set()
        if key in ('blender','maya','mayapy') and shutil.which(key):hits.add(shutil.which(key))
        for root in roots:
            for pat in pats:
                try:
                    if root.is_dir():hits.update(str(f) for f in root.glob(pat) if f.is_file() or key.endswith('hint'))
                except OSError:continue
        result[key]=sorted(hits)
    return result

def route(found,task):
    if task=='dna' and found['maya'] and found['maya_metahuman_hint']:return 'test_maya_module_and_matched_DNA'
    if task=='dna':return 'verify_Maya_module_and_DNA_before_edit'
    if task=='maya' and found['maya']:return 'test_native_Maya_roundtrip'
    if found['blender']:return 'test_native_Blender_roundtrip'
    if found['maya']:return 'test_Maya_roundtrip'
    return 'locate_DCC_or_request_install'
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',action='append',default=[])
    p.add_argument('--task',choices=['curves','gnm','maya','dna'],default='gnm')
    a=p.parse_args();f=probe(a.root)
    print(json.dumps(dict(paths=f,next_test=route(f,a.task),runtime_verified=False),ensure_ascii=False,indent=2))
