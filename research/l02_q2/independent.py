"""Independent arithmetic paths at fixed states and evidence identity checks."""
from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import subprocess
import sys
import zipfile

import numpy as np
from scipy.sparse import load_npz

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "l02_b1"))

from crosscheck import audit_case, analytical
from evidence import load, save, sha
from verify_archive import check as verify_b1

C = load(HERE / "contract.json")
KEYS = ("center", "w", "work", "M", "Q")


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",",":")).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def public_zip(path, expected):
    assert sha(path) == expected
    with zipfile.ZipFile(path) as archive:
        records = json.loads(archive.read("SHA256.json"))
        members = [x.filename for x in archive.infolist() if not x.is_dir()]
        assert len(set(members)) == len(members) and set(members) == set(records) | {"SHA256.json"}
        for n, value in records.items():
            raw = archive.read(n)
            assert len(raw) == value["bytes"] and digest(raw) == value["sha256"], n
    return len(records)


def fsum_balances(data, K, force_scale):
    u,f,reaction,free,fixed,dofs,xyz = [data[k] for k in ("u","f","reactions","free","fixed","dofs","xyz")]
    K = K.tocsr()
    ku = np.array([math.fsum(float(a)*float(u[j]) for j,a in
                  zip(K.indices[start:end], K.data[start:end], strict=True))
                  for start,end in zip(K.indptr[:-1], K.indptr[1:], strict=True)])
    dot = lambda a,b: math.fsum(float(x)*float(y) for x,y in zip(a,b, strict=True))
    inf = lambda a: float(np.max(np.abs(a),initial=0))
    total = (f+reaction)[dofs]
    force = [math.fsum(total[:,i]) for i in range(3)]
    torques=np.cross(xyz,total[:,:3])+total[:,3:]
    moment=[math.fsum(torques[:,i]) for i in range(3)]
    work = dot(f,u)
    uKu = dot(ku,u)
    return dict(residual=inf((ku-f)[free])/max(inf(ku[free]),inf(f[free])),
                force=inf(force)/force_scale,moment=inf(moment)/force_scale,
                work=abs(work-uKu)/max(abs(work),abs(uKu)),fixed=inf(u[fixed]),
                free_reactions=inf(reaction[free]),reaction_recomputed_abs=inf((ku-f-reaction)[fixed]),
                uKu=uKu, fTu=work, force_components=force, moment_components=moment)


def remeasure(path, case):
    state = audit_case(path,case)
    field = state["fields"]
    result = dict(state=state)
    if case["kind"] == "plate":
        result["errors"] = dict(center=state["center_relative"],w=field["relative_L2"]["w"],
                                work=state["work_relative"], M=field["relative_L2"]["M"],Q=field["relative_L2"]["Q"])
    else:
        result["errors"] = dict(displacement=state["patch_u_relative"],
                                N=field["relative_L2"]["N"],
                                energy=(abs((state["work"]/2)-state["patch_exact_energy"])
                                        /state["patch_exact_energy"]))
    with np.load(path/"primary.npz",allow_pickle=False) as arrays:
        result["fsum"] = fsum_balances(arrays,load_npz(path/"K.npz"),state["load_scale_N"])
    return result


def independent_reference():
    checks={}
    for t in (0.002,0.02,0.2):
        a,b=1.,0.8
        kx,ky=math.pi/a,math.pi/b
        D=70e9*t**3/(12*(1-0.3**2))
        S=(5/6)*(70e9/(2*1.3))*t
        w=-(1/(D*(kx*kx+ky*ky)**2)+1/(S*(kx*kx+ky*ky)))
        work=-a*b*w/4
        other=analytical(np.array([[a/2,b/2,0.]]),t)
        assert abs(w-other["center"])/abs(w)<1e-14 and abs(work-other["work"])/abs(work)<1e-14
        checks[str(t)]=dict(center_UZ_m=w,work_J=work,D_N_m=D,S_N_per_m=S,net_Z_N=-4*a*b/math.pi**2)
    return checks


def b2a(repo, root, campaign):
    path = repo/"research/l02_b2a/L02-B2a-public.zip"
    count = public_zip(path, "70085225b084ed6bc5b1795013cb2a3af987d911232c39a411f79980fa7cdaab")
    with zipfile.ZipFile(path) as z:
        assert digest(z.read("dist/qf_solver-0.3.0-py3-none-any.whl")) == "ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39"
        raw = z.read("out/replay-v2/replay.json")
        assert raw == (repo/"research/l02_b2a/replay-results.json").read_bytes()
    report=json.loads(raw)
    assert report["globals_invoked"] == 0 and report["exports"] == 6 and len(report["rows"]) == 24
    count_elements=0
    maximum=0
    for row in report["rows"]:
        native = load(campaign/row["case"]/"native.json")
        model = campaign/"models"/row["case"]/"model.json"
        assert sha(model) == row["model"]
        elements = native["element_results"]
        count_elements+=len(elements)
        assert len(elements)==row["elements"] and digest(canonical(elements))==row["element_digest"]
        assert row["exact_element_match"] and row["global_calls"] == 0
        assert row["distributed_native"] == "NOT_VERIFIED_NATIVE_POST"
        for field in row["fields"].values():
            assert field["after"]["passed"]
            maximum=max(maximum,field["after"]["relative"] or 0)
    assert count_elements == 16176
    return dict(archive_members=count, inputs=24, exact_native_element_digests=count_elements,
                max_relative_recorded_rotation=maximum,replayed_exports_as_archived=6,distributed_native="NOT_VERIFIED_NATIVE_POST")


