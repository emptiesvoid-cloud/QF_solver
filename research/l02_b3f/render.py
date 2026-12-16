"""Build the portable French report from the reviewed text and recorded figures."""

from pathlib import Path
from base64 import b64encode
from html import escape
import re

C = Path(__file__).parent
files = ["REPORT.md", "MECHANICS.md", "SHEAR_ENERGY_ROUNDOFF.md", "LIMITATIONS.md"]
parts = []
nav = []
targets = {p: ("top" if not i else f"appendix{i}") for i, p in enumerate(files)}


def inline(st):
    st = escape(st)
    st = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", st)

    def link(m):
        label, name = m.groups()
        assert (C / name).is_file()
        if name in targets:
            name = "#" + targets[name]
        return f'<a href="{name}">{label}</a>'

    return re.sub(r"\[(.+?)\]\(([^)]+)\)", link, st)


def table(lines):
    rows = [[p.strip() for p in row.strip("|").split("|")] for row in lines]
    assert all(len(r) == len(rows[0]) for r in rows)
    out = '<div class="scroll"><table><thead><tr>'
    out += "".join('<th scope="col">' + inline(p) + "</th>" for p in rows[0]) + "</tr></thead><tbody>"
    for row in rows[2:]:
        out += "<tr>" + "".join("<td>" + inline(p) + "</td>" for p in row) + "</tr>"
    return out + "</tbody></table></div>"


for ix, file in enumerate(files):
    lines = (C / file).read_text(encoding="utf-8").splitlines()
    title = lines.pop(0)[2:]
    if ix:
        nav.append((targets[file], "Annexe " + str(ix)))
        parts.append(f'<h2 id="{targets[file]}"><small>ANNEXE {ix}</small>{escape(title)}</h2>')
    else:
        headline = title
    while lines:
        v = lines.pop(0)
        if not v:
            continue
        if v.startswith("## "):
            if ix:
                parts.append("<h3>" + inline(v[3:]) + "</h3>")
            else:
                number, label = v[3:].split(" · ", 1)
                nav.append(("s" + number, label))
                parts.append(f'<h2 id="s{number}"><small>0{number}</small>{inline(label)}</h2>')
        elif v.startswith("|"):
            rows = [v]
            while lines and lines[0].startswith("|"):
                rows.append(lines.pop(0))
            parts.append(table(rows))
        elif v.startswith("!["):
            label, name = re.fullmatch(r"!\[(.+)\]\((.+)\)", v).groups()
            data = b64encode((C / name).read_bytes()).decode()
            parts.append(
                f'<figure><img alt="{escape(label)}" src="data:image/png;base64,{data}"><figcaption>{escape(label)}</figcaption></figure>'
            )
        elif v.startswith("- "):
            items = [v]
            while lines and lines[0].startswith("- "):
                items.append(lines.pop(0))
            parts.append("<ul>" + "".join("<li>" + inline(k[2:]) + "</li>" for k in items) + "</ul>")
        elif v.startswith("    "):
            parts.append("<pre>" + escape(v.strip()) + "</pre>")
        else:
            parts.append("<p>" + inline(v) + "</p>")

css = """
:root{--ink:#112d40;--green:#006d65;--pale:#d7e5e6;--coral:#bd462a}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:#f6f9f9;font:17px/1.65 'Segoe UI',sans-serif}
header{background:#102d40;color:white;border-bottom:5px solid #009587}section,main{max-width:1060px;margin:auto;padding:2.5rem 5%}
section{padding-top:2.2rem;padding-bottom:2.5rem}
.tag{color:#8ae5d8;font-weight:650;font-size:.81rem;letter-spacing:.13em}h1{font-size:clamp(2rem,4vw,3.55rem);line-height:1.13;letter-spacing:-.03em;max-width:900px;margin:1.25rem 0 2rem}
.metrics{display:flex;flex-wrap:wrap;gap:1.1rem 2.8rem;border-top:1px solid #356075;padding-top:1rem}
.metrics div{display:grid;font-size:.92rem;color:#cfe3e9}.metrics b{font-size:1.87rem;color:white}
main{padding-top:1.5rem;background:white}main>p:first-child{font-size:1.2rem;line-height:1.6}strong,a{color:var(--green)}a{text-underline-offset:3px}
h2{border-top:1px solid var(--pale);margin:2.6rem 0 1.15rem;padding-top:1.3rem;font-size:1.72rem;line-height:1.23;letter-spacing:-.02em}
small{display:block;color:var(--coral);font-size:.76rem;letter-spacing:.085em;margin-bottom:.6rem}h3{font-size:1.22rem}
.scroll{overflow:auto}table{border-collapse:collapse;font-size:.91rem;line-height:1.46;width:100%;font-variant-numeric:tabular-nums}
td,th{padding:.68rem;text-align:right;border-bottom:1px solid var(--pale)}td:first-child,th:first-child{text-align:left}th{background:#e8f4f2;color:#195551}tr:nth-child(even){background:#f7fafb}
table:has(th:nth-child(3):last-child) :is(td,th){text-align:left}
figure{margin:1.9rem 0;border:1px solid var(--pale);border-radius:8px;overflow:hidden}img{width:100%;display:block}
figcaption{padding:.6rem 1rem;color:#406076;font-size:.86rem;background:#f4f8fa}nav{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:.6rem 1.2rem;margin-top:.85rem;font-size:.91rem}details{margin:1.7rem 0;padding:1rem 1.35rem;background:#f2f7f7}summary{cursor:pointer;color:var(--green);font-weight:600}
pre{white-space:pre-wrap;background:#eff5f5;padding:1rem}li{margin-bottom:.55rem}footer{text-align:center;padding:1.8rem;font-size:.85rem}
@media print{body{font-size:10pt;background:white}main,section{padding:.3rem;max-width:none}details,footer{display:none}header{background:white;color:var(--ink)}.tag,.metrics b,.metrics div{color:var(--green)}figure,table,tr{break-inside:avoid}h2,h3{break-after:avoid}.scroll{overflow:visible}td,th{font-size:8pt;padding:.32rem}}
"""
menu = (
    "<details><summary>Sommaire et annexes</summary><nav>"
    + "".join(f'<a href="#{key}">{i + 1:02d} · {escape(label)}</a>' for i, (key, label) in enumerate(nav))
    + "</nav></details>"
)
document = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>L02-B3f · {escape(headline)}</title><style>{css}</style></head>
<body id="top"><header><section><div class="tag">QF SOLVER &nbsp; / &nbsp; 0.3.0 &nbsp; / &nbsp; L02-B3f &nbsp; · &nbsp; MÉCANIQUE NUMÉRIQUE</div>
<h1>{escape(headline)}</h1><div class="metrics"><div><b>16</b>triangles historiques</div><div><b>12 792</b>carrés de validation</div><div><b>0,120 %</b>écart maximal de norme</div><div><b>0</b>résolution globale</div></div></section></header>
<main>{"".join(parts[:2])}{menu}{"".join(parts[2:])}</main><footer><a href="#top">Haut du rapport</a> &nbsp; · &nbsp; <a href="EVIDENCE.md">Preuves et rejeu</a> &nbsp; · &nbsp; MITC3 expérimental</footer></body></html>"""
assert document.count("data:image/png;base64,") == 9
assert len(nav) == 12
(C / "RAPPORT.html").write_bytes(document.encode("utf-8"))
print(len(document), len(nav))
