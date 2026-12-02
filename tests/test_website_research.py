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


def test_nested_elements_do_not_overwrite_paragraph_text():
    html = """<p>Intro <strong>bold text</strong> and
    <span>nested content</span> remains in one paragraph with enough words.</p>"""
    result = extract_page_research(html)
    assert len(result["key_content"]) == 1
    assert "Intro bold text and nested content remains" in result["key_content"][0]


def test_whitespace_is_normalized_and_sentences_split():
    html = "<p>First sentence has enough words to be retained.   Second sentence also has enough words to be retained.</p>"
    result = extract_page_research(html)
    assert "  " not in result["key_content"][0]
    assert result["summary"].count(".") == 2


def test_skipped_nested_content_is_excluded():
    html = """<p>Visible text before a hidden section that should remain readable.</p>
    <script><script>secret nested text</script>still secret</script>
    <p>Visible text after hidden content that should also remain readable.</p>"""
    result = extract_page_research(html)
    assert "secret" not in str(result)
    assert len(result["key_content"]) == 2


def test_malformed_unclosed_paragraph_is_flushed():
    result = extract_page_research("<p>An unclosed paragraph still contains enough readable words.")
    assert len(result["key_content"]) == 1
