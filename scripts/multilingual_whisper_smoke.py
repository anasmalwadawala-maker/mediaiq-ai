"""Opt-in real Whisper smoke test using locally synthesized Hindi/English speech.

This downloads the public faster-whisper tiny model when run. It checks model
loading, audio inference, and broad language detection; it is not an accuracy
benchmark or a substitute for recorded human speech.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

from transcription_backend import transcribe_audio_with_metadata


CASES = [
    ("hindi", "hi", "नमस्ते। आज हम MEDIAIQ AI का परीक्षण कर रहे हैं।"),
    ("english", "en", "Hello. We are testing the MEDIAIQ AI transcription system."),
    ("hinglish", "hi", "नमस्ते, today we are testing MEDIAIQ AI और यह एक Hinglish test है।"),
]


def main() -> None:
    os.environ["WHISPER_MODEL"] = "tiny"
    with tempfile.TemporaryDirectory(prefix="mediaiq-whisper-smoke-") as folder:
        for name, expected_language, text in CASES:
            audio = Path(folder) / f"{name}.wav"
            subprocess.run(
                ["espeak", "-v", expected_language, "-s", "130", "-w", str(audio), text],
                check=True,
                timeout=30,
                capture_output=True,
            )
            result = transcribe_audio_with_metadata(audio)
            transcript = result["transcript"]
            detected = result["language"]
            print(
                f"{name}: detected={detected!r}, "
                f"probability={result.get('language_probability')!r}, "
                f"transcript={transcript!r}"
            )
            if not transcript.strip():
                raise SystemExit(f"{name}: Whisper returned an empty transcript")
            if detected != expected_language:
                raise SystemExit(
                    f"{name}: expected language {expected_language!r}, got {detected!r}"
                )


if __name__ == "__main__":
    main()
