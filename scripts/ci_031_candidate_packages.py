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


SOURCE = '8aa038b647d4a6c30b3cac47337ba871c7f75f64'
SOURCE_TREE = 'ffdc34eadda652e9a2d3a09b465ff38f1078265d'
SRC_TREE = 'c5c5b8a44dac55574bb9c1eacf05ead72273adb2'
SEALED = {'assets': {'qf_solver-0.3.1-py3-none-any.whl': {'bytes': 2178537, 'sha256': 'c255bcc315fcc10bbaf9d656cd5b0a9695638d2c1bd4462b309107fd55a684a4'}, 'qf_solver-0.3.1.tar.gz': {'bytes': 1712655, 'sha256': '4d0e91aa72fa6da85206b2eeaa73843391f1182e0bbe913b549ed0b12611e743'}}, 'profile': 'QF031_SEALED_DISTRIBUTIONS', 'schema_version': 1, 'source_sha': '8aa038b647d4a6c30b3cac47337ba871c7f75f64', 'source_tree': 'ffdc34eadda652e9a2d3a09b465ff38f1078265d'}
STAGING = {'commit': 'a876b34ff6dd7f5d1aece134b8388a03bf009e32', 'files': {'qf031-sealed/manifest.json': {'blob': '7822f00f7b65c335305a515b53646c018f73ddc7', 'bytes': 510, 'sha256': 'da62ec6aba475982530d8512d94860e436639e20848ea298d1fccec8a547f520'}, 'qf031-sealed/qf_solver-0.3.1-py3-none-any.whl': {'blob': '25ff929d0cfbd2543c2abd9bdcedaa12fb5a6328', 'bytes': 2178537, 'sha256': 'c255bcc315fcc10bbaf9d656cd5b0a9695638d2c1bd4462b309107fd55a684a4'}, 'qf031-sealed/qf_solver-0.3.1.tar.gz': {'blob': '8e5ac27b9d860c5e491959ee7de36b32d78e3e2e', 'bytes': 1712655, 'sha256': '4d0e91aa72fa6da85206b2eeaa73843391f1182e0bbe913b549ed0b12611e743'}}, 'installation_index_sha256': '20aace75c8779fee0ceed21659221d6ec9f449b567f90d194e74dafeda41184e', 'repository': 'emptiesvoid-cloud/qf0212-pypi-staging-private', 'tree': '3e5b7abd9cb3e75ad6417411cda7489805a9cd30'}
INSTALL_INDEX = '20aace75c8779fee0ceed21659221d6ec9f449b567f90d194e74dafeda41184e'
INPUTS = 'cb169e013ad89c0112c8f34d3f0db15c7d4af71c43eb05e8ccffd0ac45ed7f57'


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
                require(len(names) == len(set(names)) == 737, "wheel inventory")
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
                require(sum(m.isfile() for m in members) == 747 and len({m.name for m in members}) == len(members)
                        and all(m.isfile() or m.isdir() for m in members), "sdist inventory")
                raw = t.extractfile("qf_solver-0.3.1/PKG-INFO").read()
        metadata = email.parser.BytesParser().parsebytes(raw)
        require(metadata["Name"] == "qf-solver" and metadata["Version"] == "0.3.1"
                and metadata["Requires-Python"] == ">=3.10" and metadata["License-Expression"] == "Apache-2.0"
                and raw.replace(b"\r\n", b"\n").split(b"\n\n", 1)[1].rstrip()
                == git(ROOT, "show", SOURCE+":README.md").rstrip(), "package metadata")
