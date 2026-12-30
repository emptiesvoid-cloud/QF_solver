"""Portable locations for source checkouts and installed distributions."""

from __future__ import annotations

import sys
import sysconfig
from pathlib import Path
from typing import Iterable


PACKAGE_ROOT = Path(__file__).resolve().parent
PACKAGE_PARENT = PACKAGE_ROOT.parent


def _root_for_package(package_root: Path, site_roots: Iterable[Path], prefix: Path) -> Path:
    """Bind resources to the imported package, never to an unrelated cwd."""
    package_root = package_root.resolve()
    if any(package_root.is_relative_to(site.resolve()) for site in site_roots):
        return prefix.resolve()
    for candidate in (package_root, *package_root.parents):
        if (candidate / "pyproject.toml").is_file() and (
            (candidate / "src" / "solveur").is_dir() or (candidate / "solveur").is_dir()
        ):
            return candidate
    return prefix.resolve()


def project_root() -> Path:
    """Return the imported package's repository root or installation prefix."""
    sites = (Path(value) for name in ("purelib", "platlib") if (value := sysconfig.get_path(name)))
    return _root_for_package(PACKAGE_ROOT, sites, Path(sys.prefix))


def project_resource_roots() -> tuple[Path, ...]:
    """Bind the search order once for a batch of lookups, never the lookup results."""
    return project_root(), Path(sys.prefix).resolve(), PACKAGE_PARENT


def project_path(relative: str | Path, *, roots: tuple[Path, ...] | None = None) -> Path:
    """Resolve a controlled project resource in source and wheel layouts."""
    value = Path(relative)
    if value.is_absolute():
        return value
    candidates = tuple(root / value for root in (roots or project_resource_roots()))
    return next((candidate for candidate in candidates if candidate.exists()), candidates[0])
