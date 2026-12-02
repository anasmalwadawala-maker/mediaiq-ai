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
