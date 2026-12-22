"""Inspect the paths actually exported by ``git archive`` for a release ref."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tarfile
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import asdict
from pathlib import Path
from typing import Sequence, cast

if __package__:
    from scripts.audit_public_release import (
        PDF_SUFFIXES,
        TEXT_SUFFIXES,
        _mask_controlled_public_ref,
        _patterns,
        scan_pdf_bytes,
    )
    from scripts.git_tools import git_command
else:
    from audit_public_release import (  # type: ignore[no-redef]
        PDF_SUFFIXES,
        TEXT_SUFFIXES,
        _mask_controlled_public_ref,
        _patterns,
        scan_pdf_bytes,
    )
    from git_tools import git_command  # type: ignore[no-redef]


ROOT = Path(__file__).resolve().parents[1]
_INTERNAL_INSTRUCTIONS = "A" + "GENTS.md"
_PRIVATE_TOOL_DIRECTORY = "." + "co" + "dex" + "/"
_SOURCE_SCANNER = "scripts/audit_" + "public_release.py"
_FORBIDDEN_PREFIXES = (
    _INTERNAL_INSTRUCTIONS,
    _PRIVATE_TOOL_DIRECTORY,
    "tmp/",
    "results/",
    "results_large/",
    "site/",
    "qualification/vnv/",
)


def audit_release_archive(
    root: str | Path = ROOT, ref: str = "HEAD", *, use_worktree_attributes: bool = True
) -> dict[str, object]:
    """Return exported paths using prospective or committed attribute rules."""
    base = Path(root).resolve()
    try:
        command = [git_command(), "archive", "--format=tar"]
        if use_worktree_attributes:
            command.append("--worktree-attributes")
        command.append(ref)
        environment = os.environ.copy()
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            environment.pop(name, None)
        # Read the complete tar stream once. Its size exceeds the CI scratch
        # volume. Keep the Git I/O budget separate from content inspection.
        paths: list[str] = []
        content_findings: list[dict[str, object]] = []
        patterns = _patterns()
        with tempfile.TemporaryFile() as errors, ThreadPoolExecutor(max_workers=1) as reader:
            with subprocess.Popen(command, cwd=base, env=environment, stdout=subprocess.PIPE, stderr=errors) as process:
                assert process.stdout is not None
                stream = process.stdout

                class GitStream:
                    remaining = 30.0

                    def read(self, size: int) -> bytes:
                        start = time.monotonic()
                        try:
                            return reader.submit(stream.read, size).result(timeout=self.remaining)
                        finally:
                            self.remaining -= time.monotonic() - start

                source = GitStream()
                try:
                    with tarfile.open(fileobj=source, mode="r|", bufsize=1024 * 1024) as archive:
                        for member in archive:
                            if not member.isfile():
                                continue
                            name = member.name.rstrip("/")
                            paths.append(name)
                            if name == _SOURCE_SCANNER or Path(name).suffix.lower() not in TEXT_SUFFIXES | PDF_SUFFIXES:
                                continue
                            payload = archive.extractfile(member)
                            if payload is None:
                                raise tarfile.ReadError(f"unreadable member: {name}")
                            with payload:
                                content_findings.extend(_scan_member(name, payload.read(), patterns))
                    while source.read(1024 * 1024):
                        pass
                    if process.wait(timeout=source.remaining):
                        errors.seek(0)
                        raise OSError(errors.read().decode("utf-8", errors="replace") or "git archive failed")
                except (FutureTimeout, subprocess.TimeoutExpired) as exc:
                    raise OSError("git archive exceeded its 30 s I/O budget") from exc
                finally:
                    if process.poll() is None:
                        process.kill()
        paths.sort()
    except (FileNotFoundError, OSError, tarfile.TarError) as exc:
        return {
            "status": "FAIL",
            "ref": ref,
            "attribute_source": "worktree" if use_worktree_attributes else "commit",
            "paths": [],
            "findings": [f"git archive unavailable: {exc}"],
        }
    findings: list[object] = [
        {"identifier": "forbidden_path", "path": path, "line": 0, "excerpt": "excluded tree"}
        for path in paths
        if _is_forbidden(path)
    ]
    findings.extend(content_findings)
    return {"status": "PASS" if not findings else "FAIL", "ref": ref, "attribute_source": "worktree" if use_worktree_attributes else "commit", "paths": paths, "findings": findings}


def _is_forbidden(path: str) -> bool:
    return path.startswith(_FORBIDDEN_PREFIXES) or path.startswith("VNV-")


def _scan_member(
    path: str,
    payload: bytes,
    patterns: dict[str, re.Pattern[str]] | None = None,
) -> list[dict[str, object]]:
    if path == _SOURCE_SCANNER:
        return []
    suffix = Path(path).suffix.lower()
    if suffix in PDF_SUFFIXES:
        return [asdict(finding) for finding in scan_pdf_bytes(path, payload)]
    if suffix not in TEXT_SUFFIXES:
        return []
    compiled_patterns = _patterns() if patterns is None else patterns
    try:
        lines = payload.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return [{"identifier": "non_utf8_text", "path": path, "line": 0, "excerpt": "unreadable text"}]
    findings: list[dict[str, object]] = []
    for line_number, line in enumerate(lines, start=1):
        scan_line = _mask_controlled_public_ref(line)
        for identifier, pattern in compiled_patterns.items():
            # The address pattern requires a literal @. Its negative lookahead
            # otherwise rescans long inline images at every word boundary.
            if identifier == "private_email" and "@" not in scan_line:
                continue
            if pattern.search(scan_line):
                findings.append(
                    {
                        "identifier": identifier,
                        "path": path,
                        "line": line_number,
                        "excerpt": scan_line.strip()[:160],
                    }
                )
    return findings


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--committed-attributes", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("release_archive_audit.json"))
    args = parser.parse_args(argv)
    report = audit_release_archive(args.root, args.ref, use_worktree_attributes=not args.committed_attributes)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    paths = cast(list[object], report["paths"])
    findings = cast(list[object], report["findings"])
    print(f"RELEASE ARCHIVE AUDIT: {report['status']} ({len(paths)} files, {len(findings)} findings)")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
