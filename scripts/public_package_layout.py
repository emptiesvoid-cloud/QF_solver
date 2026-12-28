"""Reconcile declared setuptools data-file destinations with archive members."""

from __future__ import annotations

from fnmatch import fnmatchcase
from pathlib import PurePosixPath
from typing import Any

if __package__:
    from scripts.plan_public_package import _relative_path
else:
    from plan_public_package import _relative_path  # type: ignore[no-redef]


def data_file_layout(selected: dict[str, bytes], project: dict[str, Any]) -> dict[str, str]:
    """Map wheel data paths to selected source paths using the build declarations.

    Setuptools places each matched source basename beneath its declared target.
    Only non-recursive, component-wise patterns are supported. Reject ambiguous
    declarations and missing inputs instead of guessing the archive layout.
    """
    result: dict[str, str] = {}
    folded: set[str] = set()
    seen_sources: set[str] = set()
    data_files = project.get("tool", {}).get("setuptools", {}).get("data-files", {})
    for destination, patterns in sorted(data_files.items()):
        _relative_path(destination)
        if not isinstance(patterns, list) or not patterns:
            raise ValueError(f"Invalid data-files declaration: {destination}")
        for pattern in patterns:
            _relative_path(pattern)
            parts = pattern.split("/")
            if "**" in parts:
                raise ValueError("Recursive data-files patterns are unsupported.")
            matches = sorted(
                name for name in selected
                if len(name.split("/")) == len(parts)
                and all(fnmatchcase(part, glob) for part, glob in zip(name.split("/"), parts))
            )
            if not matches:
                raise ValueError(f"Missing selected data-files input: {pattern}")
            for name in matches:
                target = f"{destination}/{PurePosixPath(name).name}"
                _relative_path(target)
                if target.casefold() in folded or name in seen_sources:
                    raise ValueError(f"Duplicate data-files source or destination: {name} -> {target}")
                folded.add(target.casefold())
                seen_sources.add(name)
                result[target] = name
    return result
