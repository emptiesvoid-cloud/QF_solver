"""Remove links to excluded figures from the public documentation output."""

from html import escape, unescape
from html.parser import HTMLParser
import re
from urllib.parse import unquote, urljoin, urlsplit


# These five generated reports also reference explicitly excluded local figures.
_GENERATED_FIGURES = frozenset({
    "generated/contact_friction/friction_block_comparison.png",
    "generated/contact_friction_structural/friction_structural_convergence.png",
    "generated/contact_structural/contact_structural_convergence.png",
    "generated/contact_structural/contact_structural_deformation.png",
    "generated/tet10_nonlinear_j2/cyclic_response.png",
})


class _Attributes(HTMLParser):
    def __init__(self, tag):
        super().__init__(convert_charrefs=True)
        self.attributes = {}
        self.feed(tag)

    def handle_starttag(self, tag, attrs):
        self.attributes = dict(attrs)

    def handle_startendtag(self, tag, attrs):
        self.attributes = dict(attrs)


def _excluded_asset(url, page_url, excluded):
    parsed = urlsplit(unescape(url))
    if parsed.scheme or parsed.netloc or not parsed.path:
        return False
    resolved = urlsplit(urljoin("https://site.invalid/" + page_url, parsed.path))
    path = unquote(resolved.path).lstrip("/")
    return (path.startswith("assets/") or path in _GENERATED_FIGURES) and excluded(path)


def redact_content(content, page_url, excluded):
    def image(match):
        tag = match.group(0)
        attrs = _Attributes(tag).attributes
        if not _excluded_asset(attrs.get("src") or "", page_url, excluded):
            return tag
        alt = escape(attrs.get("alt") or "Figure", quote=False)
        return f'<span class="withheld-figure">{alt} [figure unavailable in the public edition]</span>'

    def link(match):
        tag, body = match.group(1), match.group(2)
        attrs = _Attributes(tag).attributes
        if not _excluded_asset(attrs.get("href") or "", page_url, excluded):
            return match.group(0)
        return f'<span class="withheld-figure">{body} [resource unavailable in the public edition]</span>'

    content = re.sub(r"<img\b[^>]*>", image, content, flags=re.IGNORECASE)
    return re.sub(r"(<a\b[^>]*>)(.*?)</a>", link, content, flags=re.IGNORECASE | re.DOTALL)


def on_page_content(html, *, page, config, **kwargs):
    return redact_content(html, page.url, config.exclude_docs.match_file)


def on_post_build(*, config):
    # MkDocs copies this historical HTML report as a static file, so it does
    # not pass through on_page_content.
    from pathlib import Path

    relative = 'reference/reports/REVUE_TET4_LINEAIRE.html'
    report = Path(config.site_dir) / relative
    if report.is_file():
        content = report.read_text(encoding='utf-8')
        redacted = redact_content(content, relative, config.exclude_docs.match_file)
        if redacted != content:
            report.write_text(redacted, encoding='utf-8')
