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


def test_extracts_canonical_url_and_publisher_dates():
    html = """<html><head>
    <link rel="canonical" href="/news/story">
    <meta property="article:published_time" content="2026-11-30T09:00:00Z">
    <meta property="article:modified_time" content="2026-12-01T10:30:00Z">
    </head><body><p>Article body contains enough words to be included in the extracted page content.</p></body></html>"""
    result = extract_page_research(html, "https://publisher.example/articles/123")
    assert result["canonical_url"] == "https://publisher.example/news/story"
    assert result["published_date"] == "2026-11-30T09:00:00Z"
    assert result["updated_date"] == "2026-12-01T10:30:00Z"


def test_extracts_time_datetime_as_published_date():
    result = extract_page_research(
        '<time datetime="2026-12-01">December 1</time><p>Enough article words are here to preserve this paragraph.</p>',
        "https://example.com/"
    )
    assert result["published_date"] == "2026-12-01"


def test_missing_canonical_and_dates_are_empty():
    result = extract_page_research("<title>Page</title>")
    assert result["canonical_url"] == ""
    assert result["published_date"] == ""
    assert result["updated_date"] == ""


def test_uses_open_graph_metadata_when_standard_metadata_is_missing():
    html = """<html><head>
    <meta property="og:title" content="Open Graph headline">
    <meta property="og:description" content="Open Graph description for this page">
    </head><body></body></html>"""
    result = extract_page_research(html, "https://example.com/story")
    assert result["title"] == "Open Graph headline"
    assert result["description"] == "Open Graph description for this page"


def test_standard_title_and_description_take_precedence_over_open_graph():
    html = """<html><head><title>HTML title</title>
    <meta name="description" content="Standard description">
    <meta property="og:title" content="Social title">
    <meta property="og:description" content="Social description">
    </head></html>"""
    result = extract_page_research(html)
    assert result["title"] == "HTML title"
    assert result["description"] == "Standard description"


def test_extracts_candidate_claims_and_numeric_mentions_without_verifying_them():
    html = """<p>The report says revenue increased by 24% during the year.
    It also describes a total of 1,250 participating businesses.
    The page says the programme began in 2024.</p>"""
    result = extract_page_research(html, "https://publisher.example/report")
    assert len(result["claim_candidates"]) >= 1
    assert any("24%" in claim for claim in result["claim_candidates"])
    assert "24%" in result["numeric_mentions"]
    assert "1,250" in result["numeric_mentions"]
    assert any("not independent fact verification" in item for item in result["limitations"])


def test_claim_candidates_are_bounded_and_numeric_mentions_are_deduplicated():
    html = "".join(
        f"<p>Statement number {i} reports a measurable result of {i * 10} units for this study.</p>"
        for i in range(1, 10)
    )
    result = extract_page_research(html)
    assert len(result["claim_candidates"]) <= 5
    assert len(result["numeric_mentions"]) == len(set(result["numeric_mentions"]))


def test_compares_overlapping_source_text_without_claiming_verification():
    from website_research import compare_source_briefs
    briefs = [
        {
            "source_url": "https://alpha.example/report",
            "claim_candidates": ["The city programme created 120 new jobs during 2025."],
            "key_content": [],
        },
        {
            "source_url": "https://beta.example/news",
            "claim_candidates": ["The city programme created 120 new jobs during 2025."],
            "key_content": [],
        },
    ]
    result = compare_source_briefs(briefs)
    assert len(result) == 2
    assert result[0]["textual_matches"][0]["source_url"] == "https://beta.example/news"
    assert "does not establish factual corroboration" in result[0]["interpretation"]


def test_unrelated_sources_do_not_create_textual_matches():
    from website_research import compare_source_briefs
    briefs = [
        {"source_url": "https://alpha.example", "claim_candidates": ["The city programme created many new jobs."], "key_content": []},
        {"source_url": "https://beta.example", "claim_candidates": ["Ocean temperatures changed near the northern coastline."], "key_content": []},
    ]
    result = compare_source_briefs(briefs)
    assert all(item["textual_matches"] == [] for item in result)


