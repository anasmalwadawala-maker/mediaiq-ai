import pytest

import transcription_backend


class FakeSegment:
    def __init__(self, text):
        self.text = text


def test_transcribes_with_local_cpu_int8_and_automatic_language(monkeypatch, tmp_path):
    captured = {}

    class FakeWhisperModel:
        def __init__(self, model_name, **kwargs):
            captured["model_name"] = model_name
            captured["model_kwargs"] = kwargs

        def transcribe(self, path, **kwargs):
            captured["path"] = path
            captured["transcribe_kwargs"] = kwargs
            return iter([FakeSegment(" Hello "), FakeSegment("world.")]), object()

    monkeypatch.setattr(transcription_backend, "_load_whisper_model_class", lambda: FakeWhisperModel)
    monkeypatch.delenv("WHISPER_MODEL", raising=False)
    audio = tmp_path / "sample.wav"

    result = transcription_backend.transcribe_audio(audio)

    assert result == "Hello world."
    assert captured["model_name"] == "base"
    assert captured["model_kwargs"] == {
        "device": "cpu",
        "compute_type": "int8",
        "cpu_threads": 2,
        "num_workers": 1,
    }
    assert captured["path"] == str(audio)
    assert captured["transcribe_kwargs"] == {
        "vad_filter": True,
        "beam_size": 1,
        "condition_on_previous_text": False,
    }


def test_allows_small_model_selection(monkeypatch):
    monkeypatch.setenv("WHISPER_MODEL", "small")
    assert transcription_backend.configured_model_name() == "small"


def test_rejects_arbitrary_model_repository(monkeypatch):
    monkeypatch.setenv("WHISPER_MODEL", "some-user/unknown-model")
    with pytest.raises(ValueError, match="WHISPER_MODEL must be one of"):
        transcription_backend.configured_model_name()
