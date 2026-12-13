"""SSRF-conscious single-page public HTML fetcher used by the website research API."""
import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
import aiohttp

MAX_HTML_BYTES = 2 * 1024 * 1024
MAX_ROBOTS_BYTES = 512 * 1024
_USER_AGENT_TOKEN = "MEDIAIQ-AI-Research"
_ALLOWED_TYPES = {"text/html", "application/xhtml+xml"}
_PORTS = {"http": 80, "https": 443}


def validate_public_url(url: str) -> str:
    if not isinstance(url, str) or not url or len(url) > 2048:
        raise ValueError("Provide one valid public website URL.")
    # urlsplit silently strips some ASCII controls, and browsers/proxies can
    # interpret backslashes differently from URL parsers. Reject them before parsing.
    if any(ord(char) <= 0x20 or ord(char) == 0x7f for char in url) or "\\" in url:
        raise ValueError("The website URL contains unsupported control or backslash characters.")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise ValueError("The website URL is malformed.") from exc
    scheme = parts.scheme.lower()
    if scheme not in _PORTS or not parts.hostname:
        raise ValueError("Only absolute HTTP or HTTPS website URLs are allowed.")
    if parts.username is not None or parts.password is not None:
        raise ValueError("URLs containing credentials are not allowed.")
    if port is not None and port != _PORTS[scheme]:
        raise ValueError("Nonstandard website ports are not allowed.")
    try:
        host = parts.hostname.rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise ValueError("The website hostname is invalid.") from exc
    labels = host.split(".")
    if (len(host) > 253 or any(
        not label or len(label) > 63
        or not label[0].isalnum() or not label[-1].isalnum()
        or any(not (char.isalnum() or char == "-") for char in label)
        for label in labels
    )):
        raise ValueError("The website hostname is invalid.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("IP-address URLs are not supported; use a public domain.")
    if not host or host == "localhost" or host.endswith(".localhost"):
        raise ValueError("Localhost destinations are not allowed.")
    return parts._replace(fragment="", netloc=host + (f":{port}" if port else "")).geturl()


class PublicOnlyResolver(aiohttp.abc.AbstractResolver):
    """Validate DNS answers and return those exact addresses for the connection."""
    async def resolve(self, host, port=0, family=socket.AF_UNSPEC):
        answers = await asyncio.get_running_loop().getaddrinfo(
            host, port, family=family, type=socket.SOCK_STREAM
        )
        vetted, seen = [], set()
        for answer_family, _, proto, _, sockaddr in answers:
            address = sockaddr[0]
            if "%" in address:
                raise OSError("Scoped IP addresses are not allowed.")
            ip = ipaddress.ip_address(address)
            # IPv4-mapped IPv6 addresses must be judged by their embedded IPv4
            # address. Multicast is explicitly excluded because some Python
            # versions classify multicast ranges as globally scoped.
            effective_ip = (ip.ipv4_mapped or ip) if isinstance(ip, ipaddress.IPv6Address) else ip
            if not effective_ip.is_global or effective_ip.is_multicast:
                raise OSError("The website domain resolves to a non-public IP address.")
            key = (answer_family, address)
            if key in seen:
                continue
            seen.add(key)
            vetted.append({
                "hostname": host, "host": address, "port": port,
                "family": answer_family, "proto": proto,
                "flags": socket.AI_NUMERICHOST,
            })
        if not vetted:
            raise OSError("The website domain did not resolve to a public IP address.")
        return vetted

    async def close(self):
        return None


async def _robots_permits(session, safe_url: str) -> bool:
    """Fail closed when robots policy cannot be safely established."""
    parts = urlsplit(safe_url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    try:
        async with session.get(
            robots_url, allow_redirects=False, max_redirects=0
        ) as response:
            if 300 <= response.status < 400:
                raise ValueError("The website redirects its robots.txt; access was blocked.")
            if response.status in {401, 403, 408, 429} or response.status >= 500:
                raise ValueError("The website's robots.txt policy could not be confirmed; access was blocked.")
            if response.status in {404, 410}:
                return True
            if 400 <= response.status < 500:
                return True
            if response.status != 200:
                raise ValueError("The website's robots.txt policy could not be confirmed; access was blocked.")
            declared = response.content_length
            if declared is not None and declared > MAX_ROBOTS_BYTES:
                raise ValueError("The website's robots.txt exceeds the 512 KB limit.")
            chunks, total = [], 0
            async for chunk in response.content.iter_chunked(16384):
                total += len(chunk)
                if total > MAX_ROBOTS_BYTES:
                    raise ValueError("The website's robots.txt exceeds the 512 KB limit.")
                chunks.append(chunk)
            text = b"".join(chunks).decode("utf-8", errors="replace")
    except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
        raise ValueError("Could not safely check the website's robots.txt; access was blocked.") from exc

    parser = RobotFileParser()
    parser.set_url(robots_url)
    parser.parse(text.splitlines())
    return parser.can_fetch(_USER_AGENT_TOKEN, safe_url)


async def fetch_public_html(url: str) -> tuple[str, str]:
    safe_url = validate_public_url(url)
    timeout = aiohttp.ClientTimeout(total=12, connect=5, sock_read=7)
    connector = aiohttp.TCPConnector(
        resolver=PublicOnlyResolver(), use_dns_cache=False, limit=1
    )
    async with aiohttp.ClientSession(
        connector=connector, timeout=timeout, trust_env=False,
        auto_decompress=True,
        headers={"User-Agent": "MEDIAIQ-AI-Research/0.1"},
    ) as session:
        if not await _robots_permits(session, safe_url):
            raise ValueError("The website's robots.txt disallows this page.")
        async with session.get(safe_url, allow_redirects=False, max_redirects=0) as response:
            if 300 <= response.status < 400:
                raise ValueError("Redirects are disabled for safety.")
            if response.status != 200:
                raise ValueError(f"The website returned HTTP {response.status}.")
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            if content_type not in _ALLOWED_TYPES:
                raise ValueError("The URL did not return an HTML page.")
            if response.content_length is not None and response.content_length > MAX_HTML_BYTES:
                raise ValueError("The webpage is larger than the 2 MB limit.")
            chunks, total = [], 0
            async for chunk in response.content.iter_chunked(65536):
                total += len(chunk)
                if total > MAX_HTML_BYTES:
                    raise ValueError("The webpage is larger than the 2 MB limit.")
                chunks.append(chunk)
            raw = b"".join(chunks)
            encoding = response.charset or "utf-8"
            try:
                html = raw.decode(encoding, errors="replace")
            except LookupError:
                html = raw.decode("utf-8", errors="replace")
            return html, str(response.url)
