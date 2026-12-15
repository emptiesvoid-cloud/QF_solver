"""Copy verified B3a files, replacing only machine-specific path prefixes. No edits to originals."""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from intake import audit, sha


def main(home):
    target = Path(__file__).resolve().parents[1] / "l02_b3a"
    info = audit(home)
    source = home / "review"
    mapping = {}
    for name, digest in info["files"].items():
        value = (source / name).read_bytes()
        if not name.endswith(".png"):
            value = re.sub(rb"(?i)[a-z]:[\\/]+qf_l02_b(3a|1)_20261215", rb"<WORK_B\1>", value)
            if name.endswith((".md", ".html")):
                value = value.replace(b"<WORK_B3a>", b"WORK_B3a").replace(b"<WORK_B1>", b"WORK_B1")
        p = target / name
        p.parent.mkdir(parents=True, exist_ok=True)
        if name == "README.md":
            value = (
                "> **Édition publique.** Les racines de travail sont anonymisées. "
                "Les sommes de SHA256SUMS.txt et le vérificateur de livraison concernent le paquet Owner original. "
                "Pour cette édition, voir [le registre des correspondances](provenance.json) et "
                "[la vérification publique](../l02_b3b/README.md).\n\n"
            ).encode() + value
        if p.exists():
            assert p.read_bytes() == value
        else:
            p.write_bytes(value)
        mapping[name] = dict(original=digest, public=sha(p), different=sha(p) != digest)
    output = target / "provenance.json"
    result = dict(
        archive_owner=info["zip_sha256"],
        archive_count=info["zip_members"],
        mapping=mapping,
        note="Original manifest retained verbatim. Public path substitutions and clarification of the README only.",
    )
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf8")
    print(len(mapping), sum(v["different"] for v in mapping.values()))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
