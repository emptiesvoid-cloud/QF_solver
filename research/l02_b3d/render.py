"""Render the standalone B3d review with its scientific figures and correction history."""
import base64
import csv
import json
import re
import sys
from pathlib import Path
import markdown

def make(src,out):
    docs=[("REPORT","rapport","Résultats"),("METHODS","methodes","Méthodes"),("CONDITIONING","conditionnement","Conditionnement"),
          ("MATRIX_PROVENANCE","provenance","Matrices"),("PROTOCOL","protocole","Protocole"),("LIMITATIONS","limites","Limites"),
          ("EVIDENCE","preuves","Preuves")]
    links={n+".md":a for n,a,_ in docs}
    page="""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>L02-B3d · Incertitude algébrique MITC3</title><style>
:root{--ink:#172f42;--ink2:#4c6575;--teal:#086f70;--light:#eff4f5;--white:#fff;--line:#d6e0e6}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:72px}body{margin:0;background:var(--light);color:var(--ink);font:16px/1.6 "Segoe UI",sans-serif}.wrap{max-width:1130px;width:94%;margin:auto}
header{background:#122f43;color:#fff;padding:3rem 0 2.8rem}header h1{max-width:800px;font-weight:650;font-size:clamp(2rem,4vw,3.15rem);line-height:1.08;letter-spacing:-.043em;margin:.55em 0 .4em}header b{color:#8ed6d0;letter-spacing:.14em;font-size:.81rem}header p{max-width:840px;color:#daeaed;margin:.7em 0}
nav{position:sticky;top:0;z-index:5;background:white;border-bottom:1px solid var(--line);overflow:auto}nav .wrap{padding:.91rem 0;display:flex;gap:1.2rem;white-space:nowrap}nav a{text-decoration:none;font-size:.92em;font-weight:650}
a{color:#125d7a;text-underline-offset:.18em}main{padding-bottom:2em}section{border:1px solid var(--line);background:white;border-radius:.45rem;margin:1.15rem 0;padding:clamp(1.05rem,3.5vw,2.7rem)}
h1,h2,h3{line-height:1.22;letter-spacing:-.027em}section h1{font-size:clamp(1.55rem,2.2vw,2.15rem);margin-top:0}h2{border-top:1px solid var(--line);padding-top:1.1em;margin:2.1em 0 .8em}p{margin:.8em 0;font-size:1.01rem}li{margin:.42em 0}
img{display:block;width:100%;height:auto;max-width:1090px;margin:2rem auto}.table-scroll{overflow:auto;margin:1.1rem 0}table{border-collapse:collapse;line-height:1.38;width:100%;font-size:.92rem;font-variant-numeric:tabular-nums}th,td{border-bottom:1px solid var(--line);padding:.65em .8em;vertical-align:top}th{background:#e2eef2;color:#144050;text-align:left}tr:nth-child(even){background:#f5f8f9}tbody tr:hover{background:#f0f7f6}
code{font: .84em/1.45 Consolas,monospace;background:#eff4f7;padding:.13em .24em;overflow-wrap:anywhere}pre{white-space:pre-wrap}pre code{display:block;padding:1em}.note{border-left:4px solid #aa502d;background:#fff3ec;color:#733519;padding:.8em 1em}.select{font:inherit;margin-left:.45rem;padding:.38em .7em;border:1px solid #77919d;color:var(--ink);background:white;border-radius:.3em}
@media print{body{background:white;font-size:10pt}nav,.interactive{display:none}header{background:white;color:var(--ink);padding:0 0 1em}header b,header p{color:var(--ink)}section{border:0;padding:0;break-before:page}img{width:100%;max-height:21cm;object-fit:contain;break-inside:avoid}h2,h3{break-after:avoid}.table-scroll{overflow:visible}table{font-size:8pt}tr{break-inside:avoid}}
</style></head>
<body><header><div class="wrap"><b>QF SOLVER 0.3.0 &nbsp; / &nbsp; L02-B3d</b>
<h1>Incertitude algébrique et cisaillement MITC3</h1>
<p>Après correction des deux systèmes archivés, l’erreur L² de cisaillement reste à 17,5046 % sur AC80 et 66,9692 % sur DAM80.</p></div></header>
<nav><div class="wrap"><a href="#historique">Historique</a>"""
    for _,anchor,label in docs: page+=f'<a href="#{anchor}">{label}</a>'
    page+='</div></nav><main class="wrap">'
    page+="""
<section class="interactive" id="historique"><h1>Comparer les corrections</h1>
<p class="note">Les deux résidus B1 corrigés sont inférieurs à 10⁻¹⁰ avec les termes séparés. Un arrondi unique du déplacement les ramène vers la précision binary64.</p>
<label>Triangulation <select class="select" id="cas"><option>AC80</option><option>DAM80</option></select></label>
<div class="table-scroll"><table><thead><tr><th>Correction</th><th>Résidu réduit étendu</th><th>Résidu réduit CSR, un vecteur</th><th>Erreur rétrograde normwise</th><th>Norme L² de la correction</th></tr></thead><tbody id="rows"></tbody></table></div></section>
"""
    with (src/"RESIDUAL_HISTORY.csv").open("r",encoding="utf-8") as f:
        data={c:[] for c in ("AC80","DAM80")}
        for r in csv.DictReader(f):
            data[r["id"]].append([int(r["step"]),float(r["B1"]),float(r["B1_single_csr"]),float(r["normwise"]),
                float(r["delta_l2"]) if r["delta_l2"] else None])
    assert all(len(v)==4 for v in data.values())
    page+="<script>const rows="+json.dumps(data,allow_nan=False)+";\n"+"""
const el=x=>document.getElementById(x);
function change(){el("rows").innerHTML=rows[el("cas").value].map(line=>"<tr><th>"+line[0]+"</th>"+line.slice(1).map(x=>"<td>"+(x===null?"—":x.toExponential(3).replace(".",","))+"</td>").join("")+"</tr>").join("");}
el("cas").onchange=change;change();</script>"""
    for name,anchor,_ in docs:
        v=markdown.markdown((src/(name+".md")).read_text("utf8"),extensions=["markdown.extensions.tables","markdown.extensions.fenced_code"])
        v=re.sub(r'href="([^"]+)"',lambda m:f'href="#{links[m.group(1)]}"' if m.group(1) in links else m.group(0),v)
        v=re.sub(r'src="(figures/[^"]+\.png)"',lambda m:'src="data:image/png;base64,'+
            base64.b64encode((src/m.group(1)).read_bytes()).decode()+'"',v)
        v=v.replace("<table>",'<div class="table-scroll"><table>').replace("</table>","</table></div>")
        page+=f'<section id="{anchor}">'+v+"</section>"
    page+="</main></body></html>"
    assert page.count('src="data:image/png;base64,')==7
    assert all('id="'+x+'"' in page for x in re.findall(r'href="#([^"]+)"',page))
    assert page.count("<table>")==page.count("</table>")
    out.write_text(page,encoding="utf8",newline="\n")
    print("Standalone review",out.stat().st_size)

if __name__=="__main__":
    make(*map(Path,sys.argv[1:]))