def test_extracts_source_attribution_signals_without_scoring_reliability():
    html = """<head>
    <meta name="author" content="Jane Reporter">
    <meta property="og:site_name" content="Example News">
    <meta property="article:published_time" content="2026-11-30">
    <meta property="article:modified_time" content="2026-12-01">
    <link rel="canonical" href="https://example.com/original">
    </head><body><p>The article contains enough readable text to retain in this source research report.</p></body>"""
    result = extract_page_research(html, "https://example.com/story")
    assert result["author"] == "Jane Reporter"
    assert result["publisher"] == "Example News"
    assert all(item["present"] for item in result["attribution_signals"])
    assert "reliability_score" not in result
    assert any("not verified" in item["meaning"] for item in result["attribution_signals"])


def test_missing_source_attribution_is_reported_as_missing_not_unreliable():
    result = extract_page_research(
        "<p>This page has enough ordinary text to appear in extracted content.</p>",
        "https://example.org/article"
    )
    signals = {item["signal"]: item for item in result["attribution_signals"]}
    assert signals["author_attribution"]["present"] is False
    assert signals["publisher_identity"]["present"] is False
    assert signals["publication_date"]["present"] is False


def test_numeric_mentions_include_the_sentence_context_not_a_truth_judgment():
    result = extract_page_research(
        "<p>The company reported revenue of 1,250 units in 2025. "
        "The survey included 42 participating businesses.</p>",
        "https://example.com/report"
    )
    assert "1,250" in result["numeric_mentions"]
    assert "42" in result["numeric_mentions"]
    assert any("revenue of 1,250 units" in item["sentence"] for item in result["numeric_contexts"])
    assert any("42 participating businesses" in item["sentence"] for item in result["numeric_contexts"])



def test_extracts_reporting_periods_without_treating_them_as_verified_dates():
    html = """<p>The FY 2024-25 report covers revenue for Q1 2025.
    A separate update was published in December 2025.</p>"""
    result = extract_page_research(html, "https://example.com/report")
    assert "FY 2024-25" in result["reporting_periods"]
    assert "Q1 2025" in result["reporting_periods"]
    assert "December 2025" in result["reporting_periods"]
    assert result["evidence_context"]["note"].startswith("These are visible page metadata signals only")


def test_evidence_context_lists_present_and_missing_signals_without_score():
    html = """<head><meta name="author" content="A Reporter"></head>
    <body><p>This paragraph has enough words to be included in the page extraction.</p></body>"""
    result = extract_page_research(html, "https://example.com/article")
    assert "author_attribution" in result["evidence_context"]["available_signals"]
    assert "publisher_identity" in result["evidence_context"]["missing_signals"]
    assert "reliability_score" not in result



def test_detects_same_canonical_url_without_claiming_authority():
    from website_research import detect_source_overlap
    result = detect_source_overlap([
        {"source_url": "https://a.example/story?utm_source=x", "canonical_url": "https://publisher.example/original", "key_content": []},
        {"source_url": "https://b.example/copy", "canonical_url": "https://publisher.example/original", "key_content": []},
    ])
    assert len(result) == 1
    assert result[0]["status"] == "same_canonical_url"
    assert "does not establish which page is authoritative" in result[0]["interpretation"]


def test_detects_near_duplicate_text_but_does_not_claim_copying():
    from website_research import detect_source_overlap
    content = [
        "The regional development programme created thousands of new employment opportunities across the district.",
        "Officials published detailed findings about the programme and its measured outcomes.",
    ]
    result = detect_source_overlap([
        {"source_url": "https://a.example/report", "canonical_url": "", "key_content": content},
        {"source_url": "https://b.example/news", "canonical_url": "", "key_content": content},
    ])
    assert len(result) == 1
    assert result[0]["status"] == "near_duplicate_extracted_text"
    assert "does not establish copying" in result[0]["interpretation"]


def test_different_source_content_does_not_flag_duplicate_overlap():
    from website_research import detect_source_overlap
    result = detect_source_overlap([
        {"source_url": "https://a.example", "canonical_url": "", "key_content": ["Marine ecosystems support coastal biodiversity and fisheries."]},
        {"source_url": "https://b.example", "canonical_url": "", "key_content": ["New software tools improve accounting workflows for small firms."]},
    ])
    assert result == []
