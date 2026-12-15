"""Self-contained French technical report with a local sample explorer."""

from pathlib import Path
import base64, html, json, re, sys

sys.path.insert(0, str(Path(__file__).parent))
from common import C, rows, check

check()
esc = html.escape
doclinks = {
    "L01_RESIDUAL_DIAGNOSTIC.md": "l01",
    "J23_TRANSFER_CONTRACT.md": "contract",
    "PROTOCOL.md": "protocol",
    "EVIDENCE.md": "proof",
    "ROADMAP_L03_B.md": "road",
    "REPORT.html": "top",
}


def link(m):
    label, target = m.groups()
    if target in doclinks:
        return f'<a href="#{doclinks[target]}">{label}</a>'
    if not target.startswith("https://"):
        target = (
            "https://github.com/emptiesvoid-cloud/QF_solver/blob/dfdd3cfd053312ab2da4d66870b8cc31c782d1c0/" + target[6:]
            if target.startswith("../../")
            else ""
        )
    if target:
        return f'<a href="{target}">{label}</a>'
    return '<span class="local">' + label + "</span>"


def fmt(s):
    s = esc(s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", s)


def convert(name, main=False):
    lines = (C / name).read_text(encoding="utf-8-sig").splitlines()
    out = []
    i = 1
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line:
            continue
        if line.startswith("```"):
            start = i
            while not lines[i].startswith("```"):
                i += 1
            out.append("<pre>" + esc("\n".join(lines[start:i])) + "</pre>")
            i += 1
        elif line.startswith("## "):
            key = f' id="s{line[3]}"' if main else ""
            out.append(f"<h2{key}>" + fmt(line[3:]) + "</h2>")
        elif line.startswith("!["):
            alt, path = re.fullmatch(r"!\[(.+)\]\((.+)\)", line).groups()
            s = base64.b64encode((C / path).read_bytes()).decode()
            out.append(
                f'<figure><img alt="{esc(alt)}" src="data:image/png;base64,{s}"><figcaption>{esc(alt)}</figcaption></figure>'
            )
            if "deplacements" in path:
                out.append(explorer)
        elif line.startswith("|"):
            cells = lambda ln: [fmt(s.strip()) for s in ln.strip("|").split("|")]
            out.append(
                '<div class="wrap"><table><thead><tr>'
                + "".join("<th>" + s + "</th>" for s in cells(line))
                + "</tr></thead><tbody>"
            )
            i += 1
            while i < len(lines) and lines[i].startswith("|"):
                out.append("<tr>" + "".join("<td>" + s + "</td>" for s in cells(lines[i])) + "</tr>")
                i += 1
            out.append("</tbody></table></div>")
        else:
            out.append("<p>" + fmt(line) + "</p>")
    return "\n".join(out)


style = """
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:70px}body{margin:0;color:#163044;background:#f4f6f6;font:16px/1.61 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}header,footer{background:#0d2d42;color:#fff}header{border-top:6px solid #1fc5a6}main,.shell{width:min(1120px,93%);margin:auto}header .shell{padding:42px 12px 32px}.tag{color:#8ce4d0;letter-spacing:.14em;font-size:12px;font-weight:700}h1{font-size:clamp(2rem,4vw,3.8rem);font-weight:620;line-height:1.13;letter-spacing:-.043em;margin:.4em 0}header p{font-size:18px;max-width:780px;color:#d9e8ef}nav{background:#fff;box-shadow:0 2px 6px #0e304117;position:sticky;top:0;z-index:2}nav .shell{display:flex;overflow:auto;gap:25px;padding:14px 10px}nav a{white-space:nowrap;font-size:14px;text-decoration:none;font-weight:600}a{color:#006e65;text-underline-offset:.18em}a:focus-visible,summary:focus-visible{outline:2px solid #c78832}main{background:white;padding:clamp(12px,4vw,52px);margin:28px auto;box-shadow:0 3px 25px #0c303808;border-radius:10px}h2{font-size:clamp(1.4rem,3vw,2rem);line-height:1.2;letter-spacing:-.025em;margin:1.6em 0 .7em;border-top:1px solid #b6d2d4;padding-top:1.05em}p{max-width:94ch;overflow-wrap:anywhere}code,pre{font: .84em/1.5 Consolas,monospace;background:#eff4f5;white-space:pre-wrap;overflow-wrap:anywhere}pre{padding:15px}.local{color:#415e70;font-weight:600}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:27px}.cards div{padding:13px 15px;border-left:3px solid #50d0b6;background:#153e56;border-radius:3px}.cards div:nth-child(2){border-color:#ffbe72}.cards b{font-size:1.23rem;letter-spacing:.01em}.cards span{font-size:14px;display:block;color:#cee4ef}.wrap{overflow:auto;max-width:100%;margin:1.3em 0}table{border-collapse:collapse;font-size:.885rem;line-height:1.45;width:100%;font-variant-numeric:tabular-nums}th{background:#14374e;color:#fff;font-weight:550}td,th{padding:10px 12px;text-align:left;vertical-align:top}td{border-bottom:1px solid #dfe9eb;min-width:106px;overflow-wrap:break-word}tr:nth-child(even){background:#f2f7f8}figure{margin:25px 0;padding:14px;background:#fff;border:1px solid #e1eaeb;border-radius:8px}img{display:block;width:100%;height:auto}figcaption{text-align:center;color:#456178;font-size:.87rem;margin-top:10px}.probe{padding:22px;background:#eaf5f3;border:1px solid #c0e0dd;border-radius:8px;margin:1.2em 0}.probe h3{margin:0 0 4px;font-size:1.15em}.probe label{font-weight:600}.probe output{font-weight:700;font-variant-numeric:tabular-nums}.probe input{width:100%;accent-color:#007666}.probe svg{display:block;width:100%;background:#fff;border-radius:3px;margin:14px auto 3px}.probe .wrap{margin:10px 0 0}.probe td{background:white}details{border-bottom:1px solid #c3d6dc;padding:15px 2px}summary{cursor:pointer;font-size:1.05rem;font-weight:600;color:#056560}details h2{font-size:1.3rem}footer .shell{padding:28px 4px}small{color:#4d6470} @media(max-width:680px){.cards{grid-template-columns:1fr}td,th{padding:7px}main{width:97%}figure{padding:4px}.probe{padding:10px}}@media print{body{background:white;font-size:10pt}nav,.probe{display:none}header,footer{background:white;color:#163044}header p,.cards span,.tag{color:#163044}.cards div{background:#eee}figure,tr,h2,summary{break-inside:avoid}h2{break-after:avoid}main,.shell{margin:0;width:100%;padding:0;box-shadow:none}.wrap{overflow:visible}table{font-size:8pt}td,th{min-width:0;padding:4px}th{background:#eee;color:#163044}html{scroll-padding-top:0}}"""
d = rows(C / "J23_DISPLACEMENTS.csv")
data = [
    [float(r[prefix + "_" + probe + "_uz_m"]) for probe in ("midspan", "tip") for prefix in ("current", "qf", "aster")]
    for r in d
]
points = " ".join(f"{i + 1},{90 - row[3] * 480000:.3f}" for i, row in enumerate(data))
explorer = f"""<section class="probe"><h3>Explorer les 800 instants communs</h3>
<label for="n">Pas choisi</label> <output id="clock" for="n"></output>
<svg viewBox="0 0 801 180" role="img" aria-label="Déplacement de l’extrémité et repère du pas choisi">
<path d="M0,90 H801" stroke="#bfd0d7"/><polyline points="{points}" stroke="#007765" fill="none" stroke-width="2.2"/>
<path id="cursor" d="M0,0 V180" stroke="#b74022" stroke-width="2"/><circle id="dot" r="4.3" fill="#b74022"/></svg>
<input type="range" min="1" max="800" value="800" step="1" id="n">
<small>La ligne verticale suit le pas natif de 0,1 ms. Les écarts signés sont calculés dans le sens courant moins référence.</small>
<div class="wrap"><table><thead><tr><th>Sonde</th><th>QF courant (µm)</th><th>QF historique (µm)</th><th>Code_Aster (µm)</th><th>Δ QF (fm)</th><th>Δ Aster (pm)</th></tr></thead>
<tbody id="samples"></tbody></table></div></section>"""
page = (
    """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>L03-A · Transfert J23 et résidu Newmark</title><style>"""
    + style
    + """</style></head><body id="top">
<header><div class="shell"><div class="tag">QF SOLVER · 0.3.0 &nbsp; / &nbsp; L03-A &nbsp; / &nbsp; DYNAMIQUE LINÉAIRE</div>
<h1>Transfert J23 et résidu Newmark</h1>
<p>Une console TET10, deux références et 800 pas de temps. La concordance des historiques et le contrôle de l’équilibre reçoivent des verdicts distincts.</p>
<div class="cards"><div><b>PASS_TRANSFER</b><span>8 comparaisons satisfaites</span></div><div><b>WARNING</b><span>Audits terminaux L01 et J23</span></div><div><b>1 appel public</b><span>Aucune relance mécanique</span></div></div></div></header>
<nav><div class="shell"><a href="#top">Verdict</a><a href="#s1">Capacités</a><a href="#s2">L01</a><a href="#s3">Prévol</a><a href="#s4">Historiques</a><a href="#s5">Bilans</a><a href="#s6">Limites</a><a href="#annexes">Annexes</a></div></nav><main>"""
)
page += convert("REPORT.md", True)
page += '<h2 id="annexes">Annexes de vérification</h2>'
for name, key in doclinks.items():
    if key == "top":
        continue
    title = (C / name).read_text(encoding="utf-8-sig").splitlines()[0][2:]
    page += f'<details id="{key}"><summary>{esc(title)}</summary>' + convert(name) + "</details>"
page += '</main><footer><div class="shell">QF Solver · L03-A · 15 décembre 2026 · Baseline scientifique dfdd3cfd05 · Qualification inchangée</div></footer><script>'
page += "const data=" + json.dumps(data, separators=(",", ":")) + ";\n"
page += """const g=id=>document.getElementById(id);
const show=()=>{const n=Number(g('n').value),v=data[n-1];
g('clock').textContent=n+' / 800 · '+(n/10).toFixed(1).replace('.',',')+' ms';
g('cursor').setAttribute('transform','translate('+n+',0)');
g('dot').setAttribute('cx',n);g('dot').setAttribute('cy',90-v[3]*480000);
const f=(x,k)=>x.toFixed(k).replace('.',',');
g('samples').innerHTML=['Mi-portée','Bout'].map((name,i)=>{const [a,b,c]=v.slice(3*i,3*i+3);
return '<tr><td>'+name+'</td>'+[f(a*1e6,10),f(b*1e6,10),f(c*1e6,10),f((a-b)*1e15,6),f((a-c)*1e12,6)].map(x=>'<td>'+x+'</td>').join('')+'</tr>';}).join('');};
g('n').addEventListener('input',show);show();
function expand(){const el=g(location.hash.slice(1));if(el && el.tagName==='DETAILS')el.open=true;}
window.addEventListener('hashchange',expand);expand();
window.addEventListener('beforeprint',()=>document.querySelectorAll('details').forEach(el=>el.open=true));
</script></body></html>"""
assert len(data) == 800 and page.count("data:image/png;base64,") == 6 and "<script src" not in page
(C / "REPORT.html").write_bytes(page.encode())
print("Report", len(page), "characters")
