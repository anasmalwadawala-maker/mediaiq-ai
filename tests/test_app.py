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


def test_video_frame_extraction_uses_configured_timeout(monkeypatch, tmp_path):
    import app as app_module
    captured = {}

    def fake_run(command, **kwargs):
        captured.update(kwargs)
        raise app_module.subprocess.TimeoutExpired(command, kwargs["timeout"])

    monkeypatch.setattr(app_module.subprocess, "run", fake_run)
    monkeypatch.setattr(app_module, "FFMPEG_TIMEOUT_SECONDS", 7)
    assert app_module.sample_video_frames(tmp_path / "input.mp4", tmp_path) == []
    assert captured["timeout"] == 7
