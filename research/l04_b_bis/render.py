"""Render the standalone French report from its Markdown source."""

from pathlib import Path

import markdown

root = Path(__file__).resolve().parent
body = markdown.markdown((root / "REPORT.md").read_text(encoding="utf-8"), extensions=["tables", "fenced_code"])
html = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>L04-B-bis · Localisation native des points de Gauss</title>
<style>
:root { color-scheme: light; background: #f3f6f7; color: #17292c; font: 17px/1.6 system-ui, sans-serif; }
body { margin: 0; }
main { max-width: 64rem; margin: auto; padding: 3rem clamp(1rem, 5vw, 4rem); background: white; }
h1, h2 { line-height: 1.18; letter-spacing: -.025em; color: #113d42; }
h1 { margin: 0; padding-bottom: 1.2rem; border-bottom: 4px solid #16877f; font-size: clamp(2rem, 5vw, 3.2rem); }
h2 { margin-top: 2rem; }
p { max-width: 77ch; }
a { color: #086860; text-underline-offset: .15em; }
code { overflow-wrap: anywhere; color: #123b44; background: #edf4f4; }
table { width: 100%; margin: 1rem 0; border-collapse: collapse; font-size: .9rem; }
th, td { padding: .55rem .65rem; border-bottom: 1px solid #c6d9db; text-align: left; }
th { background: #e6f1f0; }
@media print { main { padding: 0; } h2 { break-after: avoid; } tr { break-inside: avoid; } }
</style>
</head>
<body><main>
""" + body + """
</main></body>
</html>
"""
(root / "REPORT.html").write_text(html, encoding="utf-8", newline="\n")
