from pathlib import Path
from tempfile import TemporaryDirectory
import os
import sys
import json
import signal
import subprocess
from datetime import datetime, timezone
from collections import defaultdict, deque
from threading import BoundedSemaphore, Lock
import time
import math

from website_fetch import fetch_public_html, validate_public_url
from website_research import extract_page_research, compare_source_briefs, detect_source_overlap
from numeric_evidence import compare_numeric_evidence
from asr_benchmark import compare_models

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

APP_DIR = Path(__file__).parent
MAX_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(100 * 1024 * 1024)))
# Includes multipart boundaries/headers in addition to the configured file limit.
MAX_REQUEST_BODY_BYTES = int(os.getenv("MAX_REQUEST_BODY_BYTES", str(MAX_BYTES + 1024 * 1024)))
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


@app.middleware("http")
async def enforce_declared_media_request_size(request: Request, call_next):
    """Reject oversized declared multipart bodies before FastAPI parses uploads.

    Content-Length checks are defense in depth only. Chunked/unknown-length
    bodies must also be capped by the ASGI server or reverse proxy.
    """
    if request.method == "POST" and request.url.path == "/api/analyze":
        declared_length = request.headers.get("content-length")
        if declared_length is not None:
            try:
                body_length = int(declared_length)
            except ValueError:
                return JSONResponse(
                    status_code=400,
                    content={"detail": "Invalid Content-Length header."},
                )
            if body_length < 0 or body_length > MAX_REQUEST_BODY_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Upload request exceeds the configured request-body limit."},
                )
    return await call_next(request)

# Process-local guardrail: production deployments need a shared/edge rate limiter.
_WEBSITE_RATE_WINDOW_SECONDS = 60
_WEBSITE_RATE_MAX_REQUESTS = 5
_website_request_times = defaultdict(deque)
_website_rate_lock = Lock()


class WebsiteResearchRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


class SourceComparisonRequest(BaseModel):
    source_urls: list[str] = Field(min_length=2, max_length=3)


class ASRBenchmarkRequest(BaseModel):
    reference: str = Field(min_length=1, max_length=50000)
    hypotheses: dict[str, str] = Field(min_length=1, max_length=5)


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
        ".webm": lambda b: b.startswith(b"\x1a\x45\xdf\xa3"),
        ".mkv": lambda b: b.startswith(b"\x1a\x45\xdf\xa3"),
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


@app.post("/api/benchmark/transcriptions")
async def benchmark_transcriptions(payload: ASRBenchmarkRequest):
    """Compare user-supplied transcript text in memory; no audio or text is stored."""
    if len(payload.reference) > 50000:
        raise HTTPException(status_code=413, detail="Reference transcript exceeds 50,000 characters.")
    if not 1 <= len(payload.hypotheses) <= 5:
        raise HTTPException(status_code=422, detail="Provide between one and five model transcripts.")
    if any(not name.strip() or len(name) > 60 for name in payload.hypotheses):
        raise HTTPException(status_code=422, detail="Model names must contain 1–60 characters.")
    normalized_names = [name.strip().casefold() for name in payload.hypotheses]
    if len(set(normalized_names)) != len(normalized_names):
        raise HTTPException(status_code=422, detail="Model names must be unique.")
    if any(not isinstance(value, str) or len(value) > 50000 for value in payload.hypotheses.values()):
        raise HTTPException(status_code=413, detail="Each model transcript must be at most 50,000 characters.")
    try:
        result = compare_models(payload.reference, payload.hypotheses)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    result["research_type"] = "user-provided transcript comparison; no audio inference"
    result["privacy"] = "Text is processed in memory for this request and is not saved by this endpoint."
    return result


