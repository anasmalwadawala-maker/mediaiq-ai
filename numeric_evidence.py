"""Conservative comparison of numeric evidence extracted from public pages.

Only matching metric, unit and stated year can trigger a discrepancy flag.
Ambiguous sentences are retained as non-comparable; no truth judgement is made.
"""
import re

_NUMBER = re.compile(r"(?<![\w])(?:[$€£₹]\s*)?(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?\s*%?(?![\w])")
_METRICS = (
    "revenue", "profit", "loss", "sales", "population", "jobs", "employees",
    "users", "customers", "participants", "businesses", "deaths", "cases",
    "exports", "imports", "growth", "unemployment", "inflation",
)
_CURRENCIES = ("usd", "inr", "rupees", "dollars", "euros", "gbp")
_SCALES = ("million", "billion", "thousand", "crore", "lakh")
_COUNTS = ("people", "persons", "jobs", "employees", "businesses", "companies", "users", "customers", "participants")
_SYMBOLS = {"$": "usd", "₹": "inr", "€": "euros", "£": "gbp"}


def _reporting_period(sentence):
    """Return the most specific explicit period stated in one sentence."""
    patterns = [
        (r"\bFY\s*(\d{4})\s*[-/]\s*(\d{2,4})\b", "fiscal_year"),
        (r"\b(Q[1-4])\s*(?:FY\s*)?(\d{4})\b", "quarter"),
        (r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\b", "month"),
        (r"\b((?:19|20)\d{2})\b", "calendar_year"),
    ]
    for pattern, kind in patterns:
        match = re.search(pattern, sentence, flags=re.IGNORECASE)
        if match:
            if kind == "fiscal_year":
                start_year, end_year = match.groups()
                end_year = end_year if len(end_year) == 4 else start_year[:2] + end_year
                return f"FY {start_year}-{end_year}", start_year
            if kind == "quarter":
                return f"{match.group(1).upper()} {match.group(2)}", match.group(2)
            if kind == "month":
                return f"{match.group(1).title()} {match.group(2)}", match.group(2)
            return match.group(1), match.group(1)
    return "", ""

def _contexts(sentence):
    lower = sentence.lower()
    period, year = _reporting_period(sentence)
    metric_names = [m for m in _METRICS if re.search(r"\b" + re.escape(m) + r"\b", lower)]
    metric = metric_names[0] if len(metric_names) == 1 else ""
    period_numbers = set(re.findall(r"\d{1,4}", period))
    matches = list(_NUMBER.finditer(sentence))
    output = []
    for match in matches:
        raw = match.group(0).strip()
        symbol = raw[0] if raw and raw[0] in _SYMBOLS else ""
        numeric = re.sub(r"[$€£₹,\s%]", "", raw)
        try:
            value = float(numeric)
        except ValueError:
            continue
        if raw.replace(",", "").replace(".", "") in period_numbers:
            continue
        if raw.endswith("%"):
            unit = "%"
        else:
            start, end = match.span()
            # Restrict unit lookup to a short local window around this number.
            after = lower[end:end + 32]
            before = lower[max(0, start - 12):start]
            currency = _SYMBOLS.get(symbol) or next(
                (u for u in _CURRENCIES if re.search(r"\b" + re.escape(u) + r"\b", after)), ""
            )
            scale = next((u for u in _SCALES if re.search(r"\b" + re.escape(u) + r"\b", after)), "")
            count = next((u for u in _COUNTS if re.search(r"\b" + re.escape(u) + r"\b", after)), "")
            if not currency:
                currency = next((u for u in _CURRENCIES if re.search(r"\b" + re.escape(u) + r"\b", before)), "")
            unit = " ".join(part for part in (scale, currency or count) if part)
        output.append({
            "value": value, "raw_value": raw, "metric": metric,
            "unit": unit, "year": year, "reporting_period": period,
            "context_ambiguous": len(metric_names) > 1,
        })
    return output


def compare_numeric_evidence(briefs):
    """Return attributed numeric observations and conservative discrepancy flags."""
    observations = []
    for brief in briefs:
        source = brief.get("source_url", "")
        for item in brief.get("numeric_contexts", []):
            sentence = item.get("sentence", "")
            for parsed in _contexts(sentence):
                observations.append({
                    "source_url": source, "sentence": sentence[:500], **parsed
                })

    results = []
    for index, left in enumerate(observations):
        for right in observations[index + 1:]:
            if not left["source_url"] or left["source_url"] == right["source_url"]:
                continue
            same_metric = bool(left["metric"]) and left["metric"] == right["metric"]
            same_unit = bool(left["unit"]) and left["unit"] == right["unit"]
            same_period = bool(left["reporting_period"]) and left["reporting_period"] == right["reporting_period"]
            comparable = (
                same_metric and same_unit and same_period
                and not left["context_ambiguous"] and not right["context_ambiguous"]
            )
            different = left["value"] != right["value"]
            results.append({
                "metric": left["metric"] if same_metric else "",
                "unit": left["unit"] if same_unit else "",
                "year": left["year"] if same_period else "",
                "reporting_period": left["reporting_period"] if same_period else "",
                "source_a": {"url": left["source_url"], "value": left["raw_value"], "sentence": left["sentence"]},
                "source_b": {"url": right["source_url"], "value": right["raw_value"], "sentence": right["sentence"]},
                "status": "potential_numeric_discrepancy" if comparable and different else (
                    "same_reported_value" if comparable else "not_directly_comparable"
                ),
                "interpretation": (
                    "Different reported values for a matching metric, unit and year; inspect original evidence. "
                    "This does not establish which value is correct."
                    if comparable and different else
                    "The available context is ambiguous or does not establish a like-for-like comparison."
                    if not comparable else
                    "The sources report the same extracted value for this matching context; this is not independent verification."
                ),
            })
    return results
