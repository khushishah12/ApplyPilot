"""Polite HTTP client, robots.txt enforcement, rate-limiting, and anti-bot guard."""

from dataclasses import dataclass
import hashlib
import threading
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from applypilot_automation.discovery.types import (
    ConnectorBlockedError,
    PermanentSourceError,
    TemporarySourceError,
)

_ANTI_BOT_MARKERS = (
    "captcha",
    "cf-browser-verification",
    "verify you are human",
    "g-recaptcha",
    "hcaptcha",
    "turnstile",
    "access denied",
)


@dataclass
class HttpResponseData:
    """Clean HTTP response wrapper for conditional GET handling."""

    status_code: int
    text: str
    etag: str | None
    last_modified: str | None
    content_hash: str | None
    not_modified: bool = False


class RateLimiterRegistry:
    """Thread-safe per-source interval rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._last_request_at: dict[str, float] = {}

    def wait_if_needed(self, key: str, rate_limit_rpm: int) -> None:
        rpm = max(1, rate_limit_rpm)
        min_interval = 60.0 / rpm
        with self._lock:
            now = time.monotonic()
            prev = self._last_request_at.get(key)
            if prev is not None:
                elapsed = now - prev
                if elapsed < min_interval:
                    time.sleep(min(min_interval - elapsed, 5.0))
            self._last_request_at[key] = time.monotonic()


_RATE_LIMITER = RateLimiterRegistry()
_ROBOTS_CACHE: dict[str, tuple[float, RobotFileParser]] = {}
_ROBOTS_LOCK = threading.Lock()


def check_robots_allowed(
    url: str,
    *,
    user_agent: str,
    timeout: float = 10.0,
    client: httpx.Client | None = None,
) -> None:
    """Verify robots.txt allows fetching `url`. Never bypasses disallowed paths."""
    parts = urlsplit(url)
    origin = f"{parts.scheme}://{parts.netloc}"
    robots_url = f"{origin}/robots.txt"

    now = time.monotonic()
    with _ROBOTS_LOCK:
        cached = _ROBOTS_CACHE.get(origin)
        if cached and (now - cached[0]) < 3600:
            parser = cached[1]
            if not parser.can_fetch(user_agent, url):
                raise ConnectorBlockedError(f"Disallowed by robots.txt at {origin}.")
            return

    parser = RobotFileParser()
    parser.set_url(robots_url)
    try:
        own_client = client is None
        http = client or httpx.Client(timeout=timeout, follow_redirects=True)
        try:
            resp = http.get(robots_url, headers={"User-Agent": user_agent})
            if resp.status_code == 200:
                parser.parse(resp.text.splitlines())
            elif resp.status_code in {401, 403}:
                raise ConnectorBlockedError(
                    f"robots.txt access restricted (HTTP {resp.status_code}) at {origin}."
                )
            else:
                # 404 or no robots.txt means default allow for public pages
                parser.parse([])
        finally:
            if own_client:
                http.close()
    except ConnectorBlockedError:
        raise
    except httpx.HTTPError:
        # On transient robots fetch failure, do not blindly crawl restricted pages
        raise TemporarySourceError(f"Failed to retrieve robots.txt from {origin}.")

    with _ROBOTS_LOCK:
        _ROBOTS_CACHE[origin] = (now, parser)

    if not parser.can_fetch(user_agent, url):
        raise ConnectorBlockedError(f"Disallowed by robots.txt at {origin}.")


def polite_get(
    url: str,
    *,
    user_agent: str,
    rate_limit_key: str,
    rate_limit_rpm: int = 30,
    respect_robots: bool = True,
    etag: str | None = None,
    last_modified: str | None = None,
    timeout: float = 15.0,
    client: httpx.Client | None = None,
) -> HttpResponseData:
    """Execute a polite HTTP GET respecting robots.txt, rate limits, and conditional caching."""
    if respect_robots:
        check_robots_allowed(url, user_agent=user_agent, timeout=timeout, client=client)

    _RATE_LIMITER.wait_if_needed(rate_limit_key, rate_limit_rpm)

    headers: dict[str, str] = {"User-Agent": user_agent, "Accept": "application/json, application/xml, text/html"}
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified

    own_client = client is None
    http = client or httpx.Client(timeout=timeout, follow_redirects=True)
    try:
        resp = http.get(url, headers=headers)
    except (httpx.TimeoutException, httpx.TransportError) as exc:
        raise TemporarySourceError(f"Transient HTTP error fetching {url}: {type(exc).__name__}") from exc
    finally:
        if own_client:
            http.close()

    if resp.status_code == 304:
        return HttpResponseData(
            status_code=304,
            text="",
            etag=resp.headers.get("ETag") or etag,
            last_modified=resp.headers.get("Last-Modified") or last_modified,
            content_hash=None,
            not_modified=True,
        )

    if resp.status_code in {401, 403}:
        raise ConnectorBlockedError(
            f"Source requires authentication or blocked access (HTTP {resp.status_code})."
        )
    if resp.status_code == 429 or 500 <= resp.status_code < 600:
        raise TemporarySourceError(f"Temporary source error HTTP {resp.status_code} from {url}.")
    if resp.status_code >= 400:
        raise PermanentSourceError(f"Source returned HTTP {resp.status_code} for {url}.")

    lowered = resp.text[:4000].lower()
    if any(marker in lowered for marker in _ANTI_BOT_MARKERS) and "<html" in lowered:
        raise ConnectorBlockedError("Anti-bot or CAPTCHA challenge detected; halting politely.")

    body_hash = hashlib.sha256(resp.text.encode("utf-8", errors="ignore")).hexdigest()
    return HttpResponseData(
        status_code=resp.status_code,
        text=resp.text,
        etag=resp.headers.get("ETag"),
        last_modified=resp.headers.get("Last-Modified"),
        content_hash=body_hash,
        not_modified=False,
    )
