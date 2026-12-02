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
