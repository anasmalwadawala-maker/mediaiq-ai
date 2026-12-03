import pytest

import transcription_backend


class FakeSegment:
    def __init__(self, text):
        self.text = text


class FakeInfo:
    language = "hi"
    language_probability = 0.97


def test_transcribes_with_local_cpu_int8_and_automatic_language(monkeypatch, tmp_path):
    captured = {}

    class FakeWhisperModel:
        def __init__(self, model_name, **kwargs):
            captured["model_name"] = model_name
            captured["model_kwargs"] = kwargs

        def transcribe(self, path, **kwargs):
            captured["path"] = path
            captured["transcribe_kwargs"] = kwargs
            return iter([FakeSegment(" Hello "), FakeSegment("world.")]), FakeInfo()

    monkeypatch.setattr(transcription_backend, "_load_whisper_model_class", lambda: FakeWhisperModel)
    monkeypatch.delenv("WHISPER_MODEL", raising=False)
    audio = tmp_path / "sample.wav"

    result = transcription_backend.transcribe_audio_with_metadata(audio)

    assert result == {
        "transcript": "Hello world.",
        "language": "hi",
        "language_probability": 0.97,
    }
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


def test_transcribe_audio_keeps_backward_compatible_string_result(monkeypatch, tmp_path):
    monkeypatch.setattr(
        transcription_backend,
        "transcribe_audio_with_metadata",
        lambda _path: {"transcript": "hello", "language": "en"},
    )
    assert transcription_backend.transcribe_audio(tmp_path / "sample.wav") == "hello"


def test_allows_small_model_selection(monkeypatch):
    monkeypatch.setenv("WHISPER_MODEL", "small")
    assert transcription_backend.configured_model_name() == "small"


def test_allows_large_v3_turbo_model(monkeypatch):
    monkeypatch.setenv("WHISPER_MODEL", "large-v3-turbo")
    assert transcription_backend.configured_model_name() == "large-v3-turbo"


def test_rejects_arbitrary_model_repository(monkeypatch):
    monkeypatch.setenv("WHISPER_MODEL", "some-user/unknown-model")
    with pytest.raises(ValueError, match="WHISPER_MODEL must be one of"):
        transcription_backend.configured_model_name()
