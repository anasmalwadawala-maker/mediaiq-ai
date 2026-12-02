"""Integration tests that execute the real ffprobe helper in a child process."""
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import pytest

HELPER = Path(__file__).resolve().parents[1] / "media_probe_worker.py"


def _write_tiny_wav(path: Path) -> None:
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b"\\x00\\x00" * 2000)


@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="ffprobe is not installed")
def test_real_ffprobe_helper_reads_small_wav_under_limits(tmp_path):
    source = tmp_path / "sample.wav"
    _write_tiny_wav(source)
    result = subprocess.run(
        [sys.executable, str(HELPER), str(source)],
        check=True, capture_output=True, text=True, timeout=12,
    )
    payload = json.loads(result.stdout)
    assert payload["duration"] == pytest.approx(0.25, abs=0.02)


@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="ffprobe is not installed")
def test_real_ffprobe_helper_rejects_malformed_media(tmp_path):
    source = tmp_path / "malformed.wav"
    source.write_bytes(b"not a wave file")
    result = subprocess.run(
        [sys.executable, str(HELPER), str(source)],
        check=False, capture_output=True, text=True, timeout=12,
    )
    assert result.returncode != 0
    assert json.loads(result.stdout) == {"error": "probe_failed"}
