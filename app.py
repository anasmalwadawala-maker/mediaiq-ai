from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
from datetime import datetime, timezone
from collections import defaultdict, deque
from threading import BoundedSemaphore, Lock
import time
import math

from website_fetch import fetch_public_html, validate_public_url
from website_research import extract_page_research, compare_source_briefs, detect_source_overlap
from numeric_evidence import compare_numeric_evidence

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

APP_DIR = Path(__file__).parent
MAX_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(100 * 1024 * 1024)))
MAX_IMAGE_PIXELS = int(os.getenv("MAX_IMAGE_PIXELS", "40000000"))
FFMPEG_TIMEOUT_SECONDS = int(os.getenv("FFMPEG_TIMEOUT_SECONDS", "120"))
FFPROBE_TIMEOUT_SECONDS = int(os.getenv("FFPROBE_TIMEOUT_SECONDS", "10"))
MAX_MEDIA_DURATION_SECONDS = int(os.getenv("MAX_MEDIA_DURATION_SECONDS", "900"))
MAX_CONCURRENT_ANALYSES = max(1, int(os.getenv("MAX_CONCURRENT_ANALYSES", "1")))
_analysis_semaphore = BoundedSemaphore(MAX_CONCURRENT_ANALYSES)
ALLOWED = {
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".webp": "image",
    ".wav": "audio", ".mp3": "audio", ".m4a": "audio", ".ogg": "audio",
    ".mp4": "video", ".mov": "video", ".webm": "video", ".mkv": "video",
}
app = FastAPI(title="MEDIAIQ AI", version="0.1.0")

# Process-local guardrail: production deployments need a shared/edge rate limiter.
_WEBSITE_RATE_WINDOW_SECONDS = 60
_WEBSITE_RATE_MAX_REQUESTS = 5
_website_request_times = defaultdict(deque)
_website_rate_lock = Lock()


class WebsiteResearchRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


class SourceComparisonRequest(BaseModel):
    source_urls: list[str] = Field(min_length=2, max_length=3)


def _allow_website_request(client_ip: str, now: float | None = None) -> bool:
    """Allow at most five website-research requests per client IP per minute."""
    now = time.monotonic() if now is None else now
    cutoff = now - _WEBSITE_RATE_WINDOW_SECONDS
    with _website_rate_lock:
        # Prune expired entries and empty client buckets to bound memory use.
        for key in list(_website_request_times):
            bucket = _website_request_times[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if not bucket:
                del _website_request_times[key]
        bucket = _website_request_times[client_ip]
        if len(bucket) >= _WEBSITE_RATE_MAX_REQUESTS:
            return False
        bucket.append(now)
        return True
def _validate_upload_content(suffix: str, path: Path) -> None:
    """Validate image structure or basic media signature from a temporary file."""
    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        try:
            from PIL import Image
            with Image.open(path) as image:
                expected = {".jpg": "JPEG", ".jpeg": "JPEG"}.get(suffix, suffix[1:].upper())
                if image.format != expected:
                    raise ValueError("The file content does not match its image extension.")
                width, height = image.size
                if width < 1 or height < 1 or width * height > MAX_IMAGE_PIXELS:
                    raise ValueError("Image dimensions exceed the configured processing limit.")
                image.verify()
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("The uploaded image is invalid or unsupported.") from exc
        return

    with path.open("rb") as stream:
        header = stream.read(16)
    signatures = {
        ".wav": lambda b: len(b) >= 12 and b[:4] == b"RIFF" and b[8:12] == b"WAVE",
        ".mp3": lambda b: b.startswith(b"ID3") or (len(b) >= 2 and b[0] == 0xFF and b[1] & 0xE0 == 0xE0),
        ".m4a": lambda b: len(b) >= 8 and b[4:8] == b"ftyp",
        ".mp4": lambda b: len(b) >= 8 and b[4:8] == b"ftyp",
        ".mov": lambda b: len(b) >= 8 and (b[4:8] == b"ftyp" or b[4:8] == b"moov"),
        ".ogg": lambda b: b.startswith(b"OggS"),
        ".webm": lambda b: b.startswith(b"\\x1a\\x45\\xdf\\xa3"),
        ".mkv": lambda b: b.startswith(b"\\x1a\\x45\\xdf\\xa3"),
    }
    check = signatures.get(suffix)
    if check is None or not check(header):
        raise ValueError("The file content does not match its media extension.")


app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")


@app.get("/health")
def health():
    return {"ok": True, "service": "MEDIAIQ AI", "version": "0.1.0"}


@app.get("/", response_class=HTMLResponse)
def home():
    return (APP_DIR / "templates" / "index.html").read_text(encoding="utf-8")


@app.post("/api/research-website")
async def research_website(payload: WebsiteResearchRequest, request: Request):
    client_ip = request.client.host if request.client else "unknown"
    if not _allow_website_request(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Website research limit reached. Try again in about one minute.",
            headers={"Retry-After": "60"},
        )
    try:
        html, source_url = await fetch_public_html(payload.url.strip())
        result = extract_page_research(html, source_url=source_url)
        result["retrieved_at"] = datetime.now(timezone.utc).isoformat()
        result["research_type"] = "page extraction; not independent fact verification"
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        # Avoid exposing internal network or parser details to the caller.
        raise HTTPException(status_code=502, detail="The webpage could not be safely retrieved.") from exc


@app.post("/api/compare-sources")
async def compare_sources(payload: SourceComparisonRequest, request: Request):
    client_ip = request.client.host if request.client else "unknown"
    if not _allow_website_request(client_ip):
        raise HTTPException(status_code=429, detail="Website research limit reached. Try again in about one minute.", headers={"Retry-After": "60"})
    from urllib.parse import urlsplit
    domains = []
    for url in payload.source_urls:
        try:
            safe_url = validate_public_url(url.strip())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        domains.append(urlsplit(safe_url).hostname)
    if len(set(domains)) != len(domains):
        raise HTTPException(status_code=422, detail="Provide sources from different hostnames for comparison.")
    briefs = []
    for url in payload.source_urls:
        try:
            html, source_url = await fetch_public_html(url.strip())
            briefs.append(extract_page_research(html, source_url=source_url))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=502, detail="A comparison source could not be safely retrieved.") from exc
    return {
        "sources": briefs,
        "comparison": compare_source_briefs(briefs),
        "source_overlap": detect_source_overlap(briefs),
        "numeric_comparison": compare_numeric_evidence(briefs),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "research_type": "cross-page text comparison; not independent fact verification",
        "limitations": [
            "Different hostnames do not prove editorial or ownership independence.",
            "Text similarity indicates overlapping wording or topics, not factual agreement or truth.",
            "A lack of matching text does not mean a claim is false.",
            "Check original documents, dates, methods and primary evidence before relying on a claim.",
        ],
    }


