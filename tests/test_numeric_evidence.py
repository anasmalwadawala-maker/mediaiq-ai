from numeric_evidence import compare_numeric_evidence


def brief(url, sentence):
    return {"source_url": url, "numeric_contexts": [{"sentence": sentence, "mentions": []}]}


def test_same_metric_unit_and_year_flags_different_values():
    result = compare_numeric_evidence([
        brief("https://a.example", "The report recorded revenue of 120 million USD in 2025."),
        brief("https://b.example", "The report recorded revenue of 150 million USD in 2025."),
    ])
    assert result[0]["status"] == "potential_numeric_discrepancy"
    assert result[0]["source_a"]["url"] == "https://a.example"
    assert "does not establish which value is correct" in result[0]["interpretation"]


def test_same_metric_unit_and_year_reports_same_value():
    result = compare_numeric_evidence([
        brief("https://a.example", "The report recorded revenue of 120 million USD in 2025."),
        brief("https://b.example", "The report recorded revenue of 120 million USD in 2025."),
    ])
    assert result[0]["status"] == "same_reported_value"


def test_unit_mismatch_is_not_comparable():
    result = compare_numeric_evidence([
        brief("https://a.example", "The report recorded revenue of 120 million USD in 2025."),
        brief("https://b.example", "The report recorded revenue of 120 million INR in 2025."),
    ])
    assert result[0]["status"] == "not_directly_comparable"


def test_year_mismatch_is_not_comparable():
    result = compare_numeric_evidence([
        brief("https://a.example", "The report recorded revenue of 120 million USD in 2024."),
        brief("https://b.example", "The report recorded revenue of 150 million USD in 2025."),
    ])
    assert result[0]["status"] == "not_directly_comparable"


def test_missing_metric_or_unit_context_is_not_comparable():
    result = compare_numeric_evidence([
        brief("https://a.example", "The report recorded 120 in 2025."),
        brief("https://b.example", "The report recorded 150 in 2025."),
    ])
    assert result[0]["status"] == "not_directly_comparable"


def test_same_source_is_not_compared_against_itself():
    result = compare_numeric_evidence([
        brief("https://a.example", "The report recorded revenue of 120 million USD in 2025."),
        brief("https://a.example", "The report recorded revenue of 150 million USD in 2025."),
    ])
    assert result == []
