import asyncio
import socket

import httpx
import pytest
import respx

from app.utils.safe_http import (
    BlockedURLError,
    DomainRateLimiter,
    ResponseTooLargeError,
    SafeHTTPClient,
    SafeHTTPError,
    TransientHTTPError,
    validate_url,
)

PUBLIC_IP = "93.184.216.34"


def public_dns(host: str, port: int | None = None, **kwargs: object) -> list[tuple]:
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (PUBLIC_IP, port or 443))]


@pytest.fixture(autouse=True)
def patch_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.utils.safe_http.socket.getaddrinfo", public_dns)


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/jobs",
        "file:///etc/passwd",
        "http://localhost/jobs",
        "http://169.254.169.254/latest/meta-data",
    ],
)
def test_scheme_and_host_guards(url: str) -> None:
    with pytest.raises(BlockedURLError):
        validate_url(url)


def test_private_literal_ip_blocked() -> None:
    with pytest.raises(BlockedURLError):
        validate_url("https://192.168.1.10/jobs")


def test_dns_resolution_rebinding_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.utils.safe_http.socket.getaddrinfo",
        lambda host, port, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.1.2.3", port or 443))
        ],
    )
    with pytest.raises(BlockedURLError, match="10.1.2.3"):
        validate_url("https://boards-api.greenhouse.io/v1/boards/acme/jobs")


def test_public_url_allowed() -> None:
    assert validate_url(
        "https://boards-api.greenhouse.io/v1/boards/acme/jobs"
    ).endswith("/jobs")


@pytest.mark.asyncio
async def test_get_json_with_honest_user_agent(respx_mock: respx.MockRouter) -> None:
    route = respx_mock.get("https://api.lever.co/v0/postings/acme").mock(
        return_value=httpx.Response(200, json=[{"id": "1"}])
    )
    async with SafeHTTPClient() as client:
        response = await client.get("https://api.lever.co/v0/postings/acme")
    assert response.json() == [{"id": "1"}]
    assert (
        route.calls[0].request.headers["user-agent"].startswith("InternshipIntelBot/")
    )


@pytest.mark.asyncio
async def test_redirect_revalidated(respx_mock: respx.MockRouter) -> None:
    respx_mock.get("https://boards.greenhouse.io/acme").mock(
        return_value=httpx.Response(302, headers={"Location": "http://127.0.0.1/admin"})
    )
    async with SafeHTTPClient() as client:
        with pytest.raises(BlockedURLError):
            await client.get("https://boards.greenhouse.io/acme")


@pytest.mark.asyncio
async def test_redirect_limit(respx_mock: respx.MockRouter) -> None:
    respx_mock.get(url__regex=r"https://example\.com/\d+").mock(
        side_effect=lambda request: httpx.Response(
            302,
            headers={
                "Location": f"https://example.com/{int(request.url.path[1:]) + 1}"
            },
        )
    )
    async with SafeHTTPClient(max_redirects=2) as client:
        with pytest.raises(SafeHTTPError):
            await client.get("https://example.com/0")


@pytest.mark.asyncio
async def test_retry_on_429_then_success(respx_mock: respx.MockRouter) -> None:
    route = respx_mock.get("https://api.lever.co/v0/postings/acme").mock(
        side_effect=[httpx.Response(429), httpx.Response(200, json={"ok": True})]
    )
    async with SafeHTTPClient() as client:
        response = await client.get("https://api.lever.co/v0/postings/acme")
    assert response.json() == {"ok": True}
    assert route.call_count == 2


@pytest.mark.asyncio
async def test_retry_on_timeout_then_success(respx_mock: respx.MockRouter) -> None:
    route = respx_mock.get("https://boards-api.greenhouse.io/v1/boards/acme/jobs").mock(
        side_effect=[
            httpx.TimeoutException("slow"),
            httpx.Response(200, json={"jobs": []}),
        ]
    )
    async with SafeHTTPClient() as client:
        response = await client.get(
            "https://boards-api.greenhouse.io/v1/boards/acme/jobs"
        )
    assert response.json() == {"jobs": []}
    assert route.call_count == 2


@pytest.mark.asyncio
async def test_transient_error_after_three_attempts(
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.lever.co/v0/postings/acme").mock(
        return_value=httpx.Response(503)
    )
    async with SafeHTTPClient() as client:
        with pytest.raises(TransientHTTPError):
            await client.get("https://api.lever.co/v0/postings/acme")
    assert route.call_count == 3


@pytest.mark.asyncio
async def test_response_cap(respx_mock: respx.MockRouter) -> None:
    respx_mock.get("https://api.lever.co/v0/postings/acme").mock(
        return_value=httpx.Response(200, content=b"x" * 100)
    )
    async with SafeHTTPClient(max_bytes=10) as client:
        with pytest.raises(ResponseTooLargeError):
            await client.get("https://api.lever.co/v0/postings/acme")


@pytest.mark.asyncio
async def test_per_domain_rate_limiter() -> None:
    limiter = DomainRateLimiter(5.0)
    start = asyncio.get_running_loop().time()
    await limiter.wait("example.com")
    await limiter.wait("example.com")
    assert asyncio.get_running_loop().time() - start >= 0.19
