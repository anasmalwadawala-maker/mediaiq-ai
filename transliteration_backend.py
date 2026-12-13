"""Optional Indic-script to Roman transliteration for Hindi and Urdu.

This module is intentionally opt-in: install ai4bharat-transliteration only in
an environment where its dependency and model footprint have been evaluated.
The original Whisper transcript must always be retained separately.
"""
from __future__ import annotations

import re
from functools import lru_cache

MAX_TRANSLITERATION_CHARS = 50_000

# Preserve whitespace and punctuation exactly; only transliterate script words.
_TOKEN_RE = re.compile(r"(\s+|[\u0900-\u097F]+|[\u0621-\u064A\u066E-\u06D3\u06FA-\u06FC\u064B-\u065F\u0670]+|[^\s\u0900-\u097F\u0621-\u064A\u066E-\u06D3\u06FA-\u06FC\u064B-\u065F\u0670]+)")


@lru_cache(maxsize=1)
def _load_engine():
    try:
        from ai4bharat.transliteration import XlitEngine
    except ImportError as exc:
        raise RuntimeError(
            "Optional Hindi/Urdu transliteration is not installed."
        ) from exc
    # Native-script input -> Roman output. Keep beam search small for CPU use.
    return XlitEngine(src_script_type="indic", beam_width=1, rescore=False)


def transliterate_to_roman(text: str, language: str) -> str:
    """Convert Devanagari Hindi or Urdu-script words to Roman text.

    Latin text, punctuation and whitespace are passed through unchanged.
    This is transliteration, not translation or language identification.
    """
    if language not in {"hi", "ur"}:
        raise ValueError("language must be 'hi' (Hindi) or 'ur' (Urdu)")
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if len(text) > MAX_TRANSLITERATION_CHARS:
        raise ValueError("text exceeds the transliteration size limit")
    if not text:
        return ""

    engine = None
    expected_range = (
        re.compile(r"^[\u0900-\u097F]+$")
        if language == "hi"
        else re.compile(r"^[\u0621-\u064A\u066E-\u06D3\u06FA-\u06FC\u064B-\u065F\u0670]+$")
    )
    output = []
    for token in _TOKEN_RE.findall(text):
        if not expected_range.fullmatch(token):
            output.append(token)
            continue
        if engine is None:
            engine = _load_engine()
        candidates = engine.translit_word(token, lang_code=language, topk=1)
        if isinstance(candidates, dict):
            candidates = candidates.get(language, [])
        if not candidates or not isinstance(candidates[0], str):
            output.append(token)
        else:
            output.append(candidates[0])
    return "".join(output)
