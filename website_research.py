"""Deterministic extraction helpers for untrusted website HTML.

This module deliberately does not perform network requests. URL fetching must
use a separately reviewed SSRF-safe transport before this parser is exposed.
"""
from html import unescape
from html.parser import HTMLParser
import re


_SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "form", "nav", "footer"}


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", unescape(value)).strip()


class _PageParser(HTMLParser):
    """Small, tolerant text extractor; nested inline/block tags don't reset text."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.description = ""
        self.headings = []
        self.paragraphs = []
        self._skip_stack = []
        self._title_active = False
        self._title_buffer = []
        self._heading = None
        self._paragraph = None

    def _append_text(self, data):
        if self._skip_stack:
            return
        if self._title_active:
            self._title_buffer.append(data)
        if self._heading is not None:
            self._heading["parts"].append(data)
        if self._paragraph is not None:
            self._paragraph["parts"].append(data)

    def _finish_heading(self):
        if self._heading is not None:
            value = _clean(" ".join(self._heading["parts"]))
            if value:
                self.headings.append({"level": self._heading["level"], "text": value})
            self._heading = None

    def _finish_paragraph(self):
        if self._paragraph is not None:
            value = _clean(" ".join(self._paragraph["parts"]))
            if len(value) > 25:
                self.paragraphs.append(value)
            self._paragraph = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self._skip_stack:
            if tag in _SKIP_TAGS:
                self._skip_stack.append(tag)
            return
        if tag in _SKIP_TAGS:
            self._skip_stack.append(tag)
            return

        if tag == "meta" and attrs.get("name", "").lower() == "description":
            self.description = attrs.get("content", "").strip()[:500]
        elif tag == "title":
            self._title_active = True
            self._title_buffer = []
        elif re.fullmatch(r"h[1-6]", tag):
            self._finish_heading()
            self._heading = {"level": tag, "parts": []}
        elif tag == "p":
            self._finish_paragraph()
            self._paragraph = {"parts": []}

    def handle_endtag(self, tag):
        if self._skip_stack:
            if tag in self._skip_stack:
                index = len(self._skip_stack) - 1 - self._skip_stack[::-1].index(tag)
                del self._skip_stack[index:]
            return
        if tag == "title" and self._title_active:
            value = _clean(" ".join(self._title_buffer))
            if value:
                self.title_parts.append(value)
            self._title_active = False
            self._title_buffer = []
        elif self._heading is not None and tag == self._heading["level"]:
            self._finish_heading()
        elif tag == "p":
            self._finish_paragraph()

    def handle_data(self, data):
        self._append_text(data)

    def close(self):
        super().close()
        self._finish_heading()
        self._finish_paragraph()
        if self._title_active:
            value = _clean(" ".join(self._title_buffer))
            if value:
                self.title_parts.append(value)
            self._title_active = False


def extract_page_research(html: str, source_url: str = "") -> dict:
    """Extract a compact, deterministic research brief from supplied HTML."""
    if not isinstance(html, str) or not html.strip():
        raise ValueError("HTML content is empty.")
    parser = _PageParser()
    parser.feed(html[:2_000_000])
    parser.close()
    paragraphs = list(dict.fromkeys(parser.paragraphs))[:30]
    headings = parser.headings[:40]
    text = " ".join(paragraphs)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    return {
        "source_url": source_url,
        "title": (parser.title_parts[0] if parser.title_parts else "")[:300],
        "description": parser.description,
        "headings": headings,
        "paragraph_count": len(paragraphs),
        "key_content": paragraphs[:12],
        "summary": " ".join(sentences[:3])[:1200],
        "limitations": [
            "This is page-content extraction, not independent fact verification.",
            "Dynamic content, images, embedded documents and login-only content may be missing.",
            "Page text may be incomplete, promotional or biased; verify important claims with independent sources.",
        ],
    }
