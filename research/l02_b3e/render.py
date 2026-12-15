"""Offline HTML edition. Read the report, photographs of fields and exported metrics only."""

import base64
import csv
import html
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
TAGS = ("AC40", "AC80", "DAM40", "DAM80")
CSS = """
*{box-sizing:border-box}body{margin:0;color:#1b3345;background:#f7f8f6;font:17px/1.58 system-ui,sans-serif}
header{background:#102e41;color:#fafbf8;padding:2.5rem 0 2.8rem;border-top:6px solid #32b6a4}
main,header div,footer{width:min(93%,1160px);margin:auto}header b,footer b{font-size:.77rem;letter-spacing:.13em}
header b{color:#8ce4d2}h1{font:500 clamp(2.1rem,4vw,3.8rem)/1.07 Georgia,serif;letter-spacing:-.03em;max-width:960px;margin:1.2rem 0}
h2{font:500 clamp(1.7rem,3vw,2.4rem)/1.18 Georgia,serif;margin:3rem 0 .85rem;padding-top:1rem;border-top:2px solid #244e5e}
h3{margin:2rem 0 .6rem;color:#057669}p{max-width:86ch}strong{color:#134e58}
nav{display:flex;gap:.45rem 1.1rem;flex-wrap:wrap;padding:1rem 0;font-size:.92rem;border-bottom:1px solid #c5d2d3}
a{color:#00695d;text-underline-offset:.2rem}code{font-size:.92em;color:#963d19}
main>p:first-of-type{font:1.32rem/1.53 Georgia,serif;max-width:84ch}
figure{margin:2rem 0;border:1px solid #d6e0e1;background:white}img{display:block;width:100%;height:auto}
figcaption{padding:.75rem 1rem;border-top:1px solid #e6e9e9;font-size:.91rem;color:#49626b}
.scroll{overflow:auto;border:1px solid #d9e3e3;border-radius:.35rem;margin:1.3rem 0}
table{border-collapse:separate;border-spacing:0;width:100%;background:#fff;font-size:.88rem;font-variant-numeric:tabular-nums}
th,td{text-align:right;padding:.67rem .69rem;line-height:1.32;white-space:nowrap;border-bottom:1px solid #ebeeee}
thead th{background:#16485c;color:white;font-weight:600;white-space:normal}
tr>*:first-child{text-align:left;position:sticky;left:0}tbody th{font-weight:550;background:white}
tbody tr:nth-child(even)>*{background:#eef4f3}tbody tr:hover>*{background:#deefe9}
td:last-child:nth-child(2){text-align:left;white-space:normal;min-width:16rem}
aside{margin:1.5rem 0;padding:1.3rem 1.4rem;background:#fff;border-left:5px solid #007b70}
aside h3{margin:0 0 .4rem}aside p{font-size:.94rem;margin:.5rem 0}
aside input{position:absolute;opacity:0}aside label{display:inline-block;cursor:pointer;border:1px solid #b2c7c7;padding:.45rem 1.1rem;
font-size:.9rem;font-weight:600;margin:.3rem .4rem .3rem 0;border-radius:.25rem}
input:checked+label{background:#006b62;color:white}input:focus-visible+label{outline:3px solid #cb5726}
article{display:none}article b{color:#006b62}article p{margin:1rem 0 0}
.row{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:.8rem;margin-top:1rem}
.row div{background:#f3f6f5;padding:.75rem}.row span{display:block;font-size:.85rem;color:#45616c}
.row b{font-size:clamp(1.08rem,2vw,1.35rem);font-variant-numeric:tabular-nums}
footer{padding:1.5rem 0 3rem;margin-top:3rem;border-top:1px solid #91adae}
@media(max-width:600px){body{font-size:16px}aside{padding:.75rem}aside label{padding:.4rem .65rem}
th,td{font-size:.78rem;padding:.5rem}tr>*:first-child{max-width:9rem;white-space:normal}}
@media print{body{font-size:10pt;background:white}header{color:#102e41;background:white;padding:0}
header b{color:#006b62}nav,aside{display:none}h2,h3{break-after:avoid}
figure,.scroll{break-inside:avoid;overflow:visible}th,td{font-size:7pt;padding:2pt;white-space:normal;overflow-wrap:anywhere}
img{max-height:85vh;object-fit:contain}thead th{color:#123;background:white}}
""" + "".join(f"#case{i}:checked~#panel{i}{{display:block}}" for i in range(4))


def fmt(x, digits=4):
    return f"{x:.{digits}f}".replace(".", ",")


