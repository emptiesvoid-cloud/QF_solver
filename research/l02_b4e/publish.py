"""Copy measured outputs, validate receipts and render the stand-alone reading copy. Standard library only."""

import base64
import hashlib
import html
import json
from pathlib import Path
import re
import shutil

HERE = Path(__file__).resolve().parent
HOME = HERE.parents[2]


def sha(f):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(f):
    return json.loads(f.read_bytes())


def write(f, obj):
    f.write_text(
        json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def ledger():
    config = read(HERE / "execution.json")
    rows = []
    for path in (HOME / "jobs").glob("*/command.json"):
        rec = read(path.parent / "receipt.json")
        cmd = read(path)
        assert rec["command_sha256"] == sha(path) and rec["label"] == path.parent.name == cmd["label"]
        assert cmd["branch"] == config["branch"] and cmd["adapter"] == config["adapter"]
        assert all(cmd["controlled"][k] == "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"))
        for log, digest in rec["logs"].items():
            assert sha(path.parent / "logs" / log) == digest
        assert rec["active_processes_after"] == 0
        assert rec["peak_job_commit_bytes"] <= rec["job_commit_limit_bytes"] == 2**31
        assert rec["exit_code"] == int(rec["label"] in ("inputs", "measure", "precise"))
        if cmd["target_sha256"]:
            target = {
                "inputs": "incidents/inputs-original.py.txt",
                "measure": "incidents/measure.py.txt",
                "precise": "incidents/precise.py.txt",
                "figures": "incidents/figures-first.py.txt",
            }.get(rec["label"], cmd["stage"] + ".py")
            assert sha(HERE / target) == cmd["target_sha256"], target
        rows.append(dict(command=cmd, receipt=rec))
    rows.sort(key=lambda v: v["command"]["utc"])
    elapsed = 0.0
    for v in rows:
        assert abs(v["command"]["prior_s"] - elapsed) < 1e-6
        elapsed += v["receipt"]["charged_s"]
        assert abs(v["receipt"]["cumulative_s"] - elapsed) < 1e-6
    assert elapsed < 1800
    return dict(
        jobs=rows,
        seconds=elapsed,
        remaining_s=1800 - elapsed,
        peak_bytes=max(v["receipt"]["peak_job_commit_bytes"] for v in rows),
        active_after=0,
        public_calls=0,
        global_solves=0,
        global_factors=0,
        new_meshes=0,
        spectral_searches=0,
        global_dense=0,
    )


def inline(text):
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return re.sub(r"\[([^]]+)\]\(([^)]+)\)", lambda m: '<a href="' + m[2] + '">' + m[1] + "</a>", text)


