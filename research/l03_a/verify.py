"""Audit only the scientific publication directory, and optionally issue its manifest."""

import hashlib, sys, csv, zipfile, ast, re, json
from html.parser import HTMLParser
from pathlib import Path

C = Path(__file__).resolve().parent


def sha(f):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def rows(f):
    with (C / f).open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


class Inspect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.targets = set()
        self.images = 0

    def handle_starttag(self, k, attrs):
        a = dict(attrs)
        if "id" in a:
            assert a["id"] not in self.ids
            self.ids.add(a["id"])
        if k == "img":
            assert a["alt"] and a["src"].startswith("data:image/png;base64,")
            self.images += 1
        if k == "script":
            assert "src" not in a
        if k == "a" and a["href"].startswith("#"):
            self.targets.add(a["href"][1:])


def audit():
    assert __debug__
    manifest = C / "SHA256SUMS"
    paths = sorted(p for p in C.rglob("*") if p.is_file() and p != manifest and "__pycache__" not in p.parts)
    prov = load(C / "PROVENANCE.json")
    for p in paths:
        assert not p.is_symlink() and p.stat().st_size > 0
        if p.suffix == ".py":
            ast.parse(p.read_bytes())
        if p.suffix == ".md":
            for t in re.findall(r"\]\(([^)]+)\)", p.read_text(encoding="utf-8-sig")):
                if not t.startswith(("https://", "../../")):
                    assert (C / t).exists() or t == "SHA256SUMS", t
        if p.suffix in (".zip", ".xz"):
            assert prov["archives"][p.name]["sha256"] == sha(p)
        if p.suffix == ".zip":
            with zipfile.ZipFile(p) as z:
                assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
        elif p.suffix not in (".png", ".xz"):
            assert not re.search(
                rb"(?i)([a-z]:[\\/](users|documents)[\\/]|github_pat_[A-Za-z0-9_]{24,}|gh[pousr]_[A-Za-z0-9]{28,})",
                p.read_bytes(),
            ), p.name
    assert len(rows("J23_DISPLACEMENTS.csv")) == len(rows("J23_ENERGY_AND_BALANCE.csv")) == 800
    assert len(rows("L01_RESIDUAL_COMPARISON.csv")) == 32 and len(rows("L01_HISTORY.csv")) == 1000
    assert len(rows("J23_REACTION_WRENCHES.csv")) == 100 and len(rows("J23_BALANCE_CONTEXT.csv")) == 1200
    controls = [r for r in rows("J23_COMPARISONS.csv") if r["threshold"]]
    assert len(controls) == 8 and all(
        r["status"] == "PASS" and float(r["time_gap_s"]) <= 1e-12 and float(r["relative_peak"]) <= float(r["threshold"])
        for r in controls
    )
    page = Inspect()
    page.feed((C / "REPORT.html").read_text(encoding="utf-8"))
    assert page.images == 6 and page.targets <= page.ids, page.targets - page.ids
    files = sorted((p.relative_to(C).as_posix(), sha(p)) for p in paths)
    payload = "".join(h + "  " + f + "\n" for f, h in files).encode()
    if sys.argv[1:] == ["issue"]:
        with manifest.open("xb") as file:
            file.write(payload)
    assert payload == manifest.read_bytes()
    print("verified", len(files), sha(manifest))


if __name__ == "__main__":
    audit()
