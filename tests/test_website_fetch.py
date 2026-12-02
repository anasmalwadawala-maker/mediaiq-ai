import asyncio
import socket
import pytest
from website_fetch import PublicOnlyResolver, validate_public_url


@pytest.mark.parametrize("url", [
    "file:///etc/passwd", "ftp://example.com", "http://localhost/",
    "http://x.localhost/", "http://127.0.0.1/", "http://[::1]/",
    "http://u:p@example.com/", "http://example.com:8080/",
    "https://example.com:8443/", "not-a-url",
])
def test_rejects_unsafe_urls(url):
    with pytest.raises(ValueError):
        validate_public_url(url)


def test_accepts_domain_and_removes_fragment():
    assert validate_public_url("https://Example.com/path?q=1#x") == "https://example.com/path?q=1"


class FakeLoop:
    def __init__(self, answers):
        self.answers = answers

    async def getaddrinfo(self, *args, **kwargs):
        return self.answers


def answer(ip, family=socket.AF_INET):
    return (family, socket.SOCK_STREAM, 6, "", (ip, 443))


@pytest.mark.asyncio
async def test_resolver_pins_vetted_public_answer(monkeypatch):
    monkeypatch.setattr(asyncio, "get_running_loop", lambda: FakeLoop([answer("93.184.216.34")]))
    result = await PublicOnlyResolver().resolve("example.com", 443)
    assert result[0]["host"] == "93.184.216.34"


@pytest.mark.asyncio
@pytest.mark.parametrize("ip", [
    "127.0.0.1", "10.0.0.1", "172.16.0.1", "192.168.1.1",
    "169.254.169.254", "::1", "fc00::1", "fe80::1", "224.0.0.1",
    "0.0.0.0", "::ffff:127.0.0.1",
])
async def test_resolver_rejects_non_public_addresses(monkeypatch, ip):
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    monkeypatch.setattr(asyncio, "get_running_loop", lambda: FakeLoop([answer(ip, family)]))
    with pytest.raises(OSError):
        await PublicOnlyResolver().resolve("evil.example", 443)


@pytest.mark.asyncio
async def test_resolver_rejects_mixed_public_and_private_answers(monkeypatch):
    monkeypatch.setattr(asyncio, "get_running_loop", lambda: FakeLoop([
        answer("93.184.216.34"), answer("127.0.0.1")
    ]))
    with pytest.raises(OSError):
        await PublicOnlyResolver().resolve("mixed.example", 443)


@pytest.mark.parametrize("url", [
    "https://-bad.example/",
    "https://bad-.example/",
    "https://bad..example/",
    "https://example.com./",
])
def test_hostname_validation(url):
    if url.endswith("example.com./"):
        assert validate_public_url(url) == "https://example.com/"
    else:
        with pytest.raises(ValueError):
            validate_public_url(url)


# Transport-level tests use mocked aiohttp sessions; they never access the public internet.
import website_fetch


class FakeContent:
    def __init__(self, body):
        self.body = body

    async def iter_chunked(self, size):
        for offset in range(0, len(self.body), size):
            yield self.body[offset:offset + size]


class FakeResponse:
    def __init__(self, status=200, content_type="text/html", body=b"<title>Example</title>", content_length=None):
        self.status = status
        self.headers = {"Content-Type": content_type}
        self.content_length = content_length if content_length is not None else len(body)
        self.content = FakeContent(body)
        self.charset = "utf-8"
        self.url = "https://example.com/"

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.request_options = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    def get(self, url, **kwargs):
        self.request_options = (url, kwargs)
        return self.response


def patch_transport(monkeypatch, response):
    session = FakeSession(response)
    monkeypatch.setattr(website_fetch.aiohttp, "TCPConnector", lambda **kwargs: object())
    monkeypatch.setattr(website_fetch.aiohttp, "ClientSession", lambda **kwargs: session)
    return session


@pytest.mark.asyncio
async def test_fetcher_disables_redirects(monkeypatch):
    session = patch_transport(monkeypatch, FakeResponse(status=302))
    with pytest.raises(ValueError, match="Redirects are disabled"):
        await website_fetch.fetch_public_html("https://example.com/")
    assert session.request_options[1]["allow_redirects"] is False
    assert session.request_options[1]["max_redirects"] == 0


@pytest.mark.asyncio
async def test_fetcher_rejects_non_html_content(monkeypatch):
    patch_transport(monkeypatch, FakeResponse(content_type="application/pdf"))
    with pytest.raises(ValueError, match="did not return an HTML page"):
        await website_fetch.fetch_public_html("https://example.com/")


@pytest.mark.asyncio
async def test_fetcher_rejects_non_200_status(monkeypatch):
    patch_transport(monkeypatch, FakeResponse(status=503))
    with pytest.raises(ValueError, match="HTTP 503"):
        await website_fetch.fetch_public_html("https://example.com/")


@pytest.mark.asyncio
async def test_fetcher_rejects_declared_oversize_body(monkeypatch):
    patch_transport(monkeypatch, FakeResponse(content_length=website_fetch.MAX_HTML_BYTES + 1))
    with pytest.raises(ValueError, match="2 MB limit"):
        await website_fetch.fetch_public_html("https://example.com/")


@pytest.mark.asyncio
async def test_fetcher_rejects_streamed_oversize_body(monkeypatch):
    body = b"x" * (website_fetch.MAX_HTML_BYTES + 1)
    patch_transport(monkeypatch, FakeResponse(body=body, content_length=None))
    with pytest.raises(ValueError, match="2 MB limit"):
        await website_fetch.fetch_public_html("https://example.com/")


@pytest.mark.asyncio
async def test_fetcher_returns_html_and_source_url(monkeypatch):
    patch_transport(monkeypatch, FakeResponse(body=b"<title>Safe page</title>"))
    html, source_url = await website_fetch.fetch_public_html("https://example.com/")
    assert html == "<title>Safe page</title>"
    assert source_url == "https://example.com/"
