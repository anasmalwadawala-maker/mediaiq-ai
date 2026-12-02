from website_research import extract_page_research
import pytest


def test_extracts_title_description_headings_and_paragraphs():
    html = """<html><head><title>Research Example</title>
    <meta name="description" content="A useful page description"></head>
    <body><nav>Ignore navigation text</nav><h1>Main finding</h1>
    <p>This is a sufficiently long paragraph with a useful claim for research.</p>
    <script>secret = 'do not extract';</script></body></html>"""
    result = extract_page_research(html, "https://example.com/article")
    assert result["title"] == "Research Example"
    assert result["description"] == "A useful page description"
    assert result["headings"] == [{"level": "h1", "text": "Main finding"}]
    assert "useful claim" in result["key_content"][0]
    assert "secret" not in str(result)


def test_empty_html_is_rejected():
    with pytest.raises(ValueError):
        extract_page_research("  ")


def test_untrusted_markup_is_not_returned_as_html():
    html = "<title>Safe</title><p>Text &amp; details are extracted as text only.</p>"
    result = extract_page_research(html)
    assert "<p>" not in str(result)
    assert "Text & details" in result["summary"]
