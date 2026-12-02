"""Conservative comparison of numeric evidence extracted from public pages.

Only matching metric, unit and stated year can trigger a discrepancy flag.
This module never determines which source is correct.
"""
import re

_NUMBER = re.compile(r"(?<!\w)(\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?(?!\w)")
_METRICS = (
    "revenue", "profit", "loss", "sales", "population", "jobs", "employees",
    "users", "customers", "participants", "businesses", "deaths", "cases",
    "exports", "imports", "growth", "unemployment", "inflation",
)
_CURRENCIES = ("usd", "inr", "rupees", "dollars", "euros")
_SCALES = ("million", "billion", "thousand", "crore", "lakh")
_COUNTS = ("people", "persons", "jobs", "employees", "businesses", "companies", "users", "customers", "participants")


def _context(sentence):
    lower = sentence.lower()
    match = _NUMBER.search(sentence)
    if not match:
        return None
    raw = match.group(0)
    before, after = lower[:match.start()], lower[match.end():]
    metric = next((m for m in _METRICS if re.search(r"\b" + re.escape(m) + r"\b", before)), "")
    if raw.endswith("%"):
        unit = "%"
    else:
        currency = next((u for u in _CURRENCIES if re.search(r"\b" + re.escape(u) + r"\b", after)), "")
        scale = next((u for u in _SCALES if re.search(r"\b" + re.escape(u) + r"\b", after)), "")
        count = next((u for u in _COUNTS if re.search(r"\b" + re.escape(u) + r"\b", after)), "")
        unit = " ".join(part for part in (scale, currency or count) if part)
    year_match = re.search(r"\b(?:19|20)\d{2}\b", lower)
    year = year_match.group(0) if year_match else ""
    return {"value": float(raw.replace(",", "").rstrip("%")), "raw_value": raw,
            "metric": metric, "unit": unit, "year": year}


def compare_numeric_evidence(briefs):
    """Return attributed numeric observations and conservative discrepancy flags."""
    observations = []
    for brief in briefs:
        source = brief.get("source_url", "")
        for item in brief.get("numeric_contexts", []):
            sentence = item.get("sentence", "")
            parsed = _context(sentence)
            if parsed:
                observations.append({"source_url": source, "sentence": sentence[:500], **parsed})

    results = []
    for index, left in enumerate(observations):
        for right in observations[index + 1:]:
            if not left["source_url"] or left["source_url"] == right["source_url"]:
                continue
            same_metric = bool(left["metric"]) and left["metric"] == right["metric"]
            same_unit = bool(left["unit"]) and left["unit"] == right["unit"]
            same_period = bool(left["year"]) and left["year"] == right["year"]
            comparable = same_metric and same_unit and same_period
            different = left["value"] != right["value"]
            results.append({
                "metric": left["metric"] if same_metric else "",
                "unit": left["unit"] if same_unit else "",
                "year": left["year"] if same_period else "",
                "source_a": {"url": left["source_url"], "value": left["raw_value"], "sentence": left["sentence"]},
                "source_b": {"url": right["source_url"], "value": right["raw_value"], "sentence": right["sentence"]},
                "status": "potential_numeric_discrepancy" if comparable and different else (
                    "same_reported_value" if comparable else "not_directly_comparable"
                ),
                "interpretation": (
                    "Different reported values for a matching metric, unit and year; inspect original evidence. "
                    "This does not establish which value is correct."
                    if comparable and different else
                    "The available context does not establish a like-for-like comparison."
                    if not comparable else
                    "The sources report the same extracted value for this matching context; this is not independent verification."
                ),
            })
    return results
