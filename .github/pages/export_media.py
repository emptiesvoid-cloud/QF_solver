"""Describe reviewed figures omitted by Git source-archive attributes.

Only the ten explicitly reviewed references in ``export_media.json`` receive
a fallback, and only outside a Git checkout when their figure is missing.
All other links remain subject to the normal documentation checks.
"""

import json
from pathlib import Path


_FALLBACKS = json.loads(Path(__file__).with_name("export_media.json").read_text(encoding="utf-8"))


def on_page_markdown(markdown, *, page, config, files):
    project = Path(config.config_file_path).resolve().parents[2]
    if (project / ".git").exists():
        return markdown
    source = Path(page.file.abs_src_path)
    for row in _FALLBACKS:
        if (row["page"] == page.file.src_uri and row["markdown"] in markdown
                and not (source.parent / row["target"]).is_file()):
            markdown = markdown.replace(row["markdown"], row["fallback"])
    return markdown