def image_ocr(path: Path) -> str:
    try:
        from PIL import Image
        import pytesseract
        return pytesseract.image_to_string(Image.open(path)).strip()
    except ImportError:
        return "OCR unavailable: install Pillow and pytesseract, plus the Tesseract system binary."
    except Exception as exc:
        return f"OCR could not process this image: {type(exc).__name__}"



def probe_media_duration(path: Path) -> float:
    """Read media duration with a bounded ffprobe subprocess; fail closed."""
    ffprobe = os.getenv("FFPROBE_PATH", "ffprobe")
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            check=True, timeout=FFPROBE_TIMEOUT_SECONDS, capture_output=True, text=True,
        )
        duration = float(result.stdout.strip())
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("Media duration could not be determined.")
        return duration
    except (FileNotFoundError, subprocess.SubprocessError, ValueError) as exc:
        raise RuntimeError("Media duration check unavailable; install FFmpeg/ffprobe and retry.") from exc


def transcribe(path: Path) -> str:
    try:
        from faster_whisper import WhisperModel
        model_name = os.getenv("WHISPER_MODEL", "base")
        model = WhisperModel(model_name, device="cpu", compute_type="int8", cpu_threads=2, num_workers=1)
        segments, _ = model.transcribe(str(path), vad_filter=True, beam_size=1, condition_on_previous_text=False)
        return " ".join(segment.text.strip() for segment in segments).strip()
    except ImportError:
        return "Transcription unavailable: install faster-whisper and FFmpeg."
    except Exception as exc:
        return f"Transcription could not complete: {type(exc).__name__}"


def sample_video_frames(path: Path, output_dir: Path):
    ffmpeg = os.getenv("FFMPEG_PATH", "ffmpeg")
    pattern = str(output_dir / "frame-%02d.jpg")
    try:
        subprocess.run(
            [ffmpeg, "-nostdin", "-v", "error", "-i", str(path),
             "-vf", "fps=1/10,scale=1280:-1", "-frames:v", "12", pattern],
            check=True, timeout=FFMPEG_TIMEOUT_SECONDS, capture_output=True,
        )
    except (FileNotFoundError, subprocess.SubprocessError):
        return []
    return sorted(output_dir.glob("frame-*.jpg"))


@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(status_code=415, detail="Unsupported file type.")
    kind = ALLOWED[suffix]
    with TemporaryDirectory(prefix="mediaiq-") as temp:
        root = Path(temp)
        source = root / ("upload" + suffix)
        total_bytes = 0
        try:
            with source.open("wb") as destination:
                while True:
                    chunk = await file.read(1024 * 1024)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > MAX_BYTES:
                        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_BYTES // (1024 * 1024)} MB limit.")
                    destination.write(chunk)
        finally:
            await file.close()
        if total_bytes == 0:
            raise HTTPException(status_code=400, detail="The uploaded file is empty.")
        try:
            _validate_upload_content(suffix, source)
        except ValueError as exc:
            raise HTTPException(status_code=415, detail=str(exc)) from exc
        if not _analysis_semaphore.acquire(blocking=False):
            raise HTTPException(status_code=503, detail="Media analysis is busy. Please retry shortly.", headers={"Retry-After": "15"})
        try:
            report = {"filename": Path(file.filename or "upload").name, "type": kind,
                      "size_bytes": total_bytes, "ocr_text": "", "transcript": "",
                      "video_frames_sampled": 0, "notes": []}    
            if kind in {"audio", "video"}:
                try:
                    duration = probe_media_duration(source)
                except RuntimeError as exc:
                    raise HTTPException(status_code=503, detail=str(exc)) from exc
                if duration > MAX_MEDIA_DURATION_SECONDS:
                    raise HTTPException(status_code=413, detail=f"Media exceeds the {MAX_MEDIA_DURATION_SECONDS // 60}-minute duration limit.")
                report["duration_seconds"] = round(duration, 2)
            if kind == "image":
                report["ocr_text"] = image_ocr(source)
            elif kind == "audio":
                report["transcript"] = transcribe(source)
            else:
                report["transcript"] = transcribe(source)
                frames = sample_video_frames(source, root)
                report["video_frames_sampled"] = len(frames)
                frame_text = [image_ocr(frame) for frame in frames]
                report["ocr_text"] = "\n".join(t for t in frame_text if t).strip()
                if not frames:
                    report["notes"].append("No video frames extracted. Check that FFmpeg is installed and the file is valid.")
            report["notes"].append("Processing is local to this server. Temporary upload files are deleted after the request.")
            return report
    
        finally:
            _analysis_semaphore.release()
