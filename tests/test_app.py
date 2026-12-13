from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_homepage():
    response = client.get("/")
    assert response.status_code == 200
    assert "MEDIAIQ AI" in response.text
    assert "ORIGINAL TRANSCRIPT" in response.text
    assert "Detected language:" in response.text
    assert "ROMANIZED TRANSCRIPT" in response.text


def test_rejects_unsupported_extension():
    response = client.post("/api/analyze", files={"file": ("payload.exe", b"hello", "application/octet-stream")})
    assert response.status_code == 415


def test_rejects_empty_file():
    response = client.post("/api/analyze", files={"file": ("empty.png", b"", "image/png")})
    assert response.status_code == 400


def test_rejects_image_extension_with_non_image_content():
    response = client.post(
        "/api/analyze",
        files={"file": ("fake.png", b"this is not a PNG image", "image/png")},
    )
    assert response.status_code == 415
    assert "image" in response.json()["detail"].lower()


def test_rejects_audio_extension_with_wrong_container_signature():
    response = client.post(
        "/api/analyze",
        files={"file": ("fake.wav", b"not a wave file", "audio/wav")},
    )
    assert response.status_code == 415
    assert "media extension" in response.json()["detail"]


def test_rejects_image_exceeding_pixel_limit(monkeypatch):
    import io
    from PIL import Image
    buffer = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(buffer, format="PNG")
    monkeypatch.setattr("app.MAX_IMAGE_PIXELS", 100)
    response = client.post(
        "/api/analyze",
        files={"file": ("large.png", buffer.getvalue(), "image/png")},
    )
    assert response.status_code == 415
    assert "dimensions" in response.json()["detail"].lower()


def test_media_duration_probe_parses_duration(monkeypatch, tmp_path):
    import app as app_module
    class Result:
        stdout = '{"duration": 123.5}'
    captured = {}
    def fake_run(command, **kwargs):
        captured["command"] = command
        captured.update(kwargs)
        return Result()
    monkeypatch.setattr(app_module.subprocess, "run", fake_run)
    monkeypatch.setattr(app_module, "FFPROBE_TIMEOUT_SECONDS", 4)
    assert app_module.probe_media_duration(tmp_path / "clip.mp3") == 123.5
    assert captured["timeout"] == 4
    assert captured["command"][0] == app_module.sys.executable
    assert captured["command"][1].endswith("media_probe_worker.py")
    assert captured["env"] == {"PATH": app_module.os.defpath, "LANG": "C", "LC_ALL": "C"}
    assert captured["stdin"] == app_module.subprocess.DEVNULL
    assert captured["close_fds"] is True

def test_media_duration_probe_fails_closed_when_ffprobe_missing(monkeypatch, tmp_path):
    import app as app_module
    def fake_run(command, **kwargs):
        raise FileNotFoundError("ffprobe")
    monkeypatch.setattr(app_module.subprocess, "run", fake_run)
    try:
        app_module.probe_media_duration(tmp_path / "clip.mp3")
    except RuntimeError as exc:
        assert "duration check unavailable" in str(exc)
    else:
        raise AssertionError("Expected fail-closed duration check")


def test_media_duration_probe_rejects_non_finite_duration(monkeypatch, tmp_path):
    import app as app_module
    class Result:
        stdout = "inf"
    monkeypatch.setattr(app_module.subprocess, "run", lambda *args, **kwargs: Result())
    try:
        app_module.probe_media_duration(tmp_path / "clip.mp3")
    except RuntimeError:
        pass
    else:
        raise AssertionError("Expected invalid duration to fail closed")



def test_declared_oversized_request_body_is_rejected_before_multipart_parsing(monkeypatch):
    import app as app_module
    from io import BytesIO
    from PIL import Image

    image_buffer = BytesIO()
    Image.new("RGB", (2, 2), "white").save(image_buffer, format="PNG")
    monkeypatch.setattr(app_module, "MAX_REQUEST_BODY_BYTES", 100)

    response = client.post(
        "/api/analyze",
        files={"file": ("tiny.png", image_buffer.getvalue(), "image/png")},
    )
    assert response.status_code == 413
    assert "request-body limit" in response.json()["detail"]


def test_upload_streams_in_chunks_and_enforces_size_limit(monkeypatch):
    import app as app_module
    from io import BytesIO
    from PIL import Image
    import asyncio
    image_buffer = BytesIO()
    Image.new("RGB", (2, 2), "white").save(image_buffer, format="PNG")
    content = image_buffer.getvalue()
    monkeypatch.setattr(app_module, "MAX_BYTES", 10)
    response = client.post(
        "/api/analyze",
        files={"file": ("tiny.png", content, "image/png")},
    )
    assert response.status_code == 413


def test_upload_streams_valid_image_without_full_read(monkeypatch):
    import app as app_module
    from io import BytesIO
    from PIL import Image
    image_buffer = BytesIO()
    Image.new("RGB", (2, 2), "white").save(image_buffer, format="PNG")
    # Exercise the path-based validator used after chunked temporary-file writes.
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".png") as temporary:
        temporary.write(image_buffer.getvalue())
        temporary.flush()
        app_module._validate_upload_content(".png", app_module.Path(temporary.name))


