"""Package the frozen L02-A1 evidence and wheelhouse without launching a solve."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[2]

def sha(path): return sha256(path.read_bytes()).hexdigest()

def main(work,output):
    work,output=Path(work),Path(output)
    if output.exists(): raise FileExistsError(output)
    candidates=[]
    for p in (ROOT/'research/l02_a1').rglob('*'):
        if p.is_file() and p.name!='RAPPORT.md': candidates.append((p,'source/'+p.relative_to(ROOT).as_posix()))
    for p in (ROOT/'tests/l02_a1').rglob('*'):
        if p.is_file(): candidates.append((p,'source/'+p.relative_to(ROOT).as_posix()))
    for name in ('development_autonomous.py','development_autonomous_l02_a1.py','development_autonomous_l01_windows.py','ci_windows_job_synthetic.py'):
        p=ROOT/'scripts'/name; candidates.append((p,'source/scripts/'+name))
    for directory in ('wheel','dependencies'):
        for p in (work/directory).glob('*.whl'): candidates.append((p,directory+'/'+p.name))
    candidates.append((work/'build.log','build.log'))
    rows=[{'path':name,'bytes':p.stat().st_size,'sha256':sha(p)} for p,name in sorted(candidates,key=lambda x:x[1])]
    require_unique=len({r['path'] for r in rows})==len(rows)
    if not require_unique: raise ValueError('duplicate archive paths')
    with zipfile.ZipFile(output,'x',allowZip64=True) as z:
        for p,name in sorted(candidates,key=lambda x:x[1]):
            z.write(p,name,compress_type=zipfile.ZIP_STORED if p.suffix=='.whl' else zipfile.ZIP_DEFLATED)
        z.writestr('MANIFEST.json',json.dumps({'schema':'qf-l02-a1-archive-v1','files':rows},indent=2)+'\n',compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(output) as z:
        if z.testzip() is not None: raise ValueError('archive CRC failure')
        for row in rows:
            data=z.read(row['path'])
            if len(data)!=row['bytes'] or sha256(data).hexdigest()!=row['sha256']: raise ValueError('archive digest mismatch')
    receipt={'archive':str(output),'bytes':output.stat().st_size,'sha256':sha(output),'files':len(rows),
             'wheel_included':True,'dependency_wheels_included':True,'qualification':'development only'}
    output.with_suffix(output.suffix+'.sha256.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(receipt))

if __name__=='__main__': main(sys.argv[1],sys.argv[2])
