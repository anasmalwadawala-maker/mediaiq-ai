"""Deterministic extraction helpers for untrusted website HTML.

This module deliberately does not perform network requests. URL fetching must
use a separately reviewed SSRF-conscious transport before this parser is exposed.
"""
from html import unescape
from html.parser import HTMLParser
import re
from urllib.parse import urljoin


_SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "form", "nav", "footer"}
_DATE_KEYS = {
    "article:published_time": "published_date",
    "datepublished": "published_date",
    "publishdate": "published_date",
    "date": "published_date",
    "article:modified_time": "updated_date",
    "datemodified": "updated_date",
    "last-modified": "updated_date",
    "modified": "updated_date",
}


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", unescape(value)).strip()


class _PageParser(HTMLParser):
    """Tolerant text and basic metadata extractor."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.description = ""
        self.og_title = ""
        self.og_description = ""
        self.canonical_url = ""
        self.published_date = ""
        self.updated_date = ""
        self.author = ""
        self.publisher = ""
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

        if tag == "meta":
            key = (attrs.get("property") or attrs.get("name") or attrs.get("itemprop") or "").lower()
            content = _clean(attrs.get("content", ""))
            if key == "description" and content and not self.description:
                self.description = content[:500]
            elif key == "og:title" and content and not self.og_title:
                self.og_title = content[:300]
            elif key == "og:description" and content and not self.og_description:
                self.og_description = content[:500]
            elif key in _DATE_KEYS and content:
                field = _DATE_KEYS[key]
                if not getattr(self, field):
                    setattr(self, field, content[:100])
            elif key in {"author", "article:author"} and content and not self.author:
                self.author = content[:200]
            elif key in {"og:site_name", "publisher"} and content and not self.publisher:
                self.publisher = content[:200]
        elif tag == "link":
            rel = {part.lower() for part in (attrs.get("rel") or "").split()}
            href = (attrs.get("href") or "").strip()
            if "canonical" in rel and href and not self.canonical_url:
                self.canonical_url = href[:2048]
        elif tag == "time":
            value = (attrs.get("datetime") or "").strip()
            if value and not self.published_date:
                self.published_date = value[:100]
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
    canonical = urljoin(source_url, parser.canonical_url) if parser.canonical_url and source_url else parser.canonical_url
    claim_candidates = sentences[:5]
    numeric_mentions = list(dict.fromkeys(
        re.findall(r"(?<!\w)(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?(?!\w)", text)
    ))[:20]
    numeric_contexts = []
    for sentence in sentences:
        mentions = list(dict.fromkeys(
            re.findall(r"(?<!\w)(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?(?!\w)", sentence)
        ))
        if mentions:
            numeric_contexts.append({"sentence": sentence[:500], "mentions": mentions})
        if len(numeric_contexts) >= 20:
            break
    reporting_periods = list(dict.fromkeys(
        match.group(0).strip()
        for match in re.finditer(
            r"\b(?:FY\s*\d{4}\s*[-/]\s*\d{2,4}|Q[1-4]\s*(?:FY\s*)?\d{4}|(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}|(?:19|20)\d{2})\b",
            text,
            flags=re.IGNORECASE,
        )
    ))[:20]
    attribution_signals = [
        {"signal": "author_attribution", "present": bool(parser.author), "value": parser.author,
         "meaning": "The page exposes an author label; identity and expertise are not verified."},
        {"signal": "publisher_identity", "present": bool(parser.publisher), "value": parser.publisher,
         "meaning": "The page exposes a publisher/site label; ownership and reputation are not verified."},
        {"signal": "publication_date", "present": bool(parser.published_date), "value": parser.published_date,
         "meaning": "A publication date is exposed; its accuracy is not verified."},
        {"signal": "updated_date", "present": bool(parser.updated_date), "value": parser.updated_date,
         "meaning": "An update date is exposed; the extent of the update is not verified."},
        {"signal": "canonical_url", "present": bool(canonical), "value": canonical,
         "meaning": "A canonical URL is exposed; it does not prove source authenticity."},
    ]
    return {
        "source_url": source_url,
        "canonical_url": canonical,
        "title": (parser.title_parts[0] if parser.title_parts else parser.og_title)[:300],
        "description": (parser.description or parser.og_description)[:500],
        "published_date": parser.published_date,
        "updated_date": parser.updated_date,
        "author": parser.author,
        "publisher": parser.publisher,
        "attribution_signals": attribution_signals,
        "reporting_periods": reporting_periods,
        "evidence_context": {
            "available_signals": [item["signal"] for item in attribution_signals if item["present"]],
            "missing_signals": [item["signal"] for item in attribution_signals if not item["present"]],
            "note": "These are visible page metadata signals only. They do not measure accuracy, editorial independence or source credibility.",
        },
        "headings": headings,
        "paragraph_count": len(paragraphs),
        "key_content": paragraphs[:12],
        "summary": " ".join(sentences[:3])[:1200],
        "claim_candidates": claim_candidates,
        "numeric_mentions": numeric_mentions,
        "numeric_contexts": numeric_contexts,
        "limitations": [
            "This is page-content extraction, not independent fact verification.",
            "Dynamic content, images, embedded documents and login-only content may be missing.",
            "Dates and canonical URLs are publisher-provided metadata and have not been independently verified.",
            "Page text may be incomplete, promotional or biased; verify important claims with independent sources.",
        ],
    }


def compare_source_briefs(briefs: list[dict]) -> list[dict]:
    """Compare extracted sentence wording across pages; never assert truth."""
    def tokens(value):
        return {
            token.lower() for token in re.findall(r"[A-Za-z0-9]{3,}", value)
            if token.lower() not in {"the", "and", "for", "that", "with", "from", "this", "was", "are"}
        }

    comparisons = []
    for index, brief in enumerate(briefs):
        for claim in brief.get("claim_candidates", []):
            claim_tokens = tokens(claim)
            if not claim_tokens:
                continue
            matches = []
            for other_index, other in enumerate(briefs):
                if other_index == index:
                    continue
                candidates = other.get("claim_candidates", []) + other.get("key_content", [])
                best = None
                for excerpt in candidates:
                    excerpt_tokens = tokens(excerpt)
                    if not excerpt_tokens:
                        continue
                    score = len(claim_tokens & excerpt_tokens) / len(claim_tokens | excerpt_tokens)
                    if best is None or score > best["word_overlap"]:
                        best = {
                            "source_url": other.get("source_url", ""),
                            "excerpt": excerpt[:500],
                            "word_overlap": round(score, 3),
                        }
                if best and best["word_overlap"] >= 0.2:
                    matches.append(best)
            comparisons.append({
                "claim": claim[:500],
                "claim_source_url": brief.get("source_url", ""),
                "textual_matches": matches,
                "interpretation": "Text overlap only; this does not establish factual corroboration.",
            })
    return comparisons



def detect_source_overlap(briefs: list[dict]) -> list[dict]:
    """Flag same canonical URLs or paragraph-level near-duplicate text.

    Overlap is a review signal only; it cannot identify copying, ownership,
    editorial independence, or which page is original.
    """
    from urllib.parse import urlsplit, urlunsplit

    def normalize_url(value):
        if not value:
            return ""
        parts = urlsplit(value.strip())
        if not parts.scheme or not parts.netloc:
            return value.strip().rstrip("/")
        return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/") or "/", parts.query, ""))

    def content_tokens(value):
        return set(re.findall(r"[a-z0-9]{3,}", value.lower()))

    results = []
    for i, left in enumerate(briefs):
        for right in briefs[i + 1:]:
            left_url = normalize_url(left.get("canonical_url") or left.get("source_url", ""))
            right_url = normalize_url(right.get("canonical_url") or right.get("source_url", ""))
            same_canonical = bool(left_url and left_url == right_url)
            overlap = 0.0
            for left_text in left.get("key_content", []):
                a = content_tokens(left_text)
                if not a:
                    continue
                for right_text in right.get("key_content", []):
                    b = content_tokens(right_text)
                    if b:
                        overlap = max(overlap, len(a & b) / len(a | b))
            if same_canonical or overlap >= 0.9:
                results.append({
                    "source_a": left.get("source_url", ""),
                    "source_b": right.get("source_url", ""),
                    "same_canonical_url": same_canonical,
                    "text_overlap": round(overlap, 3),
                    "status": "same_canonical_url" if same_canonical else "near_duplicate_extracted_text",
                    "interpretation": (
                        "Pages expose the same canonical URL; this does not establish which page is authoritative."
                        if same_canonical else
                        "Extracted wording is highly similar; this does not establish copying, ownership or source independence."
                    ),
                })
    return results
