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



def test_indian_grouping_and_rupee_symbol_are_parsed():
    result = compare_numeric_evidence([
        brief("https://a.example", "The revenue was ₹1,20,000 in 2025."),
        brief("https://b.example", "The revenue was ₹1,50,000 in 2025."),
    ])
    assert result[0]["status"] == "potential_numeric_discrepancy"
    assert result[0]["unit"] == "inr"


def test_lakh_scale_and_currency_are_kept_in_unit():
    result = compare_numeric_evidence([
        brief("https://a.example", "The revenue was 1.2 lakh rupees in 2025."),
        brief("https://b.example", "The revenue was 1.5 lakh rupees in 2025."),
    ])
    assert result[0]["status"] == "potential_numeric_discrepancy"
    assert result[0]["unit"] == "lakh rupees"


def test_multiple_figures_in_sentence_are_extracted():
    result = compare_numeric_evidence([
        brief("https://a.example", "Revenue was 120 million USD and 130 million USD in 2025."),
        brief("https://b.example", "Revenue was 120 million USD and 140 million USD in 2025."),
    ])
    assert len(result) == 4


def test_multiple_metrics_in_one_sentence_are_marked_ambiguous():
    result = compare_numeric_evidence([
        brief("https://a.example", "Revenue was 120 million USD and profit was 30 million USD in 2025."),
        brief("https://b.example", "Revenue was 150 million USD and profit was 40 million USD in 2025."),
    ])
    assert all(item["status"] == "not_directly_comparable" for item in result)


def test_currency_symbol_differences_are_not_comparable():
    result = compare_numeric_evidence([
        brief("https://a.example", "Revenue was $120 million in 2025."),
        brief("https://b.example", "Revenue was ₹120 million in 2025."),
    ])
    assert result[0]["status"] == "not_directly_comparable"



def test_fiscal_year_and_calendar_year_are_not_treated_as_same_period():
    result = compare_numeric_evidence([
        brief("https://a.example", "The revenue was 120 million USD in FY 2024-25."),
        brief("https://b.example", "The revenue was 150 million USD in 2024."),
    ])
    assert result
    assert all(item["status"] == "not_directly_comparable" for item in result)


def test_different_quarters_are_not_compared_as_same_year():
    result = compare_numeric_evidence([
        brief("https://a.example", "The revenue was 120 million USD in Q1 2025."),
        brief("https://b.example", "The revenue was 150 million USD in Q2 2025."),
    ])
    assert result
    assert all(item["status"] == "not_directly_comparable" for item in result)


def test_same_explicit_quarter_can_be_compared():
    result = compare_numeric_evidence([
        brief("https://a.example", "The revenue was 120 million USD in Q1 2025."),
        brief("https://b.example", "The revenue was 150 million USD in Q1 2025."),
    ])
    assert result
    assert all(item["status"] == "potential_numeric_discrepancy" for item in result)
    assert all(item["reporting_period"] == "Q1 2025" for item in result)


def test_different_months_are_not_compared_as_same_calendar_year():
    result = compare_numeric_evidence([
        brief("https://a.example", "The revenue was 120 million USD in January 2025."),
        brief("https://b.example", "The revenue was 150 million USD in February 2025."),
    ])
    assert result
    assert all(item["status"] == "not_directly_comparable" for item in result)
