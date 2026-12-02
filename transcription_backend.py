"""Free, local Whisper transcription adapter backed by Hugging Face model weights.

The adapter deliberately uses faster-whisper's CPU/int8 path. It does not call a
hosted inference API. The first run may download the selected public model from
Hugging Face; deployments should pre-cache weights or allow outbound access.
"""
import os
from pathlib import Path


# faster-whisper resolves these model names to its published CTranslate2 weights.
# Keep the allowlist explicit so untrusted configuration cannot select arbitrary
# repositories or trigger unexpected model downloads.
_ALLOWED_MODELS = frozenset({"tiny", "base", "small", "medium", "large-v3"})
_DEFAULT_MODEL = "base"


def configured_model_name() -> str:
    name = os.getenv("WHISPER_MODEL", _DEFAULT_MODEL).strip()
    if name not in _ALLOWED_MODELS:
        raise ValueError(
            "WHISPER_MODEL must be one of: " + ", ".join(sorted(_ALLOWED_MODELS))
        )
    return name


def _load_whisper_model_class():
    # Import only after the isolated worker has applied OS resource limits.
    from faster_whisper import WhisperModel
    return WhisperModel


def transcribe_audio(path: str | Path) -> str:
    """Transcribe an audio file locally; language detection is automatic."""
    model_name = configured_model_name()
    model = _load_whisper_model_class()(
        model_name,
        device="cpu",
        compute_type="int8",
        cpu_threads=2,
        num_workers=1,
    )
    segments, _info = model.transcribe(
        str(path),
        vad_filter=True,
        beam_size=1,
        condition_on_previous_text=False,
    )
    return " ".join(segment.text.strip() for segment in segments).strip()