def b2b(repo):
    path=repo/"research/l02_b2b/L02-B2b-public.zip"
    count=public_zip(path,"fc590c0d01ff3a7c0a76aa795a49dba7bb20096bbe8dbf2bdb1eace953f7461a")
    contract=load(repo/"research/l02_b2b/contract.json")
    results={}
    cases={row["id"]:row for row in contract["cases"]}
    vectors={}
    with zipfile.ZipFile(path) as z:
        for cell,case in cases.items():
            prefix=f"campaign/{cell}/"
            with np.load(io.BytesIO(z.read(prefix+"primary.npz")),allow_pickle=False) as data:
                uz=data["u"][data["dofs"][case["observations"],2]]*1000
                low,high=contract["reference"]["band_mm"]
                dist=np.maximum(0,np.maximum(low-uz,uz-high))/contract["reference"]["divisor_mm"]
                vectors[cell]=data["f"][data["dofs"]].copy()
                matrix=load_npz(io.BytesIO(z.read(prefix+"K.npz")))
                # B2b uses L2 wrench and a different residual scaling. Its exact re-derived UZ areas
                # are considered here; detailed B2b balances are bound by archive hash and reviewed.
                model=load(repo/f"research/l02_b2b/models/{cell}/model.json")
                assert np.array_equal(data["xyz"],np.array(model["nodes"]))
                f0=np.linalg.norm(vectors[cell].sum(axis=0)[:3])
                alg=fsum_balances(data,matrix,f0)
            results[cell]=dict(UZ_mm=uz.tolist(),distance=dist.tolist(),each_pass=(dist<=0.01).tolist(),
                               fsum_separate_convention=alg)
        assert results["MITC4-40"]["each_pass"] == [True,True]
        assert all(r["each_pass"]==[False,False] for k,r in results.items() if k!="MITC4-40")
    gaps={str(n):float(np.linalg.norm(vectors[f"MITC3-{n}"]-vectors[f"MITC4-{n}"])
                         /np.linalg.norm(vectors[f"MITC4-{n}"])) for n in (20,40)}
    assert all(abs(q-1/3)<1e-12 for q in gaps.values())
    return dict(archive_members=count,cases=results,load_vector_relative=gaps)


