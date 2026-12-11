"""Real subprocess integration checks for the isolated media worker."""
import json, os, shutil, subprocess, sys, wave
from pathlib import Path
import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "media_worker.py"

def require_binary(name):
    if not shutil.which(name):
        pytest.skip(f"{name} is not installed")

def fake_whisper_package(tmp_path):
    package = tmp_path / "fake_modules" / "faster_whisper"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("""
class Segment:
    text = "MEDIAIQ AUDIO TEST"
class WhisperModel:
    def __init__(self, *args, **kwargs): pass
    def transcribe(self, *args, **kwargs): return iter([Segment()]), None
""", encoding="utf-8")
    return package.parent

def invoke_worker(kind, source, output_dir, extra_path=None):
    env = {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8",
           "WORKER_MEMORY_BYTES": str(6 * 1024**3), "WORKER_CPU_SECONDS": "30",
           "WORKER_FILE_BYTES": str(64 * 1024**2), "MEDIAIQ_WORKER_TEST_DEBUG": "1"}
    if extra_path: env["PYTHONPATH"] = str(extra_path)
    result = subprocess.run([sys.executable, str(WORKER), "--kind", kind,
        "--source", str(source), "--output-dir", str(output_dir)],
        cwd=output_dir, env=env, capture_output=True, text=True,
        timeout=60, check=False)
    if result.returncode != 0:
        raise AssertionError(f"Worker failed: stdout={result.stdout!r}; stderr={result.stderr!r}")
    return json.loads(result.stdout)

def make_test_image(path):
    image = Image.new("RGB", (640, 180), "white")
    from PIL import ImageFont
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    ImageDraw.Draw(image).text((30, 35), "MEDIAIQ  TEST", fill="black", font=ImageFont.truetype(font, 64))
    image.save(path)

def make_test_wav(path):
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1); audio.setsampwidth(2); audio.setframerate(16000)
        audio.writeframes(b"\x00\x00" * 16000)

def test_worker_runs_real_image_ocr_in_child_process(tmp_path):
    require_binary("tesseract")
    source = tmp_path / "sample.png"; make_test_image(source)
    result = invoke_worker("image", source, tmp_path)
    assert "MEDIA" in result["ocr_text"].upper() and "TEST" in result["ocr_text"].upper()
    assert result["transcript"] == ""

def test_worker_runs_audio_transcription_dispatch_in_child_process(tmp_path):
    source = tmp_path / "sample.wav"; make_test_wav(source)
    result = invoke_worker("audio", source, tmp_path, fake_whisper_package(tmp_path))
    assert result["transcript"] == "MEDIAIQ AUDIO TEST"

def test_worker_extracts_video_frames_with_real_ffmpeg(tmp_path):
    require_binary("ffmpeg"); require_binary("tesseract")
    image_path = tmp_path / "frame.png"; make_test_image(image_path)
    video_path = tmp_path / "sample.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-loop", "1",
        "-i", str(image_path), "-t", "11", "-r", "1", "-pix_fmt", "yuv420p",
        str(video_path)], check=True, timeout=30, capture_output=True)
    result = invoke_worker("video", video_path, tmp_path, fake_whisper_package(tmp_path))
    assert result["transcript"] == "MEDIAIQ AUDIO TEST"
    assert result["video_frames_sampled"] >= 1
    assert "MEDIAIQ" in result["ocr_text"].upper()