def probe_media_duration(path: Path) -> float:
    """Run ffprobe in a separate resource-limited child process; fail closed."""
    probe_script = Path(__file__).with_name("media_probe_worker.py")
    probe_env = {"PATH": os.defpath, "LANG": "C", "LC_ALL": "C"}
    if os.getenv("FFPROBE_PATH"):
        probe_env["FFPROBE_PATH"] = os.environ["FFPROBE_PATH"]
    try:
        result = subprocess.run(
            [sys.executable, str(probe_script), str(path)],
            check=True, timeout=FFPROBE_TIMEOUT_SECONDS,
            capture_output=True, text=True, env=probe_env,
            stdin=subprocess.DEVNULL, close_fds=True,
        )
        payload = json.loads(result.stdout)
        duration = float(payload["duration"])
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("Media duration could not be determined.")
        return duration
    except (FileNotFoundError, subprocess.SubprocessError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Media duration check unavailable; install FFmpeg/ffprobe and retry.") from exc

def run_isolated_media_worker(kind: str, source: Path, output_dir: Path) -> dict:
    """Run OCR/transcription in a resource-limited child process."""
    if os.name != "posix":
        raise RuntimeError("Isolated media processing is unavailable on this platform.")
    worker_script = Path(__file__).with_name("media_worker.py")
    command = [sys.executable, str(worker_script), "--kind", kind, "--source", str(source), "--output-dir", str(output_dir)]
    timeout = int(os.getenv("WORKER_TIMEOUT_SECONDS", "240"))
    allowed_env_keys = ("PATH", "LANG", "LC_ALL", "WHISPER_MODEL", "FFMPEG_PATH", "FFMPEG_TIMEOUT_SECONDS", "WORKER_CPU_SECONDS", "WORKER_MEMORY_BYTES", "WORKER_FILE_BYTES", "HF_HOME", "XDG_CACHE_HOME")
    worker_env = {key: os.environ[key] for key in allowed_env_keys if key in os.environ}
    worker_env.setdefault("PATH", os.defpath)
    worker_env["OMP_NUM_THREADS"] = "2"
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True, close_fds=True, cwd=str(output_dir), env=worker_env)
    try:
        stdout, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
        raise RuntimeError("Media worker exceeded its execution time limit.")
    if process.returncode != 0:
        raise RuntimeError("Media worker failed to process this file.")
    if len(stdout.encode("utf-8")) > 256 * 1024:
        raise RuntimeError("Media worker output exceeded the response size limit.")
    try:
        result = json.loads(stdout)
    except (TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Media worker returned an invalid result.") from exc
    if not isinstance(result, dict) or "error" in result:
        raise RuntimeError("Media worker returned an unsuccessful result.")
    return result


@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        await file.close()
        raise HTTPException(status_code=415, detail="Unsupported file type.")
    kind = ALLOWED[suffix]

    # Reserve analysis capacity before copying the parsed upload into our own
    # temporary workspace. This avoids extra disk I/O for requests rejected as busy.
    if not _analysis_semaphore.acquire(blocking=False):
        await file.close()
        raise HTTPException(
            status_code=503,
            detail="Media analysis is busy. Please retry shortly.",
            headers={"Retry-After": "15"},
        )

    try:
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
                            raise HTTPException(
                                status_code=413,
                                detail=f"File exceeds {MAX_BYTES // (1024 * 1024)} MB limit.",
                            )
                        destination.write(chunk)
            finally:
                await file.close()

            if total_bytes == 0:
                raise HTTPException(status_code=400, detail="The uploaded file is empty.")
            try:
                _validate_upload_content(suffix, source)
            except ValueError as exc:
                raise HTTPException(status_code=415, detail=str(exc)) from exc

            report = {
                "filename": Path(file.filename or "upload").name,
                "type": kind,
                "size_bytes": total_bytes,
                "ocr_text": "",
                "transcript": "",
                "video_frames_sampled": 0,
                "notes": [],
            }
            if kind in {"audio", "video"}:
                try:
                    duration = probe_media_duration(source)
                except RuntimeError as exc:
                    raise HTTPException(status_code=503, detail=str(exc)) from exc
                if duration > MAX_MEDIA_DURATION_SECONDS:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Media exceeds the {MAX_MEDIA_DURATION_SECONDS // 60}-minute duration limit.",
                    )
                report["duration_seconds"] = round(duration, 2)

            try:
                worker_result = run_isolated_media_worker(kind, source, root)
            except RuntimeError as exc:
                raise HTTPException(
                    status_code=503,
                    detail="Media processing is temporarily unavailable. Please retry.",
                ) from exc
            report.update(worker_result)
            report["notes"].append(
                "Processing is local to this server. Temporary upload files are deleted after the request."
            )
            return report
    finally:
        _analysis_semaphore.release()
