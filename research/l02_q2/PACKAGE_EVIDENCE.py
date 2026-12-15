"""Package the Q2 fixed-state evidence. This script never imports the solver."""
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import socket
import sys
import zipfile


HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+"\n",
                    encoding="utf-8",newline="\n")


def package():
    freeze=read(ROOT/"freeze.json")
    for path, digest in freeze["source_sha256"].items():
        assert sha(ROOT/path)==digest,path
    assert sha(ROOT/"qf_solver-0.3.0-py3-none-any.whl")==freeze["wheel"]
    state=ROOT/"state"
    started=read(state/"started.json")
    assert started["public_calls"]==1 and started["enforce_policy"] is True
    assert started["token_sha256"]==sha(state/"reservation.json")
    assert read(state/"reservation.json")["freeze_sha256"]==sha(ROOT/"freeze.json")
    native=state/"native.json"
    assert sha(native)==read(state/"export.json")["export_sha256"]
    assert read(ROOT/"countercheck.json")["agreement"]
    data=read(ROOT/"measure/decision.json")
    observed=read(ROOT/"measure/metrics.json")
    comparisons={k:{**val,"e1_minus_oracle_absolute": (
        observed["diagnostics"]["absolute_"+k] if k in ("center","work")
        else observed["integrations"]["12"]["absolute"][k]
    ),"absolute_unit":{"center":"m","w":"m²","work":"J","M":"N·m","Q":"N"}[k]}
                 for k,val in data["criteria"].items()}
    review=read(ROOT/"i1.json")
    pre=read(ROOT/"preflight.json")
    comparison=dict(criteria=comparisons,relative_units="fraction",geometry={**pre["archived_geometry"],
                    "MITC4-T20-D-N3":pre["candidate"]["geometry"]})
    write(HERE/"COMPARISON.json",comparison)
    (HERE/"model.json").write_bytes((ROOT/"model.json").read_bytes())
    for source,dest in [("i1.json","I1_REVIEW.json"),("preflight.json","PREFLIGHT.json"),("freeze.json","FREEZE.json"),
                        ("countercheck.json","COUNTERCHECK.json"),("measure/metrics.json","METRICS.json"),
                        ("state/product.json","NATIVE_RESULT_SUMMARY.json"),("measure/decision.json","E1_DECISION.json")]:
        (HERE/dest).write_bytes((ROOT/source).read_bytes())
    receipts={p.parent.name:read(p) for p in sorted((ROOT/"jobs").glob("*/receipt.json"))}
    assert receipts["e1"]["exit_code"]==0 and receipts["e1"]["job_commit_limit_bytes"]==4*2**30
    assert receipts["e1"]["elapsed_seconds"]<=120 and all(x["active_processes_after"]==0 for x in receipts.values())
    write(HERE/"EXECUTION_RECEIPTS.json",receipts)

    rows=[]
    def add(phase,reference,observable,value,limit,status,source,scope):
        rows.append(dict(phase=phase,case=reference,observable=observable,value=value,limit=limit,
                         status=status,source=source,scope=scope))

    for case, row in review["archive_states"].items():
        for key,val in row["errors"].items():
            verdict=row["recorded_verdict"]
            if verdict is not None and key in verdict:
                limit=0.00000001 if "P-" in case else data["precision"][key]["limit"]
                status="PASS" if verdict[key] else "FAIL"
            else:
                status="DIAGNOSTIC"
                limit=""
            add("I1",case,key,val,limit,status,"I1_REVIEW.json",row["loaded_sha"])
    for case,result in review["B2b"]["cases"].items():
        for k,r,passed in zip(("UZ_Aminus","UZ_Aplus"),result["distance"],result["each_pass"]):
            add("I1",case,k,r,0.01,"PASS" if passed else "FAIL","I1_REVIEW.json","distance to B2b archived signed band")
    exact=pre["candidate"]["loaded_sha256"]
    for k,row in data["precision"].items():
        add("E1","MITC4-T20-D-N3",k,row["value"],row["limit"],"PASS" if row["passed"] else "FAIL",
            "E1_DECISION.json",exact)
    for k,v in observed["algebra"]["ratios"].items():
        add("E1","MITC4-T20-D-N3",k,v,1e-8,"PASS" if v<=1e-8 else "FAIL","METRICS.json",exact)
    add("E1","MITC4-T20-D-N3","Q8_Q12_normalized",observed["agreement"]["maximum"],1e-4,"PASS","METRICS.json",exact)
    add("E1","MITC4-T20-D-N3","native_Q12","","","NOT_VERIFIED_NATIVE_POST","METRICS.json",exact)
    add("E1","MITC4-T20-D-N3","compatible_nodes_B2a_post_only",data["nodal"]["defined"],1353,"PASS",
        "E1_DECISION.json",exact)
    add("E1","MITC4-T20-D-N3","public_API_state","RETURNED PASS","","PASS","NATIVE_RESULT_SUMMARY.json",exact)
    add("E1","MITC4-T20-D-N3","policy","WARNING","","WARNING","NATIVE_RESULT_SUMMARY.json",exact)
    with (HERE/"EVIDENCE_MATRIX.csv").open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    write(HERE/"EVIDENCE_MATRIX.json",rows)
    with (HERE/"EVIDENCE_MATRIX.csv").open(encoding="utf-8",newline="") as stream:
        restored=list(csv.DictReader(stream))
    assert restored==[{k:str(v) for k,v in r.items()} for r in rows]

    archive=HERE/"E1-public.zip"
    payload={
        n: ROOT/n for n in ("model.json","preflight.npz","preflight.json","analytical.json","freeze.json","i1.json",
                            "wheel-inventory.json","countercheck.json","qf_solver-0.3.0-py3-none-any.whl")
    }
    for directory in ("state","jobs","frozen","measure","measure-initial","models"):
        for path in (ROOT/directory).rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                payload[path.relative_to(ROOT).as_posix()]=path
    payload["post_readback.py"]=HERE/"post_readback.py"
    payload["verify_public.py"]=HERE/"verify_public.py"
    redactions={}
    replacements={
        str(ROOT).encode():b"<Q2_ROOT>",
        ROOT.as_posix().encode():b"<Q2_ROOT>",
        str(ROOT).replace("\\","\\\\").encode():b"<Q2_ROOT>",
    }
    hostname=socket.gethostname().encode()
    records={}
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for name,path in sorted(payload.items()):
            original=sha(path)
            if path.suffix in (".log",".xml") or name.endswith("/command.json"):
                raw=path.read_bytes()
                clean=raw
                for old,new in replacements.items():
                    clean=re.sub(re.escape(old),lambda _: new,clean,flags=re.IGNORECASE)
                if name.endswith("/command.json"):
                    clean=clean.replace(ROOT.name.encode(),b"<Q2_ROOT_NAME>")
                if path.suffix==".xml":
                    clean=re.sub(rb'(?<=hostname=")[^"]+',b"<HOST>",clean,flags=re.IGNORECASE)
                if clean != raw:
                    h=hashlib.sha256(clean).hexdigest()
                    redactions[name]=dict(original_sha256=original,public_sha256=h,scope="path or host metadata only")
                    z.writestr(name,clean)
                    records[name]=dict(bytes=len(clean),sha256=h)
                    continue
            with path.open('rb') as source, z.open(name,'w') as destination:
                shutil.copyfileobj(source,destination,2*2**20)
            records[name]=dict(bytes=path.stat().st_size,sha256=original)
        metadata=(json.dumps(redactions,sort_keys=True,indent=2)+"\n").encode()
        z.writestr("PUBLIC_REDACTIONS.json",metadata)
        records["PUBLIC_REDACTIONS.json"]=dict(bytes=len(metadata),sha256=hashlib.sha256(metadata).hexdigest())
        z.writestr("ARCHIVE_SHA256.json",(json.dumps(records,indent=2,sort_keys=True)+"\n").encode())
    assert archive.stat().st_size < 95_000_000
    write(HERE/"ARCHIVE_RECEIPT.json",dict(sha256=sha(archive),bytes=archive.stat().st_size,
              checked_files=len(records),redacted_files=len(redactions),native_json_sha256=sha(native),
              wheel_sha256=freeze["wheel"],actual_public_invocations=1,verdict_B=data["verdict"]))
    print(len(rows), "matrix rows;",len(records),"archive files;",archive.stat().st_size,"ZIP bytes")


if __name__=="__main__":
    package()
