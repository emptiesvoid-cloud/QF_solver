"""Pinned candidate distribution identities. Historical R5 remains separate."""
from __future__ import annotations

from ci_031_contract import ROOT, git, require, rev, sha
import email.parser
import tarfile
import zipfile
import base64
import csv
import hashlib
import io


SOURCE = '336e48a869bad460e994d40933d6e1abfc7859d1'
SOURCE_TREE = '8c8ebbfb2adefbf3da025c148e156fd37dd36ea1'
SRC_TREE = 'c02b18749a2cc1b0f16b0f96a33501f432fe5f04'
SEALED = {'schema_version': 1, 'profile': 'QF031_SEALED_DISTRIBUTIONS', 'source_sha': '336e48a869bad460e994d40933d6e1abfc7859d1', 'source_tree': '8c8ebbfb2adefbf3da025c148e156fd37dd36ea1', 'assets': {'qf_solver-0.3.1-py3-none-any.whl': {'bytes': 2181112, 'sha256': '2b4222d6e425a0ab82fd25c00bb6b082f3f7920dfb4c18d045af67bf259ff433'}, 'qf_solver-0.3.1.tar.gz': {'bytes': 1715618, 'sha256': '9d7ec3931100d785a0a8f3a6b3f46423e75caa0de33d5b3aeb5f53ed408de94a'}}}
STAGING = {'repository': 'emptiesvoid-cloud/qf0212-pypi-staging-private', 'commit': '3582994dfcf9e6d21ea1d47140d206732f6f9195', 'tree': '3fca378266c2e02405f5f5990abbb14be284517f', 'files': {'qf031-sealed/manifest.json': {'bytes': 510, 'sha256': '027a55037a13a3621fad2193589df03c3f2c6a1d0096f799aa4303ad4a79b035', 'blob': '51f3d8b545a2cc2b2716ceded0c7e5d2e6d39d13'}, 'qf031-sealed/qf_solver-0.3.1-py3-none-any.whl': {'bytes': 2181112, 'sha256': '2b4222d6e425a0ab82fd25c00bb6b082f3f7920dfb4c18d045af67bf259ff433', 'blob': '1865e53f475dbb70db26fd45ef1b20b8f96f4475'}, 'qf031-sealed/qf_solver-0.3.1.tar.gz': {'bytes': 1715618, 'sha256': '9d7ec3931100d785a0a8f3a6b3f46423e75caa0de33d5b3aeb5f53ed408de94a', 'blob': '88e41dba0c2ab9567937976e14c5eff8f5d722a9'}}, 'installation_index_sha256': 'ec07f16c121b337bbe1ef2d71f299632106b39d551e691173dde41cddf3f480e'}
INSTALL_INDEX = 'ec07f16c121b337bbe1ef2d71f299632106b39d551e691173dde41cddf3f480e'
INPUTS = '1eb5305af9ed06e69f9dc408febc819e98dc248dea58d542aa99c4f98d39197a'


def verify_source(head):
    require(rev(ROOT, SOURCE+"^{tree}") == SOURCE_TREE
            and rev(ROOT, SOURCE+":src") == SRC_TREE
            and rev(ROOT, head+":src") == SRC_TREE, "candidate source tree")
    git(ROOT, "merge-base", "--is-ancestor", SOURCE, head)
    require(git(ROOT, "show", head+":README.md") == git(ROOT, "show", SOURCE+":README.md"), "candidate README")


def packages(folder):
    assets = SEALED["assets"]
    require(not folder.is_symlink() and {p.name for p in folder.iterdir()} == set(assets), "package set")
    for name, info in assets.items():
        f = folder/name
        require(f.is_file() and not f.is_symlink() and f.stat().st_size == info["bytes"]
                and sha(f) == info["sha256"], "package drift")
        if name.endswith(".whl"):
            with zipfile.ZipFile(f) as z:
                names = z.namelist()
                require(len(names) == len(set(names)) == 738, "wheel inventory")
                raw = z.read("qf_solver-0.3.1.dist-info/METADATA")
                records = list(csv.reader(io.StringIO(z.read("qf_solver-0.3.1.dist-info/RECORD").decode())))
                require(sorted(row[0] for row in records) == sorted(names), "RECORD coverage")
                for path, digest, size in records:
                    if not digest:
                        require(path == "qf_solver-0.3.1.dist-info/RECORD" and not size, "RECORD omission")
                        continue
                    data = z.read(path)
                    expected = "sha256="+base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
                    require(digest == expected and int(size) == len(data), "RECORD mismatch")
        else:
            with tarfile.open(f) as t:
                members = t.getmembers()
                require(sum(m.isfile() for m in members) == 748 and len({m.name for m in members}) == len(members)
                        and all(m.isfile() or m.isdir() for m in members), "sdist inventory")
                raw = t.extractfile("qf_solver-0.3.1/PKG-INFO").read()
        metadata = email.parser.BytesParser().parsebytes(raw)
        require(metadata["Name"] == "qf-solver" and metadata["Version"] == "0.3.1"
                and metadata["Requires-Python"] == ">=3.10" and metadata["License-Expression"] == "Apache-2.0 AND CC-BY-4.0"
                and raw.replace(b"\r\n", b"\n").split(b"\n\n", 1)[1].rstrip()
                == git(ROOT, "show", SOURCE+":README.md").rstrip(), "package metadata")
