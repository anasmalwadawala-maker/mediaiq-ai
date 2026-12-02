import sys
import types

import pytest

import transliteration_backend as backend


class FakeEngine:
    def __init__(self, **kwargs):
        self.init_kwargs = kwargs
        self.calls = []

    def translit_word(self, word, *, lang_code, topk):
        self.calls.append((word, lang_code, topk))
        return ["roman-" + word]


def test_hindi_transliteration_preserves_latin_punctuation_and_spaces(monkeypatch):
    instances = []

    def factory(**kwargs):
        engine = FakeEngine(**kwargs)
        instances.append(engine)
        return engine

    package = types.ModuleType("ai4bharat")
    module = types.ModuleType("ai4bharat.transliteration")
    module.XlitEngine = factory
    package.transliteration = module
    monkeypatch.setitem(sys.modules, "ai4bharat", package)
    monkeypatch.setitem(sys.modules, "ai4bharat.transliteration", module)
    backend._load_engine.cache_clear()

    try:
        result = backend.transliterate_to_roman("नमस्ते, Anas! कैसे?", "hi")
        assert result == "roman-नमस्ते, Anas! roman-कैसे?"
        assert instances[0].init_kwargs == {
            "src_script_type": "indic", "beam_width": 1, "rescore": False
        }
        assert instances[0].calls == [
            ("नमस्ते", "hi", 1), ("कैसे", "hi", 1)
        ]
    finally:
        backend._load_engine.cache_clear()


def test_urdu_transliteration_uses_urdu_language_code(monkeypatch):
    engine = FakeEngine()
    monkeypatch.setattr(backend, "_load_engine", lambda: engine)

    assert backend.transliterate_to_roman("آپ کیسے ہیں؟", "ur") == (
        "roman-آپ roman-کیسے roman-ہیں؟"
    )
    assert [call[1] for call in engine.calls] == ["ur", "ur", "ur"]


@pytest.mark.parametrize("language", ["en", "hinglish", "roman-ur"])
def test_rejects_non_native_transliteration_language(language):
    with pytest.raises(ValueError):
        backend.transliterate_to_roman("hello", language)


def test_empty_text_does_not_load_engine(monkeypatch):
    monkeypatch.setattr(
        backend, "_load_engine",
        lambda: pytest.fail("engine should not load for empty text")
    )
    assert backend.transliterate_to_roman("", "hi") == ""


def test_rejects_oversized_text_before_loading_engine(monkeypatch):
    monkeypatch.setattr(
        backend, "_load_engine",
        lambda: pytest.fail("engine should not load for oversized text")
    )
    with pytest.raises(ValueError, match="size limit"):
        backend.transliterate_to_roman("अ" * (backend.MAX_TRANSLITERATION_CHARS + 1), "hi")


def test_unrecognized_or_other_script_text_is_preserved(monkeypatch):
    monkeypatch.setattr(
        backend, "_load_engine",
        lambda: pytest.fail("no supported script tokens should load model")
    )
    assert backend.transliterate_to_roman("English text 123!", "hi") == "English text 123!"


def test_urdu_extended_letters_are_transliterated_and_punctuation_preserved(monkeypatch):
    engine = FakeEngine()
    monkeypatch.setattr(backend, "_load_engine", lambda: engine)

    source = "پاکستان، لاہور، لڑکی اور بڑے؟"
    result = backend.transliterate_to_roman(source, "ur")

    assert result == (
        "roman-پاکستان، roman-لاہور، roman-لڑکی roman-اور "
        "roman-بڑے؟"
    )
    assert [call[0] for call in engine.calls] == [
        "پاکستان", "لاہور", "لڑکی", "اور", "بڑے"
    ]