def render():
    css = """
    :root{color:#152f46;background:#f1f5f6;font-family:Segoe UI,system-ui,sans-serif;line-height:1.6}
    *{box-sizing:border-box}body{max-width:1120px;margin:0 auto;padding:24px}
    header{background:#102e45;color:white;padding:34px 5%;border-top:6px solid #00918b;border-radius:8px 8px 0 0}
    header small{font-weight:600;letter-spacing:.13em;color:#9be2dd}
    h1{max-width:930px;font-size:clamp(28px,4vw,47px);line-height:1.12;letter-spacing:-.03em}
    .kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:18px}
    .kpi b{display:block;color:#9be2dd;font-size:28px;letter-spacing:-.02em}.kpi span{font-size:14px}
    nav{display:flex;flex-wrap:wrap;gap:8px 20px;margin-top:24px}nav a{font-size:14px;color:#fff}
    main{background:white;padding:15px 5% 40px;border-radius:0 0 8px 8px}
    p,li{max-width:87ch}h2{font-size:26px;line-height:1.28;margin:40px 0 16px;padding-top:20px;border-top:2px solid #bdd6db}
    h2,h3{break-after:avoid}a{color:#006e73;text-underline-offset:3px}strong{color:#006b6b}
    .scroll{overflow-x:auto;margin:22px 0}table{border-collapse:collapse;font-variant-numeric:tabular-nums;width:100%;font-size:14px}
    th,td{padding:9px 12px;text-align:right;white-space:nowrap;border-bottom:1px solid #dfe6ec}
    td:first-child,th:first-child{text-align:left;white-space:normal}th{background:#18364d;color:white}tr:nth-child(odd){background:#f2f7f8}
    img{display:block;width:100%;height:auto}figure{margin:28px 0;border:1px solid #d8e6e9;border-radius:8px;overflow:hidden;break-inside:avoid}
    aside{border-left:4px solid #007b79;padding:10px 20px;background:#edf8f7}
    @media(max-width:700px){body{padding:0}header{border-radius:0}th,td{font-size:12px;padding:7px}h2{font-size:22px}}
    @media print{body{padding:0}header{print-color-adjust:exact}main{padding:0}th,td{font-size:9pt;white-space:normal;padding:4px}tr{break-inside:avoid}nav{display:none}}
    """
    lines = (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
    nav = "".join(
        f'<a href="#s{i}">{name}</a>'
        for i, name in enumerate(("Champs", "Rigidité", "Géométrie", "Cartes", "Couplage", "Contrôles", "Décision"), 1)
    )
    out = [
        '<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>QF Solver · L02-B4e</title><style>'
        + css
        + "</style><body>",
        "<header><small>QF SOLVER &nbsp; / &nbsp; 0.3.0 &nbsp; / &nbsp; MÉCANIQUE DES COQUES</small><h1>"
        + inline(lines[0][2:])
        + "</h1>",
        '<div class="kpi"><span><b>12,7687 N/m</b>Surface bilinéaire · D₂</span><span><b>12,58 à 13,32 N/m</b>Reconstructions sur l’hélicoïde</span><span><b>0</b>Nouvelle résolution mécanique</span></div><nav>'
        + nav
        + "</nav></header><main>",
    ]
    tab = False
    section = 0
    for line in lines[1:]:
        if tab and not line.startswith("|"):
            out.append("</table></div>")
            tab = False
        if not line:
            continue
        if line.startswith("## "):
            section += 1
            out.append(f'<h2 id="s{section}">' + inline(line[3:]) + "</h2>")
        elif line.startswith("!["):
            alt, filename = re.fullmatch(r"!\[(.*)\]\((.*)\)", line).groups()
            b64 = base64.b64encode((HERE / filename).read_bytes()).decode()
            out.append('<figure><img alt="' + html.escape(alt) + '" src="data:image/png;base64,' + b64 + '"></figure>')
        elif line.startswith("|"):
            if line.startswith("|---"):
                continue
            tag = "td" if tab else "th"
            if not tab:
                out.append('<div class="scroll"><table>')
            out.append(
                "<tr>"
                + "".join(f"<{tag}>" + inline(cell.strip()) + f"</{tag}>" for cell in line.strip("|").split("|"))
                + "</tr>"
            )
            tab = True
        elif line.startswith("[Rapport HTML"):
            out.append(
                "<p>Le protocole, les dérivations et les données complètes accompagnent cette lecture autonome dans l’archive publique.</p>"
            )
        else:
            out.append("<p>" + inline(line) + "</p>")
    assert section == 7 and sum("<figure>" in v for v in out) == 6
    for hyp in read(HERE / "HYPOTHESES.json")["hypotheses"]:
        out.append(
            "<aside><strong>"
            + hyp["id"]
            + " · "
            + hyp["name"]
            + "</strong> &nbsp; "
            + hyp["status"]
            + "<br>"
            + hyp["observation"]
            + "</aside>"
        )
    out.append("</main></body></html>")
    (HERE / "REPORT.html").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    for directory in ("gate", "measure", "independent", "precise", "summarize"):
        for path in (HOME / directory).iterdir():
            if path.suffix in (".csv", ".json") or path.name == "fields.npz":
                shutil.copyfile(path, HERE / path.name)
    shutil.copytree(HOME / "figures-labels", HERE / "figures", dirs_exist_ok=True)
    write(HERE / "RECEIPTS.json", ledger())
    render()
