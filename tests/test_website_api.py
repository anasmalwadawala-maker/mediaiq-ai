import pytest
from fastapi.testclient import TestClient
import app as app_module

client = TestClient(app_module.app)


def test_website_research_requires_url():
    response = client.post("/api/research-website", json={})
    assert response.status_code == 422


def test_website_research_rejects_unsafe_url():
    async def fake_fetch(url):
        raise ValueError("Localhost destinations are not allowed.")

    original = app_module.fetch_public_html
    app_module.fetch_public_html = fake_fetch
    try:
        response = client.post("/api/research-website", json={"url": "http://localhost"})
    finally:
        app_module.fetch_public_html = original
    assert response.status_code == 400
    assert "Localhost" in response.json()["detail"]


def test_website_research_returns_extracted_brief(monkeypatch):
    async def fake_fetch(url):
        assert url == "https://example.com/article"
        return (
            "<html><head><title>Example research</title>"
            "<meta name='description' content='A short description'>"
            "<meta property='article:published_time' content='2026-12-01T10:00:00Z'>"
            "<link rel='canonical' href='/canonical-article'></head>"
            "<body><h1>Overview</h1><p>This is a sufficiently long paragraph "
            "containing useful information for the research summary.</p></body></html>",
            "https://example.com/article",
        )

    monkeypatch.setattr(app_module, "fetch_public_html", fake_fetch)
    response = client.post(
        "/api/research-website",
        json={"url": "https://example.com/article"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Example research"
    assert data["canonical_url"] == "https://example.com/canonical-article"
    assert data["published_date"] == "2026-12-01T10:00:00Z"
    assert data["source_url"] == "https://example.com/article"
    assert data["research_type"].startswith("page extraction")
    assert data["retrieved_at"]
    assert "not independent fact verification" in data["limitations"][0]
