import asyncio
import socket
import pytest
from website_fetch import PublicOnlyResolver, validate_public_url


@pytest.mark.parametrize("url", [
    "file:///etc/passwd", "ftp://example.com", "http://localhost/",
    "http://x.localhost/", "http://127.0.0.1/", "http://[::1]/",
    "http://u:p@example.com/", "http://example.com:8080/",
    "https://example.com:8443/", "not-a-url",
    "https://example.com\t.evil.com/", "https://example.com\n.evil.com/",
    "https://example.com\\@127.0.0.1/", "https://example.com\\evil.test/",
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
    def __init__(self, status=200, content_type="text/html", body=b"<title>Example</title>", content_length=False):
        self.status = status
        self.headers = {"Content-Type": content_type}
        self.content_length = len(body) if content_length is False else content_length
        self.content = FakeContent(body)
        self.charset = "utf-8"
        self.url = "https://example.com/"

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    def get(self, url, **kwargs):
        self.requests.append((url, kwargs))
        return self.responses.pop(0)


def patch_transport(monkeypatch, response, robots=None):
    robots_response = robots or FakeResponse(status=404, content_type="text/plain", body=b"")
    session = FakeSession([robots_response, response])
    monkeypatch.setattr(website_fetch.aiohttp, "TCPConnector", lambda **kwargs: object())
    monkeypatch.setattr(website_fetch.aiohttp, "ClientSession", lambda **kwargs: session)
    return session


@pytest.mark.asyncio
async def test_fetcher_disables_redirects(monkeypatch):
    session = patch_transport(monkeypatch, FakeResponse(status=302))
    with pytest.raises(ValueError, match="Redirects are disabled"):
        await website_fetch.fetch_public_html("https://example.com/")
    assert session.requests[-1][1]["allow_redirects"] is False
    assert session.requests[-1][1]["max_redirects"] == 0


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



@pytest.mark.asyncio
async def test_fetcher_blocks_page_disallowed_by_robots_txt(monkeypatch):
    robots = FakeResponse(
        status=200, content_type="text/plain",
        body=b"User-agent: *\nDisallow: /private"
    )
    page = FakeResponse(body=b"<title>Should not be fetched</title>")
    session = patch_transport(monkeypatch, page, robots=robots)
    with pytest.raises(ValueError, match="robots.txt disallows"):
        await website_fetch.fetch_public_html("https://example.com/private/page")
    assert len(session.requests) == 1
    assert session.requests[0][0] == "https://example.com/robots.txt"


@pytest.mark.asyncio
async def test_fetcher_allows_page_permitted_by_robots_txt(monkeypatch):
    robots = FakeResponse(
        status=200, content_type="text/plain",
        body=b"User-agent: *\nDisallow: /private\nAllow: /public"
    )
    page = FakeResponse(body=b"<title>Allowed</title>")
    session = patch_transport(monkeypatch, page, robots=robots)
    html, source = await website_fetch.fetch_public_html("https://example.com/public/page")
    assert html == "<title>Allowed</title>"
    assert source == "https://example.com/"
    assert len(session.requests) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [301, 403, 408, 429, 503])
async def test_fetcher_fails_closed_when_robots_policy_is_unavailable(monkeypatch, status):
    robots = FakeResponse(status=status, content_type="text/plain", body=b"")
    page = FakeResponse(body=b"<title>Must not be fetched</title>")
    session = patch_transport(monkeypatch, page, robots=robots)
    with pytest.raises(ValueError, match="robots.txt"):
        await website_fetch.fetch_public_html("https://example.com/article")
    assert len(session.requests) == 1


@pytest.mark.asyncio
async def test_fetcher_allows_missing_robots_file(monkeypatch):
    page = FakeResponse(body=b"<title>Allowed without robots file</title>")
    session = patch_transport(monkeypatch, page, robots=FakeResponse(status=404, content_type="text/plain", body=b""))
    html, _ = await website_fetch.fetch_public_html("https://example.com/article")
    assert "Allowed without robots file" in html
    assert len(session.requests) == 2


@pytest.mark.asyncio
async def test_fetcher_rejects_oversized_robots_file(monkeypatch):
    robots = FakeResponse(
        status=200, content_type="text/plain",
        body=b"x" * (website_fetch.MAX_ROBOTS_BYTES + 1)
    )
    page = FakeResponse(body=b"<title>Must not be fetched</title>")
    session = patch_transport(monkeypatch, page, robots=robots)
    with pytest.raises(ValueError, match="512 KB"):
        await website_fetch.fetch_public_html("https://example.com/article")
    assert len(session.requests) == 1



@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [asyncio.TimeoutError(), website_fetch.aiohttp.ClientConnectionError()])
async def test_fetcher_fails_closed_on_robots_network_errors(monkeypatch, failure):
    class BrokenSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        def get(self, url, **kwargs):
            raise failure

    monkeypatch.setattr(website_fetch.aiohttp, "TCPConnector", lambda **kwargs: object())
    monkeypatch.setattr(website_fetch.aiohttp, "ClientSession", lambda **kwargs: BrokenSession())
    with pytest.raises(ValueError, match="robots.txt"):
        await website_fetch.fetch_public_html("https://example.com/article")


@pytest.mark.asyncio
async def test_fetcher_falls_back_to_utf8_for_unknown_charset(monkeypatch):
    page = FakeResponse(body="<title>Café</title>".encode("utf-8"))
    page.charset = "unknown-charset-name"
    patch_transport(monkeypatch, page)
    html, _ = await website_fetch.fetch_public_html("https://example.com/article")
    assert "Café" in html
