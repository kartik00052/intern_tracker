import asyncio
import ipaddress
import random
import socket
from dataclasses import dataclass
from typing import Self
from urllib.parse import urljoin, urlparse

import httpx
import orjson
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from app.core.config import settings

ALLOWED_SCHEMES = frozenset({"http", "https"})
BLOCKED_NETWORKS = tuple(
    ipaddress.ip_network(network)
    for network in (
        "0.0.0.0/8",
        "10.0.0.0/8",
        "100.64.0.0/10",
        "127.0.0.0/8",
        "169.254.0.0/16",
        "172.16.0.0/12",
        "192.0.0.0/24",
        "192.168.0.0/16",
        "198.18.0.0/15",
        "224.0.0.0/4",
        "::1/128",
        "fc00::/7",
        "fe80::/10",
        "::ffff:0:0/96",
    )
)
BLOCKED_HOSTS = frozenset({"localhost", "metadata", "metadata.google.internal"})


class SafeHTTPError(Exception):
    pass


class BlockedURLError(SafeHTTPError):
    pass


class ResponseTooLargeError(SafeHTTPError):
    pass


class TooManyRedirectsError(SafeHTTPError):
    pass


class TransientHTTPError(SafeHTTPError):
    pass


@dataclass
class SafeResponse:
    status_code: int
    url: str
    content: bytes
    headers: dict[str, str]

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", errors="replace")

    def json(self) -> object:
        return orjson.loads(self.content)


class DomainRateLimiter:
    def __init__(self, rate_per_second: float) -> None:
        self._interval = 1.0 / rate_per_second if rate_per_second > 0 else 0.0
        self._last: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def wait(self, domain: str) -> None:
        if not self._interval:
            return
        lock = self._locks.setdefault(domain, asyncio.Lock())
        async with lock:
            now = asyncio.get_running_loop().time()
            wait_for = self._last.get(domain, 0.0) + self._interval - now
            if wait_for > 0:
                await asyncio.sleep(wait_for + random.uniform(0.0, 0.05))
            self._last[domain] = asyncio.get_running_loop().time()


def validate_url(url: str, resolve: bool = True) -> str:
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise BlockedURLError(f"scheme not allowed: {parsed.scheme}")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise BlockedURLError("URL has no host")
    if host in BLOCKED_HOSTS or host.endswith(".localhost"):
        raise BlockedURLError(f"host not allowed: {host}")
    if parsed.username or parsed.password:
        raise BlockedURLError("credentials in URL are not allowed")
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        if any(literal in network for network in BLOCKED_NETWORKS):
            raise BlockedURLError(f"resolved IP not allowed for {host}: {literal}")
        return url
    if resolve:
        try:
            resolved = socket.getaddrinfo(
                host, parsed.port or (443 if parsed.scheme == "https" else 80)
            )
        except OSError as exc:
            raise BlockedURLError(f"DNS resolution failed for {host}: {exc}") from exc
        for entry in resolved:
            address = ipaddress.ip_address(entry[4][0])
            if any(address in network for network in BLOCKED_NETWORKS):
                raise BlockedURLError(f"resolved IP not allowed for {host}: {address}")
    return url


class SafeHTTPClient:
    def __init__(
        self,
        rate_per_second: float | None = None,
        timeout: float | None = None,
        max_bytes: int | None = None,
        max_redirects: int | None = None,
    ) -> None:
        self._timeout = (
            timeout if timeout is not None else settings.CRAWLER_REQUEST_TIMEOUT_SECONDS
        )
        self._max_bytes = (
            max_bytes if max_bytes is not None else settings.CRAWLER_MAX_RESPONSE_BYTES
        )
        self._max_redirects = (
            max_redirects
            if max_redirects is not None
            else settings.CRAWLER_MAX_REDIRECTS
        )
        self._limiter = DomainRateLimiter(
            rate_per_second
            if rate_per_second is not None
            else settings.CRAWLER_RATE_LIMIT_PER_DOMAIN
        )
        self._client = httpx.AsyncClient(
            headers={"User-Agent": settings.CRAWLER_USER_AGENT},
            follow_redirects=False,
            timeout=httpx.Timeout(self._timeout),
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

    async def close(self) -> None:
        await self._client.aclose()

    async def get(self, url: str, params: dict[str, str] | None = None) -> SafeResponse:
        target = str(httpx.URL(url).copy_merge_params(params or {})) if params else url
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(3),
            wait=wait_exponential_jitter(multiplier=0.05, max=1.0),
            retry=retry_if_exception_type((httpx.TimeoutException, TransientHTTPError)),
            reraise=True,
        ):
            with attempt:
                return await self._get_once(target)
        raise RuntimeError("unreachable")

    async def _get_once(self, url: str) -> SafeResponse:
        current = validate_url(url)
        for _ in range(self._max_redirects + 1):
            parsed = urlparse(current)
            await self._limiter.wait(parsed.hostname or parsed.netloc)
            async with self._client.stream("GET", current) as stream:
                if stream.status_code in {301, 302, 303, 307, 308}:
                    location = stream.headers.get("location")
                    if not location:
                        raise SafeHTTPError(f"redirect without Location from {current}")
                    current = validate_url(urljoin(current, location))
                    continue
                if stream.status_code == 429 or 500 <= stream.status_code < 600:
                    raise TransientHTTPError(
                        f"HTTP {stream.status_code} from {current}"
                    )
                chunks: list[bytes] = []
                size = 0
                async for chunk in stream.aiter_bytes():
                    size += len(chunk)
                    if size > self._max_bytes:
                        raise ResponseTooLargeError(
                            f"response exceeded {self._max_bytes} bytes"
                        )
                    chunks.append(chunk)
                return SafeResponse(
                    status_code=stream.status_code,
                    url=str(stream.url),
                    content=b"".join(chunks),
                    headers=dict(stream.headers),
                )
        raise TooManyRedirectsError(f"more than {self._max_redirects} redirects")
