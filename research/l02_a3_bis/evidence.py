"""Package archived run files with per-member SHA-256 and verify the ZIP."""

import hashlib
import json
from pathlib import Path
import sys
import zipfile

campaign, wheel, prior_archive, output = map(Path, sys.argv[1:5])
mode = sys.argv[5] if len(sys.argv) > 5 else "private"
if mode not in {"private", "public"}:
    raise ValueError("mode must be private or public")
sha = lambda data: hashlib.sha256(data).hexdigest()
members = {}
for path in sorted(campaign.rglob("*")):
    if path.is_file() and "tmp" not in path.relative_to(campaign).parts and "__pycache__" not in path.parts:
        members["campaign/" + path.relative_to(campaign).as_posix()] = path.read_bytes()
redactions = {}
if mode == "private":
    members["wheel/" + wheel.name] = wheel.read_bytes()
    members["prior/" + prior_archive.name] = prior_archive.read_bytes()
else:
    # Redact personal profile paths in text only. Source ZIPs and numeric arrays
    # remain byte-for-byte unchanged; original receipts remain in the full ZIP.
    profile = str(Path.home())
    variants = {profile, profile.replace("\\", "/"), profile.replace("\\", "\\\\")}
    for name, data in list(members.items()):
        if not name.endswith((".json", ".log", ".xml", ".txt")):
            continue
        changed = data
        for variant in variants:
            changed = changed.replace(variant.encode("utf-8"), b"<USERPROFILE>")
        if changed != data:
            redactions[name] = {"original_sha256": sha(data), "public_sha256": sha(changed)}
            members[name] = changed
    members["PUBLIC_REDACTIONS.json"] = (json.dumps(redactions, indent=2, sort_keys=True) + "\n").encode()
inventory = {name: sha(data) for name, data in members.items()}
members["SHA256SUMS.json"] = (json.dumps(inventory, indent=2, sort_keys=True) + "\n").encode()
with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for name, data in members.items():
        archive.writestr(name, data)
with zipfile.ZipFile(output) as archive:
    if set(archive.namelist()) != set(members) or any(
        sha(archive.read(name)) != value for name, value in inventory.items()
    ):
        raise ValueError("evidence archive member verification failed")
print(json.dumps({"archive": str(output), "sha256": sha(output.read_bytes()), "members": len(inventory)}))
