"""Offline historical integrity and J23 replay. Read no installed mechanical code."""

from pathlib import Path
import sys, hashlib, zipfile, json, subprocess, collections

H = Path.cwd()
R = H / "repo"
J = R / "examples/j23_tet10_transient"
owner = Path(sys.argv[1])


def sha(b):
    return hashlib.sha256(b).hexdigest()


def save(p, obj):
    p.write_bytes((json.dumps(obj, indent=2, sort_keys=True) + "\n").encode())


raw = owner.with_suffix(".zip")
owner_sha = sha(raw.read_bytes())
assert (
    owner_sha
    == raw.with_suffix(".zip.sha256").read_text().split()[0]
    == "67a2c86465d261aa3c3a564fd36b19f431e6a46f0f840b3b15db325c7a5b967e"
)
p = owner.name + "/"
with zipfile.ZipFile(raw) as z:
    assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
    idx = json.loads(z.read(p + "artifact_sha256_verified.json"))
    assert len({v["name"] for v in idx}) == 26
    for v in idx:
        assert sha(z.read(p + "raw_artifacts/" + v["name"] + ".zip")) == v["sha256"]
    assert sum("/.state.npz.tmp.npz" in n for n in z.namelist()) == 4
    names = [n[len(p) :] for n in z.namelist() if "tet4_restart" in n or "restart-" in n]
    save(H / "owner-names.json", names)
    print(
        "Owner",
        len(z.namelist()),
        len(names),
        collections.Counter(Path(n).name for n in names).most_common(27),
        flush=True,
    )
    identity = dict(
        owner_sha256=owner_sha,
        owner_entries=len(z.namelist()),
        artifacts={v["name"]: v["sha256"] for v in idx},
        run=json.loads(z.read(p + "workflow_run_summary.json")),
    )
    save(H / "owner-identity.json", identity)
    for n in ["CLOSEOUT.md", "archived_run_audit.json", "workflow_run_summary.json", "audit_archived_run.py"]:
        if n == "CLOSEOUT.md":
            save(
                H / "closeout-difference.json",
                dict(in_archive=sha(z.read(p + n)), after_merge=sha((owner / n).read_bytes())),
            )
        else:
            assert (owner / n).read_bytes() == z.read(p + n)
manifest = json.loads((J / "data/provenance.json").read_bytes())
pack = J / "data/tentative-002.zip"
assert manifest["archive_sha256"] == sha(pack.read_bytes())
with zipfile.ZipFile(pack) as z:
    reg = manifest["archive_members_sha256"]
    assert len(z.namelist()) == len(reg) and set(reg) == set(z.namelist())
    for item, digest in reg.items():
        dest = (H / "j23" / item).resolve()
        assert dest.is_relative_to(H / "j23")
        content = z.read(item)
        assert sha(content) == digest
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
out = H / sys.argv[2]
subprocess.run([sys.executable, "-I", "-B", str(J / "replay.py"), "--output", str(out)], check=True, cwd=R)
csvhash = {f.name: sha(f.read_bytes()) for f in out.glob("*.csv")}
for n, d in csvhash.items():
    assert (out / n).read_bytes().splitlines() == (J / "data" / n).read_bytes().splitlines(), n
assert len(csvhash) == 3
save(
    H / "replay.json",
    dict(
        archive=manifest["archive_sha256"],
        members=reg,
        script=sha((J / "replay.py").read_bytes()),
        tables=csvhash,
        normalized_lines_equal=True,
    ),
)
print("J23 historical offline replay", len(reg), csvhash)
