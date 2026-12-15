"""Document rendering only. Requires Python-Markdown. No network resources."""

import base64
import re
from pathlib import Path

import markdown

base = Path(__file__).resolve().parents[1]


def data(name):
    return "data:image/png;base64," + base64.b64encode((base / name).read_bytes()).decode("ascii")


def render(name):
    text = (base / (name + ".md")).read_text(encoding="utf-8")
    page = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    for target in ["REPORT", "README", "METHODS"]:
        page = page.replace('href="' + target + '.md"', 'href="#' + target + '"')
    page = page.replace('href="RAPPORT.html"', 'href="#REPORT"')
    page = page.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    return re.sub(r'src="(results/[^"]+\.png)"', lambda m: 'src="' + data(m[1]) + '"', page)


css = """
:root{color-scheme:light;--ink:#172f46;--teal:#02665f}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:#f1f5f7;font:17px/1.57 "Segoe UI",sans-serif}
nav{display:flex;flex-wrap:wrap;gap:12px 25px;align-items:center;padding:13px max(4%,calc((100% - 1020px)/2));background:#142f46;color:#fff}
nav a{color:white;text-decoration:none;font-size:15px}nav b{margin-right:auto;letter-spacing:1.4px}
main{background:white;max-width:1160px;margin:auto;padding:30px clamp(18px,5vw,70px) 65px}
a{color:var(--teal);text-underline-offset:3px;overflow-wrap:anywhere}
h1,h2,h3{line-height:1.16;text-wrap:balance}h1{font-size:clamp(29px,4.4vw,47px);letter-spacing:-.03em}
h2{font-size:28px;margin-top:1.55em;padding-top:20px;border-top:1px solid #d5e0e5}
h3{margin-top:1.6em;font-size:21px;color:var(--teal)}img{display:block;width:100%;height:auto}
section{margin-bottom:55px}section+section{padding-top:24px;border-top:4px solid var(--teal)}
#REPORT>p:first-of-type{font-size:15px;letter-spacing:.02em;color:var(--teal)}
#REPORT>p:nth-of-type(2){font-size:19px;border-left:5px solid var(--teal);padding:.8em 1.15em;background:#ecf7f4}
.scroll{overflow-x:auto;margin:22px 0}table{border-collapse:collapse;width:100%;font-size:15px;line-height:1.42;font-variant-numeric:tabular-nums}
td,th{padding:9px 11px;text-align:left;border-bottom:1px solid #dfe7ea;vertical-align:top}th{background:#1b4058;color:#fff}
tr:nth-child(even){background:#f3f7f9}pre{padding:18px;background:#eef4f7;overflow:auto;line-height:1.6;font-size:15px}
code{font-family:Consolas,monospace;font-size:.92em;overflow-wrap:anywhere}p code,td code{background:#edf4f6;padding:1px 3px}
li{margin:8px 0}summary{cursor:pointer;padding:12px;background:#e8f4f3;color:var(--teal);font-weight:bold;margin:10px 0}
@media print{body,main{background:white;font-size:11pt;padding:0}nav{display:none}table,pre{font-size:9pt}h1{font-size:24pt}h2{font-size:16pt}h2,h3{break-after:avoid}tr,img{break-inside:avoid}pre{white-space:pre-wrap}section+section{break-before:page}td,th{padding:4px}th{background:#eee;color:black}}
"""
page = (
    '<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>L02-B3a · Cisaillement MITC3</title><style>'
    + css
    + "</style><body>"
)
page += '<nav><b>QF SOLVER · 0.3.0</b><a href="#REPORT">Diagnostic</a><a href="#atlas">Cartes</a><a href="#METHODS">Dérivation</a><a href="#README">Preuves et reçus</a></nav><main>'
page += (
    '<section id="REPORT">'
    + render("REPORT")
    + '</section><section id="atlas"><h1>Cartes des 18 plaques</h1>'
)
for n in (3, 2, 1):
    page += (
        "<details"
        + (" open" if n == 3 else "")
        + "><summary>N"
        + str(n)
        + " · "
        + str(5 * 2**n)
        + " × "
        + str(4 * 2**n)
        + ' carrés</summary><img alt="Atlas N'
        + str(n)
        + '" src="'
        + data("results/atlas-N" + str(n) + ".png")
        + '"></details>'
    )
page += "</section>"
for k in ["METHODS", "README"]:
    page += '<section id="' + k + '">' + render(k) + "</section>"
page += "</main></body></html>"
for href in re.findall('href="([^"]+)"', page):
    if href.startswith("https://"):
        continue
    if href.startswith("#"):
        assert 'id="' + href[1:] + '"' in page
    else:
        assert (base / href).exists() or href == "SHA256SUMS.txt", href
assert page.count("data:image/png;") == 4 and "<script" not in page
(base / "RAPPORT.html").write_text(page, encoding="utf8")
print(markdown.__version__, page.count("<table>"), "tables, all internal links checked")
