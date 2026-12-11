"""Isolated MEDIAIQ media-analysis worker. Invoked only by the API with server-created paths."""
import argparse
import json
import math
import os
import resource
import subprocess
from pathlib import Path

from transcription_backend import transcribe_audio_with_metadata
from transliteration_backend import transliterate_to_roman


def apply_resource_limits():
    """Apply POSIX hard limits before importing media libraries."""
    if os.name != "posix":
        raise RuntimeError("Isolated worker requires POSIX resource limits.")
    cpu_seconds = int(os.getenv("WORKER_CPU_SECONDS", "180"))
    memory_bytes = int(os.getenv("WORKER_MEMORY_BYTES", str(6 * 1024 * 1024 * 1024)))
    file_bytes = int(os.getenv("WORKER_FILE_BYTES", str(512 * 1024 * 1024)))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 5))
    resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
    resource.setrlimit(resource.RLIMIT_FSIZE, (file_bytes, file_bytes))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


MAX_OCR_PIXELS = 40_000_000
OCR_TIMEOUT_SECONDS = 20


def ocr_image(path):
    from PIL import Image
    import pytesseract

    languages = os.getenv("TESSERACT_LANGUAGES", "eng").strip()
    if not languages:
        languages = "eng"
    with Image.open(path) as image:
        width, height = image.size
        if width <= 0 or height <= 0 or width * height > MAX_OCR_PIXELS:
            raise ValueError("Image dimensions exceed the OCR safety limit.")
        return pytesseract.image_to_string(
            image, lang=languages, timeout=OCR_TIMEOUT_SECONDS
        ).strip()


def _transcribe_with_optional_roman(text_result: dict, notes: list) -> dict:
    """Keep Whisper text untouched; add Roman transliteration only for Hindi/Urdu."""
    transcript = str(text_result.get("transcript", ""))
    language = text_result.get("language")
    result = {
        "transcript": transcript,
        "transcript_language": language if isinstance(language, str) else None,
        "transcript_roman": "",
    }
    if language in {"hi", "ur"} and transcript:
        try:
            result["transcript_roman"] = transliterate_to_roman(transcript, language)
        except Exception:
            # Keep the original transcript safe if the optional model is absent
            # or fails to load/infer within this worker's resource limits.
            notes.append(
                "Roman transliteration is unavailable; the original transcript is preserved."
            )
    return result


def extract_video_frames(source: Path, output_dir: Path):
    """Extract bounded, low-rate frames with the same fixed FFmpeg arguments as the worker."""
    pattern = str(output_dir / "frame-%02d.jpg")
    subprocess.run(
        [os.getenv("FFMPEG_PATH", "ffmpeg"), "-nostdin", "-protocol_whitelist", "file",
         "-v", "error", "-i", str(source), "-vf", "fps=1/10,scale=1280:-1",
         "-frames:v", "12", "-strict", "unofficial", pattern],
        check=True, timeout=int(os.getenv("FFMPEG_TIMEOUT_SECONDS", "120")),
        capture_output=True,
    )
    return sorted(output_dir.glob("frame-*.jpg"))


def run(kind, source, output_dir):
    result = {
        "ocr_text": "",
        "transcript": "",
        "transcript_language": None,
        "transcript_roman": "",
        "video_frames_sampled": 0,
        "notes": [],
    }
    if kind == "image":
        result["ocr_text"] = ocr_image(source)
    elif kind in {"audio", "video"}:
        text_result = transcribe_audio_with_metadata(source)
        result.update(_transcribe_with_optional_roman(text_result, result["notes"]))
        if kind == "video":
            frames = extract_video_frames(source, output_dir)
            result["video_frames_sampled"] = len(frames)
            result["ocr_text"] = "\\n".join(
                text for text in (ocr_image(frame) for frame in frames) if text
            ).strip()
            if not frames:
                result["notes"].append("No video frames extracted.")
    else:
        raise ValueError("Unsupported worker media type.")
    result["ocr_text"] = str(result.get("ocr_text", ""))[:50000]
    result["transcript"] = str(result.get("transcript", ""))[:50000]
    result["transcript_roman"] = str(result.get("transcript_roman", ""))[:50000]
    result["notes"] = [str(note)[:500] for note in result.get("notes", [])[:10]]
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=("image", "audio", "video"), required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    source = Path(args.source).resolve(strict=True)
    output_dir = Path(args.output_dir).resolve(strict=True)
    if not source.is_file() or not output_dir.is_dir():
        raise ValueError("Worker input paths are invalid.")
    apply_resource_limits()
    print(json.dumps(run(args.kind, source, output_dir)))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if os.getenv("MEDIAIQ_WORKER_TEST_DEBUG") == "1":
            detail = getattr(exc, "stderr", b"")
            if isinstance(detail, bytes):
                detail = detail.decode("utf-8", "replace")
            print(json.dumps({"error": type(exc).__name__, "detail": str(detail)[:2000]}))
        else:
            print(json.dumps({"error": type(exc).__name__}))
        raise SystemExit(1)
