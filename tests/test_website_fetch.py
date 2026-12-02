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
