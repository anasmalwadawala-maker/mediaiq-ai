"""One-page live smoke test against the reserved example.com domain.

This is intentionally separate from unit tests. It makes one robots.txt request
and, only if permitted, one HTML request. It never follows redirects or crawls links.
"""
import asyncio
import json
import sys
from pathlib import Path

# Make the repository root importable when this file is run as a script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from website_fetch import fetch_public_html
from website_research import extract_page_research


async def main():
    html, source_url = await fetch_public_html("https://example.com/")
    result = extract_page_research(html, source_url=source_url)
    if not result["title"]:
        raise SystemExit("Smoke test failed: no page title was extracted.")
    print(json.dumps({
        "ok": True,
        "source_url": source_url,
        "title": result["title"],
        "paragraph_count": result["paragraph_count"],
        "robots_checked": True,
        "redirects_followed": False,
        "scope": "one public page only",
    }, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