def i1(root):
    import tarfile
    repo=root/"repo"
    archive=repo/"research/l02_b1/evidence.tar.xz"
    assert sha(archive)==C["b1_archive_sha256"]
    assert git(repo,"rev-parse","HEAD").decode().strip()==C["target_git"]
    manifest=git(repo,"show",C["q1_scientific"]+":research/l02_q1/SHA256SUMS")
    docs={}
    for line in manifest.decode().splitlines():
        h,name=line.split("  ",1)
        raw=git(repo,"show",C["q1_scientific"]+":research/l02_q1/"+name)
        assert digest(raw)==h
        docs[name]=raw.decode()
    rows=json.loads(docs["CAPABILITY_MATRIX.json"])
    assert len(rows)==len({r["id"] for r in rows})==67
    assert rows==list(csv.DictReader(io.StringIO(docs["CAPABILITY_MATRIX.csv"])))
    assert not git(repo,"diff","--name-only",C["q1_product_baseline"],"HEAD","--",
                   "src","pyproject.toml","qualification",".github")
    history=root/"i1-b1"
    history.mkdir(exist_ok=False)
    with tarfile.open(archive,mode="r|xz") as bundle:
        for member in bundle:
            assert member.isfile()
            bundle.extract(member,history,filter="data")
    verify_b1(history)
    wheel=history/"setup/dist/qf_solver-0.3.0-py3-none-any.whl"
    assert sha(wheel)==sha(root/wheel.name)==C["wheel_sha256"]
    wheel_index=load(history/"setup/source.json")["files"]
    tracked={}
    base=C["b1_product"]
    for entry in git(repo,"ls-tree","-r","-z",base,"src").decode().split("\0"):
        if entry:
            header,path=entry.split("\t",1)
            tracked[path]=header.split()[2]
    with zipfile.ZipFile(wheel) as z:
        names=[n for n in z.namelist() if n.startswith(("solveur/","qf_solver/")) and not n.endswith("/")]
        for n in names:
            record=wheel_index["src/"+n]
            assert digest(z.read(n))==record["sha256"] and tracked["src/"+n]==record["git"],n
    assert len(names)==569
    campaign=history/"campaign"
    cases=load(campaign/"manifest.json")["cases"]
    selected=set(("MITC3-T2-N3","MITC3-T20-N3","MITC3-P-D","MITC3-P-R","MITC4-P-R","MITC4-P-D","MITC4-T20-D"))
    selected|={c["id"] for c in cases if c["family"]=="MITC4" and c["kind"]=="plate" and not c["distorted"]}
    report={}
    for case in cases:
        key=case["id"]
        if key not in selected:
            continue
        d=campaign/key
        assert sha(campaign/"models"/key/"model.json")==case["model_sha256"]
        prior=load(d/"metrics.json")
        assert load(d/"api.json")["state"]=="RETURNED"
        measured=remeasure(d,case)
        delta=max(abs(v-prior["errors"][k]) for k,v in measured["errors"].items())
        assert delta <= 1e-8, (key,delta)
        assert all(v<=1e-8 for k,v in measured["fsum"].items()
                   if k in ("residual","force","moment","work"))
        assert measured["state"]["support_match"] and measured["fsum"]["fixed"]==measured["fsum"]["free_reactions"]==0
        result=dict(errors=measured["errors"], independent_delta=delta,
                    balances=measured["fsum"], fields=measured["state"]["fields"], model_sha=case["model_sha256"],
                    loaded_sha=case["loaded_sha256"], state_sha=sha(d/"primary.npz"), native_json_sha=sha(d/"native.json"),
                    quadrature=prior["agreement"], api=load(d/"api.json"), recorded_verdict=prior["checks"]["precision"])
        report[key]=result
        print("I1",key,delta,flush=True)
    for name in ("MITC4-T2-N3","MITC4-T20-N3","MITC4-T200-N3"):
        assert all(report[name]["errors"][k]<=C["limits"][k] for k in KEYS), name
    corr=load(campaign/"MITC4-T2-N3/product.json")["solver"]["mitc4_lot07_free_residual"]
    assert all("mitc4_lot07_free_residual" not in load(campaign/c/"product.json")["solver"]
               for c in ("MITC4-T20-N3","MITC4-T20-D","MITC4-T200-N3"))
    records=repo/"src/solveur/compatibility"
    mapped={}
    for cid, filename in [
        ("MITC4-T2-N3","mitc4_static_lot07_t2_030_owner_promotion.json"),
        ("MITC4-T20-N3","mitc4_static_lot07_030_owner_promotion.json"),
        ("roof","mitc4_static_scordelis_lo_030_owner_promotion.json")]:
        decision=load(records/filename)
        assert decision["status"]=="QUALIFIED_BOUNDED"
        if cid!="roof":
            assert decision["loaded_model_sha256"]==report[cid]["loaded_sha"]
        else:
            assert decision["scope"]=="SIGNED_OBSERVATIONS_ONLY"
        mapped[cid]=dict(scope_id=decision["scope_id"], sha256=sha(records/filename),model=decision["loaded_model_sha256"])
    micro=load(campaign/"micro.json")
    rigid=micro["summary"]
    assert len(micro["records"])==72
    for item in micro["records"]:
        # Published scaled spectra retain separate expanded and drilling-free diagnostics.
        assert item["retained"]
    save(root/"i1.json",dict(
        review_pass=True, globals_invoked=0, q1_rows=67,q1_manifest_sha256=digest(manifest),
        q1_status_counts=dict(Counter(r["statut_preuve"] for r in rows)),q1_files=8,
        git_targets={k:C[k] for k in ("q1_scientific","q1_product_baseline","target_git","b1_product","b1_scientific")},
        wheel_sha=C["wheel_sha256"],wheel_Git_package_members=len(names),B1_archive=sha(archive),
        analytical=independent_reference(),archive_states=report,rigid_control=rigid,
        lot07_T2_correction=corr,owner_records=mapped,
        B2a=b2a(repo,root,campaign),B2b=b2b(repo),
    ))


def countercheck(root):
    d=root/"state"
    if load(d/"api.json")["state"]!="RETURNED":
        return
    pre=load(root/"preflight.json")
    case=pre["candidate"]
    review=remeasure(d,case)
    primary=load(root/"measure/metrics.json")
    independent=review["errors"]
    delta={k:abs(independent[k]-primary["errors"][k]) for k in KEYS}
    first=load(root/"measure/decision.json")
    precision={k:independent[k]<=C["limits"][k] for k in KEYS}
    agree=all(precision[k]==first["precision"][k]["passed"] for k in KEYS)
    assert agree and max(delta.values())<=C["limits"]["countercheck_metric_delta"]
    assert all(review["fsum"][k] <= C["limits"]["balance"] for k in ("residual","force","moment","work"))
    assert review["fsum"]["fixed"]==review["fsum"]["free_reactions"]==0
    save(root/"countercheck.json",dict(globals_invoked=0,implementation="independent B1 crosscheck, plus math.fsum sparse row actions (same agent)",
                                      delta=delta,precision=precision,agreement=agree,review=review))


if __name__=="__main__":
    phase,value=sys.argv[1:]
    {"i1":i1,"countercheck":countercheck}[phase](Path(value))
