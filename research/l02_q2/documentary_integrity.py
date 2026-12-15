"""Supplementary I1 audit of primary Git object bytes and archived rigid spectra."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile


HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
ROOT=REPO.parent


def read(path):
    return json.loads(path.read_bytes())


def git(*args):
    return subprocess.check_output(["git","-C",str(REPO),*args])


def main():
    from unittest.mock import patch
    import solveur.api
    import solveur.api.public
    from solveur.api.public import load_model
    from solveur.compatibility.mitc3_public_scope import model_sha256

    def forbidden(*args,**kwargs):
        raise RuntimeError("supplementary I1 does not perform solves")

    base=ROOT/"i1-b1"
    campaign=base/"campaign"
    index=read(base/"setup/source.json")["files"]
    wheel=ROOT/"qf_solver-0.3.0-py3-none-any.whl"
    with zipfile.ZipFile(wheel) as package:
        members={n:index["src/"+n]["git"]
                 for n in package.namelist()
                 if n.startswith(("solveur/","qf_solver/")) and not n.endswith("/")}
        assert len(members)==569
        batch=subprocess.run(["git","-C",str(REPO),"cat-file","--batch"],
                             input=("".join(sha+"\n" for sha in members.values())).encode(),
                             capture_output=True,check=True)
        from io import BytesIO
        objects=BytesIO(batch.stdout)
        for name,expected in members.items():
            ident,kind,count=objects.readline().decode().split()
            raw=objects.read(int(count))
            assert ident==expected and kind=="blob" and objects.read(1)==b"\n"
            assert raw==package.read(name),name
        assert objects.read()==b""

    by_model={}
    with patch.object(solveur.api,"solve_model",forbidden),patch.object(solveur.api.public,"solve_model",forbidden):
        for case in read(campaign/"manifest.json")["cases"]:
            ident=case["id"]
            path=campaign/"models"/ident/"model.json"
            assert hashlib.sha256(path.read_bytes()).hexdigest()==case["model_sha256"]
            loaded=model_sha256(load_model(path))
            assert loaded==case["loaded_sha256"],ident
            by_model[ident]=loaded
    assert len(by_model)==24

    original=read(campaign/"micro.json")
    scale=1e-11
    reps=original["records"]
    counts={}
    max_ratio=0.0
    for category in ("retained","expanded","without_drilling"):
        entries=[r[category] for r in reps if category in r]
        nullities=set()
        negative={}
        for spectrum in entries:
            values=spectrum["eigenvalues"]
            tol=scale*spectrum["norm2"]
            nullity=sum(abs(v)<=tol for v in values)
            bad=sum(v < -tol for v in values)
            assert nullity==spectrum["nullity"] and bad==spectrum["negative"]
            assert max(spectrum["rigid_relative"])==spectrum["rigid_max"]
            if category != "without_drilling":
                max_ratio=max(max_ratio,spectrum["rigid_max"])
            nullities.add(nullity)
            negative[bad]=negative.get(bad,0)+1
        counts[category]=dict(count=len(entries),nullity=sorted(nullities),negative_counts=negative)
    assert max_ratio==original["summary"]["max_rigid"]
    assert counts["retained"]["nullity"]==counts["expanded"]["nullity"]==[6]
    result=dict(b1_matching_git_wheel_bytes=569,all_loaded_model_fingerprints=by_model,
                sparse_spectra_recount=counts,max_rigid_ratio=max_ratio,new_resolutions=0,
                description="Supplementary recheck after E1, solely on archived values and model loading; no modification to the pre-E1 freeze")
    (HERE/"I1_INTEGRITY_READBACK.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",
                                                 encoding="utf-8",newline="\n")


if __name__=="__main__":
    main()