def test_analysis_returns_busy_before_staging_upload_when_concurrency_limit_reached(monkeypatch):
    import app as app_module
    from io import BytesIO
    from PIL import Image
    image_buffer = BytesIO()
    Image.new("RGB", (2, 2), "white").save(image_buffer, format="PNG")
    monkeypatch.setattr(
        app_module,
        "_validate_upload_content",
        lambda *args: (_ for _ in ()).throw(AssertionError("busy upload must not be staged or validated")),
    )
    assert app_module._analysis_semaphore.acquire(blocking=False)
    try:
        response = client.post("/api/analyze", files={"file": ("tiny.png", image_buffer.getvalue(), "image/png")})
        assert response.status_code == 503
        assert response.headers.get("retry-after") == "15"
    finally:
        app_module._analysis_semaphore.release()


def test_analysis_semaphore_is_released_after_processing(monkeypatch):
    import app as app_module
    from io import BytesIO
    from PIL import Image
    image_buffer = BytesIO()
    Image.new("RGB", (2, 2), "white").save(image_buffer, format="PNG")
    monkeypatch.setattr(app_module, "run_isolated_media_worker", lambda kind, source, output_dir: {"ocr_text": "sample text", "transcript": "", "video_frames_sampled": 0, "notes": []})
    response = client.post("/api/analyze", files={"file": ("tiny.png", image_buffer.getvalue(), "image/png")})
    assert response.status_code == 200
    assert app_module._analysis_semaphore.acquire(blocking=False)
    app_module._analysis_semaphore.release()


def test_worker_runner_returns_structured_result(monkeypatch, tmp_path):
    import app as app_module
    class FakeProcess:
        pid = 12345
        returncode = 0
        def communicate(self, timeout):
            assert timeout == 240
            return ('{"ocr_text":"ok","transcript":"","video_frames_sampled":0,"notes":[]}', None)
    monkeypatch.setattr(app_module.subprocess, "Popen", lambda *args, **kwargs: FakeProcess())
    result = app_module.run_isolated_media_worker("image", tmp_path / "upload.png", tmp_path)
    assert result["ocr_text"] == "ok"


def test_worker_runner_kills_process_group_on_timeout(monkeypatch, tmp_path):
    import app as app_module
    class FakeProcess:
        pid = 12345
        def communicate(self, timeout):
            raise app_module.subprocess.TimeoutExpired("worker", timeout)
        def wait(self):
            self.waited = True
    process = FakeProcess()
    killed = []
    monkeypatch.setattr(app_module.subprocess, "Popen", lambda *args, **kwargs: process)
    monkeypatch.setattr(app_module.os, "killpg", lambda pid, sig: killed.append((pid, sig)))
    try:
        app_module.run_isolated_media_worker("image", tmp_path / "upload.png", tmp_path)
    except RuntimeError as exc:
        assert "execution time limit" in str(exc)
    else:
        raise AssertionError("Expected worker timeout")
    assert killed and process.waited


def test_accepts_webm_and_mkv_ebml_signatures(tmp_path):
    import app as app_module
    signature = bytes.fromhex("1a45dfa3") + b"\x00" * 12
    for suffix in (".webm", ".mkv"):
        path = tmp_path / ("valid" + suffix)
        path.write_bytes(signature)
        app_module._validate_upload_content(suffix, path)


def test_rejects_literal_text_instead_of_ebml_signature(tmp_path):
    import app as app_module
    for suffix in (".webm", ".mkv"):
        path = tmp_path / ("invalid" + suffix)
        path.write_bytes(b"\\x1a\\x45\\xdf\\xa3")
        try:
            app_module._validate_upload_content(suffix, path)
        except ValueError:
            pass
        else:
            raise AssertionError("Expected invalid EBML signature to be rejected")

def test_homepage_contains_asr_benchmark_interface():
    response = client.get("/")
    assert response.status_code == 200
    assert "Compare transcription models" in response.text
    assert 'id="benchmark-reference"' in response.text
    assert 'id="run-benchmark"' in response.text


def test_asr_benchmark_endpoint_ranks_transcripts():
    response = client.post(
        "/api/benchmark/transcriptions",
        json={
            "reference": "नमस्ते दुनिया",
            "hypotheses": {
                "Perfect": "नमस्ते दुनिया",
                "Needs work": "नमस्ते दोस्त",
            },
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["best_model_on_this_sample"] == "Perfect"
    assert payload["models"][0]["wer_percent"] == 0
    assert payload["models"][1]["wer_percent"] > 0
    assert "not saved" in payload["privacy"]


def test_asr_benchmark_rejects_empty_reference():
    response = client.post(
        "/api/benchmark/transcriptions",
        json={"reference": "  ", "hypotheses": {"Model": "some words"}},
    )
    assert response.status_code == 422


def test_asr_benchmark_rejects_oversized_model_transcript():
    response = client.post(
        "/api/benchmark/transcriptions",
        json={"reference": "reference", "hypotheses": {"Model": "x" * 50001}},
    )
    assert response.status_code == 413


def test_asr_benchmark_rejects_duplicate_model_names_case_insensitively():
    response = client.post(
        "/api/benchmark/transcriptions",
        json={"reference": "one two", "hypotheses": {"Whisper": "one two", "whisper": "one"}},
    )
    assert response.status_code == 422
    assert "unique" in response.json()["detail"]
