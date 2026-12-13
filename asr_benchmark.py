"""Offline, language-neutral ASR word error rate evaluator.

Reads only a user-supplied local JSON file. It does not download audio,
models, datasets, or send transcripts to external services.
"""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any


def normalize_for_wer(text: str) -> str:
    """Normalize Unicode, case and punctuation while preserving script letters."""
    if not isinstance(text, str):
        raise TypeError("Transcript values must be strings.")
    normalized = unicodedata.normalize("NFC", text).casefold()
    output: list[str] = []
    for char in normalized:
        category = unicodedata.category(char)
        if category[0] in {"P", "S", "Z", "C"}:
            output.append(" ")
        else:
            output.append(char)
    return " ".join("".join(output).split())


def _alignment_counts(reference: list[str], hypothesis: list[str]) -> dict[str, int]:
    """Return minimum-edit substitutions, deletions and insertions."""
    rows, cols = len(reference), len(hypothesis)
    costs = [[0] * (cols + 1) for _ in range(rows + 1)]
    moves = [[""] * (cols + 1) for _ in range(rows + 1)]

    for i in range(1, rows + 1):
        costs[i][0] = i
        moves[i][0] = "deletion"
    for j in range(1, cols + 1):
        costs[0][j] = j
        moves[0][j] = "insertion"

    for i in range(1, rows + 1):
        for j in range(1, cols + 1):
            if reference[i - 1] == hypothesis[j - 1]:
                costs[i][j] = costs[i - 1][j - 1]
                moves[i][j] = "match"
                continue
            choices = (
                (costs[i - 1][j - 1] + 1, "substitution"),
                (costs[i - 1][j] + 1, "deletion"),
                (costs[i][j - 1] + 1, "insertion"),
            )
            costs[i][j], moves[i][j] = min(choices, key=lambda item: item[0])

    counts = {"substitutions": 0, "deletions": 0, "insertions": 0}
    i, j = rows, cols
    while i or j:
        move = moves[i][j]
        if move == "match":
            i -= 1
            j -= 1
        elif move == "substitution":
            counts["substitutions"] += 1
            i -= 1
            j -= 1
        elif move == "deletion":
            counts["deletions"] += 1
            i -= 1
        elif move == "insertion":
            counts["insertions"] += 1
            j -= 1
        else:
            raise RuntimeError("Unable to reconstruct WER alignment.")
    return counts


def score_transcript(reference: str, hypothesis: str) -> dict[str, Any]:
    """Calculate word-level WER and its S/D/I components for one transcript."""
    reference_words = normalize_for_wer(reference).split()
    hypothesis_words = normalize_for_wer(hypothesis).split()
    if not reference_words:
        raise ValueError("Reference transcript must contain at least one word.")

    counts = _alignment_counts(reference_words, hypothesis_words)
    errors = sum(counts.values())
    return {
        "wer": round(errors / len(reference_words), 6),
        "wer_percent": round(errors / len(reference_words) * 100, 2),
        "reference_words": len(reference_words),
        "hypothesis_words": len(hypothesis_words),
        "word_errors": errors,
        **counts,
    }


def compare_models(reference: str, hypotheses: dict[str, str]) -> dict[str, Any]:
    """Score each named model against the same reference, sorted best WER first."""
    if not isinstance(hypotheses, dict) or not hypotheses:
        raise ValueError("hypotheses must be a non-empty object of model names and transcripts.")
    results = []
    for model, transcript in hypotheses.items():
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Every model name must be a non-empty string.")
        result = score_transcript(reference, transcript)
        results.append({"model": model, **result})
    results.sort(key=lambda item: (item["wer"], item["model"].casefold()))
    return {
        "metric": "word error rate",
        "normalization": "Unicode NFC, case-folding, punctuation/symbol removal, whitespace normalization",
        "models": results,
        "best_model_on_this_sample": results[0]["model"],
        "limitations": [
            "A single sample is not a representative language benchmark.",
            "Reference transcripts must be checked by a fluent speaker.",
            "WER is script-sensitive; compare outputs in the same writing system.",
            "Transliteration quality should be evaluated separately from ASR WER.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True,
                        help="Local JSON with reference and hypotheses fields")
    args = parser.parse_args()
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("reference"), str):
        raise ValueError("Input JSON must contain a string 'reference'.")
    result = compare_models(payload["reference"], payload.get("hypotheses"))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