def comparator():
    with (HERE / "GLOBAL_RESULTS.csv").open(encoding="utf-8", newline="") as stream:
        values = {(r["tag"], r["family"]): r for r in csv.DictReader(stream)}
    out = [
        "<aside><h3>Comparer les conditions de bord</h3><p>Choisissez une grille pour lire les erreurs relatives de cisaillement. L’ordre est MIXTE → TRACE.</p>"
    ]
    panels = []
    for i, tag in enumerate(TAGS):
        out.append(
            f'<input type="radio" name="grid" id="case{i}" {"checked" if i == 1 else ""}><label for="case{i}">{tag}</label>'
        )
        m, t = (values[tag, f] for f in ("MIXTE", "TRACE"))
        panels.append(f'<article id="panel{i}"><div class="row">')
        for label, key in (
            ("Plaque entière", "err_Q"),
            ("Bande de 25 mm", "Q_band25"),
            ("Intérieur à 25 mm", "Q_inside25"),
        ):
            pair = " → ".join(fmt(100 * float(r[key])) for r in (m, t))
            panels.append(f"<div><span>{label} · %</span><b>{pair}</b></div>")
        change = 100 * (float(t["E_band25"]) / float(m["E_band25"]) - 1)
        panels.append(
            f"</div><p>Dans les 25 premiers millimètres, l’intégrale quadratique de l’erreur augmente de <b>{fmt(change)} %</b>.</p></article>"
        )
    return "".join(out + panels + ["</aside>"])


def inline(value):
    s = html.escape(value.strip())
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)


def table(lines):
    rows = [s.strip("|").split("|") for s in lines]
    assert all(len(row) == len(rows[0]) for row in rows)
    out = ['<div class="scroll" tabindex="0"><table><thead><tr>']
    out.extend(f'<th scope="col">{inline(x)}</th>' for x in rows[0])
    out.append("</tr></thead><tbody>")
    for row in rows[2:]:
        out.append(f'<tr><th scope="row">{inline(row[0])}</th>')
        out.extend(f"<td>{inline(x)}</td>" for x in row[1:])
        out.append("</tr>")
    return "".join(out + ["</tbody></table></div>"])


def render():
    lines = (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
    title = html.escape(lines[0].split(" · ", 1)[1])
    top = f"""<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>L02-B3e · {title}</title><style>{CSS}</style><body id="haut">
<header><div><b>QF SOLVER · 0.3.0 &nbsp; / &nbsp; L02-B3e &nbsp; / &nbsp; MÉCANIQUE NUMÉRIQUE</b>
<h1>{title}</h1>Plaque de Reissner–Mindlin &nbsp; · &nbsp; 1 × 0,8 m &nbsp; · &nbsp; 2 mm &nbsp; · &nbsp; 15 décembre 2026</div></header><main>"""
    menu = [
        "Modèle",
        "Huit états",
        "Effet des traces",
        "Compensations",
        "Interpolation",
        "Assemblage",
        "Bilans",
        "Décisions",
    ]
    parts = [top, "<nav>" + "".join(f'<a href="#s{i}">{name}</a>' for i, name in enumerate(menu)) + "</nav>"]
    section = 0
    count = 0
    j = 1
    while j < len(lines):
        s = lines[j]
        j += 1
        if not s:
            continue
        if s.startswith("[Rapport HTML"):
            parts.append(comparator())
        elif s.startswith("## "):
            parts.append(f'<h2 id="s{section}">{inline(s[3:])}</h2>')
            section += 1
        elif s.startswith("### "):
            parts.append(f"<h3>{inline(s[4:])}</h3>")
        elif s.startswith("!["):
            label, name = re.fullmatch(r"!\[(.*)\]\((.+)\)", s).groups()
            encoded = base64.b64encode((HERE / name).read_bytes()).decode()
            count += 1
            parts.append(
                f'<figure><img alt="{inline(label)}" src="data:image/png;base64,{encoded}"><figcaption>Fig. {count} · {inline(label)}</figcaption></figure>'
            )
        elif s.startswith("|"):
            start = j - 1
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            parts.append(table(lines[start:j]))
        else:
            parts.append(f"<p>{inline(s)}</p>")
    assert section == len(menu) and count == 5
    parts.append(
        '</main><footer><b>L02-B3e · DIAGNOSTIC HORS QUALIFICATION</b><p>Sources, tableaux et preuves dans research/l02_b3e. Les cinq figures et toutes les mesures de cette revue sont intégrées au fichier.</p><a href="#haut">Retour au début</a></footer></body></html>'
    )
    (HERE / "REVUE.html").write_bytes(("\n".join(parts) + "\n").encode())
    print(section, "sections,", count, "figures")


if __name__ == "__main__":
    render()
