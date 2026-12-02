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


def test_website_research_rate_limit_returns_429(monkeypatch):
    monkeypatch.setattr(app_module, "_allow_website_request", lambda _ip: False)

    async def should_not_fetch(_url):
        pytest.fail("Fetcher must not run when the request is rate-limited")

    monkeypatch.setattr(app_module, "fetch_public_html", should_not_fetch)
    response = client.post(
        "/api/research-website",
        json={"url": "https://example.com/article"},
    )
    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"


def test_website_research_rejects_overlong_url():
    response = client.post(
        "/api/research-website",
        json={"url": "https://example.com/" + ("a" * 2100)},
    )
    assert response.status_code == 422


def test_process_local_rate_limiter_enforces_window_and_client_isolation():
    limiter = app_module._website_request_times
    limiter.clear()
    try:
        for _ in range(app_module._WEBSITE_RATE_MAX_REQUESTS):
            assert app_module._allow_website_request("192.0.2.10", now=100.0)
        assert not app_module._allow_website_request("192.0.2.10", now=100.0)

        # A separate client has its own bucket.
        assert app_module._allow_website_request("192.0.2.11", now=100.0)

        # Entries at the exact 60-second cutoff expire.
        assert app_module._allow_website_request("192.0.2.10", now=160.0)
    finally:
        limiter.clear()


def test_compare_sources_rejects_same_hostname(monkeypatch):
    monkeypatch.setattr(app_module, "_allow_website_request", lambda _ip: True)
    response = client.post("/api/compare-sources", json={
        "source_urls": ["https://example.com/a", "https://example.com/b"]
    })
    assert response.status_code == 422


def test_compare_sources_returns_attributed_text_comparison(monkeypatch):
    monkeypatch.setattr(app_module, "_allow_website_request", lambda _ip: True)
    async def fake_fetch(url):
        if "alpha.example" in url:
            return "<p>The city programme created 120 new jobs during 2025.</p>", url
        return "<p>The city programme created 120 new jobs during 2025.</p>", url
    monkeypatch.setattr(app_module, "fetch_public_html", fake_fetch)
    response = client.post("/api/compare-sources", json={
        "source_urls": ["https://alpha.example/a", "https://beta.example/b"]
    })
    assert response.status_code == 200
    data = response.json()
    assert len(data["sources"]) == 2
    assert len(data["comparison"]) == 2
    assert "not independent fact verification" in data["research_type"]
    assert data["comparison"][0]["textual_matches"][0]["source_url"] == "https://beta.example/b"


def test_compare_sources_rejects_more_than_three_urls():
    response = client.post("/api/compare-sources", json={
        "source_urls": [
            "https://one.example/a", "https://two.example/b",
            "https://three.example/c", "https://four.example/d"
        ]
    })
    assert response.status_code == 422


def test_compare_sources_rejects_unsafe_source_before_fetch(monkeypatch):
    monkeypatch.setattr(app_module, "_allow_website_request", lambda _ip: True)
    async def should_not_fetch(_url):
        pytest.fail("Unsafe source must be rejected before network fetch")
    monkeypatch.setattr(app_module, "fetch_public_html", should_not_fetch)
    response = client.post("/api/compare-sources", json={
        "source_urls": ["http://127.0.0.1/", "https://public.example/article"]
    })
    assert response.status_code == 400


def test_compare_sources_respects_rate_limit(monkeypatch):
    monkeypatch.setattr(app_module, "_allow_website_request", lambda _ip: False)
    async def should_not_fetch(_url):
        pytest.fail("Fetcher must not run when request is rate-limited")
    monkeypatch.setattr(app_module, "fetch_public_html", should_not_fetch)
    response = client.post("/api/compare-sources", json={
        "source_urls": ["https://alpha.example/a", "https://beta.example/b"]
    })
    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"



def test_compare_sources_returns_numeric_comparison(monkeypatch):
    monkeypatch.setattr(app_module, "_allow_website_request", lambda _ip: True)

    async def fake_fetch(url):
        if "alpha.example" in url:
            body = "<p>The report recorded revenue of 120 million USD in 2025.</p>"
        else:
            body = "<p>The report recorded revenue of 150 million USD in 2025.</p>"
        return body, url

    monkeypatch.setattr(app_module, "fetch_public_html", fake_fetch)
    response = client.post("/api/compare-sources", json={
        "source_urls": ["https://alpha.example/a", "https://beta.example/b"]
    })
    assert response.status_code == 200
    data = response.json()
    assert data["numeric_comparison"]
    assert data["numeric_comparison"][0]["status"] == "potential_numeric_discrepancy"
    assert data["numeric_comparison"][0]["source_a"]["url"] == "https://alpha.example/a"
    assert "does not establish which value is correct" in data["numeric_comparison"][0]["interpretation"]



def test_compare_sources_exposes_duplicate_overlap_and_period_aware_numeric_results(monkeypatch):
    monkeypatch.setattr(app_module, "_allow_website_request", lambda _ip: True)

    async def fake_fetch(url):
        if "alpha.example" in url:
            body = "<p>The report recorded revenue of 120 million USD in Q1 2025.</p><p>The regional development programme created thousands of new employment opportunities across the district.</p>"
        else:
            body = "<p>The report recorded revenue of 150 million USD in Q2 2025.</p><p>The regional development programme created thousands of new employment opportunities across the district.</p>"
        return body, url

    monkeypatch.setattr(app_module, "fetch_public_html", fake_fetch)
    response = client.post("/api/compare-sources", json={
        "source_urls": ["https://alpha.example/a", "https://beta.example/b"]
    })
    assert response.status_code == 200
    data = response.json()
    assert data["source_overlap"]
    assert data["source_overlap"][0]["status"] == "near_duplicate_extracted_text"
    assert data["numeric_comparison"]
    assert all(item["status"] == "not_directly_comparable" for item in data["numeric_comparison"])
