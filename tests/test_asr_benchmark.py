import pytest

from asr_benchmark import compare_models, normalize_for_wer, score_transcript


def test_normalization_preserves_devanagari_and_urdu_letters():
    assert normalize_for_wer("नमस्ते, दुनिया!") == "नमस्ते दुनिया"
    assert normalize_for_wer("آپ کیسے ہیں؟") == "آپ کیسے ہیں"


def test_exact_match_has_zero_wer():
    result = score_transcript("नमस्ते दुनिया", "नमस्ते, दुनिया!")
    assert result["wer"] == 0
    assert result["word_errors"] == 0


def test_substitution_deletion_and_insertion_are_counted():
    result = score_transcript("a b c", "a x c d")
    assert result["substitutions"] == 1
    assert result["deletions"] == 0
    assert result["insertions"] == 1
    assert result["wer_percent"] == pytest.approx(66.67)


def test_deletion_is_counted():
    result = score_transcript("one two three", "one three")
    assert result["deletions"] == 1
    assert result["wer"] == pytest.approx(1 / 3)


def test_empty_hypothesis_is_all_deletions():
    result = score_transcript("one two", "")
    assert result["deletions"] == 2
    assert result["wer"] == 1


def test_empty_reference_is_rejected():
    with pytest.raises(ValueError, match="at least one word"):
        score_transcript("   ", "some words")


def test_non_string_transcript_is_rejected():
    with pytest.raises(TypeError):
        normalize_for_wer(None)


def test_models_are_sorted_by_wer():
    result = compare_models(
        "hello world",
        {"slower": "hello", "best": "hello world", "worse": "wrong words"},
    )
    assert [row["model"] for row in result["models"]] == ["best", "slower", "worse"]
    assert result["best_model_on_this_sample"] == "best"


def test_compare_models_requires_hypotheses():
    with pytest.raises(ValueError):
        compare_models("reference words", {})
