"""Deterministic extraction helpers for untrusted website HTML.

This module deliberately does not perform network requests. URL fetching must
use a separately reviewed SSRF-safe transport before this parser is exposed.
"""
from html.parser import HTMLParser
from html import unescape
import re


_SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "form", "nav", "footer"}
_BLOCK_TAGS = {"p", "div", "section", "article", "main", "h1", "h2", "h3", "h4", "li", "br"}


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.description = ""
        self.headings = []
        self.paragraphs = []
        self._skip = 0
        self._capture_title = False
        self._heading_level = None
        self._buffer = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in _SKIP_TAGS:
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "meta" and attrs.get("name", "").lower() == "description":
            self.description = attrs.get("content", "").strip()[:500]
        elif tag == "title":
            self._capture_title = True
            self._buffer = []
        elif re.fullmatch(r"h[1-6]", tag):
            self._heading_level = tag
            self._buffer = []
        elif tag in _BLOCK_TAGS:
            self._buffer = []

    def handle_endtag(self, tag):
        if tag in _SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if tag == "title" and self._capture_title:
            value = self._clean(" ".join(self._buffer))
            if value:
                self.title_parts.append(value)
            self._capture_title = False
            self._buffer = []
        elif self._heading_level == tag:
            value = self._clean(" ".join(self._buffer))
            if value:
                self.headings.append({"level": tag, "text": value})
            self._heading_level = None
            self._buffer = []
        elif tag in _BLOCK_TAGS:
            value = self._clean(" ".join(self._buffer))
            if tag == "p" and value and len(value) > 25:
                self.paragraphs.append(value)
            self._buffer = []

    def handle_data(self, data):
        if self._skip:
            return
        if self._capture_title or self._heading_level or self._buffer is not None:
            self._buffer.append(data)

    @staticmethod
    def _clean(value):
        return re.sub(r"\\s+", " ", unescape(value)).strip()


def extract_page_research(html: str, source_url: str = "") -> dict:
    """Extract a compact, deterministic research brief from supplied HTML."""
    if not isinstance(html, str) or not html.strip():
        raise ValueError("HTML content is empty.")
    parser = _PageParser()
    parser.feed(html[:2_000_000])
    title = parser.title_parts[0] if parser.title_parts else ""
    paragraphs = list(dict.fromkeys(parser.paragraphs))[:30]
    headings = parser.headings[:40]
    text = " ".join(paragraphs)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\\s+", text) if s.strip()]
    summary = " ".join(sentences[:3])[:1200]
    return {
        "source_url": source_url,
        "title": title[:300],
        "description": parser.description,
        "headings": headings,
        "paragraph_count": len(paragraphs),
        "key_content": paragraphs[:12],
        "summary": summary,
        "limitations": [
            "This is page-content extraction, not independent fact verification.",
            "Dynamic content, images, embedded documents and login-only content may be missing.",
            "Page text may be incomplete, promotional or biased; verify important claims with independent sources."
        ],
    }
