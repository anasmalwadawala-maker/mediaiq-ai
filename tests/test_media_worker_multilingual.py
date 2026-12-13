import media_worker


def test_hindi_transcript_keeps_original_and_adds_separate_roman_output(monkeypatch):
    monkeypatch.setattr(
        media_worker,
        "transliterate_to_roman",
        lambda text, language: "namaste duniya",
    )
    notes = []
    result = media_worker._transcribe_with_optional_roman(
        {"transcript": "नमस्ते दुनिया", "language": "hi"}, notes
    )

    assert result == {
        "transcript": "नमस्ते दुनिया",
        "transcript_language": "hi",
        "transcript_roman": "namaste duniya",
    }
    assert notes == []


def test_urdu_transcript_uses_urdu_transliteration_code(monkeypatch):
    calls = []

    def fake_transliterate(text, language):
        calls.append((text, language))
        return "aap kaise hain"

    monkeypatch.setattr(media_worker, "transliterate_to_roman", fake_transliterate)
    result = media_worker._transcribe_with_optional_roman(
        {"transcript": "آپ کیسے ہیں", "language": "ur"}, []
    )

    assert result["transcript"] == "آپ کیسے ہیں"
    assert result["transcript_roman"] == "aap kaise hain"
    assert calls == [("آپ کیسے ہیں", "ur")]


def test_english_and_already_roman_transcripts_are_not_transliterated(monkeypatch):
    monkeypatch.setattr(
        media_worker,
        "transliterate_to_roman",
        lambda *_args: (_ for _ in ()).throw(AssertionError("must not run")),
    )
    english = media_worker._transcribe_with_optional_roman(
        {"transcript": "Hello there", "language": "en"}, []
    )
    roman_hindi = media_worker._transcribe_with_optional_roman(
        {"transcript": "Namaste dosto", "language": "hi"}, []
    )

    assert english["transcript_roman"] == ""
    assert roman_hindi["transcript_roman"] == ""


def test_missing_optional_transliteration_preserves_original_transcript(monkeypatch):
    def unavailable(*_args):
        raise RuntimeError("optional model not installed")

    monkeypatch.setattr(media_worker, "transliterate_to_roman", unavailable)
    notes = []
    result = media_worker._transcribe_with_optional_roman(
        {"transcript": "नमस्ते", "language": "hi"}, notes
    )

    assert result["transcript"] == "नमस्ते"
    assert result["transcript_roman"] == ""
    assert notes and "original transcript is preserved" in notes[0]
