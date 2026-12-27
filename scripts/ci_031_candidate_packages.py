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


SOURCE = '1cd48479690333c1036b704ea1fe8b142201ae54'
SOURCE_TREE = 'ed3854be31c539fda6d14218dda7590da3dcbb78'
SRC_TREE = '666dd70c6418ce251e10ab7e643c818357cef9c1'
SEALED = {'schema_version': 1, 'profile': 'QF031_SEALED_DISTRIBUTIONS', 'source_sha': '1cd48479690333c1036b704ea1fe8b142201ae54', 'source_tree': 'ed3854be31c539fda6d14218dda7590da3dcbb78', 'assets': {'qf_solver-0.3.1-py3-none-any.whl': {'bytes': 2182910, 'sha256': '0037e202a1d27aeaefabd970ca40911bbcd3d01c45b0cb4ae15472fe83e8fc5f'}, 'qf_solver-0.3.1.tar.gz': {'bytes': 1717453, 'sha256': '0cbdb4461b23eb4a2504807c4f4c3e4a49bfd0bb142bf2df6e97f3616fc23cc7'}}}
STAGING = {'repository': 'emptiesvoid-cloud/qf0212-pypi-staging-private', 'commit': 'a26c5a516dfa1acdc542ea895e00f745394c1e30', 'tree': '5deafffcb31b7ff166420c7a4789e64661e4215d', 'files': {'qf031-sealed/manifest.json': {'bytes': 510, 'sha256': '93e1e6779c9a38801309c56527364a083c7267cc36e88e896faaf34633edf48a', 'blob': '3a32dc71aead01d5d0fe3186ffa2c0a1ec732ade'}, 'qf031-sealed/qf_solver-0.3.1-py3-none-any.whl': {'bytes': 2182910, 'sha256': '0037e202a1d27aeaefabd970ca40911bbcd3d01c45b0cb4ae15472fe83e8fc5f', 'blob': 'adb3d0c1e71e1b5702f8f5470f35f4c8e6fb82dc'}, 'qf031-sealed/qf_solver-0.3.1.tar.gz': {'bytes': 1717453, 'sha256': '0cbdb4461b23eb4a2504807c4f4c3e4a49bfd0bb142bf2df6e97f3616fc23cc7', 'blob': 'b7fbcd05f3c7a44e694dcaefeeb4f20c2a39a866'}}, 'installation_index_sha256': '7a23faeda81482f4b2807a60f25e1a1d03c3aeef9f1586024d39c69535213d3f'}
INSTALL_INDEX = '7a23faeda81482f4b2807a60f25e1a1d03c3aeef9f1586024d39c69535213d3f'
INPUTS = '108771694e52fed92000e9daf0ee6488b95259e460faf0cd1fdb774b1bb38808'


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
