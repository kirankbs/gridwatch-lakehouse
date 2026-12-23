"""HTTP client that respects upstream rate limits and retries transient failures."""

import logging
import random
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urlsplit

import httpx

log = logging.getLogger(__name__)

HTTP_OK = 200
RETRYABLE_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})


class FetchError(RuntimeError):
    def __init__(self, url: str, reason: str) -> None:
        super().__init__(f"{url}: {reason}")
        self.url = url
        self.reason = reason


@dataclass(frozen=True, slots=True)
class Response:
    url: str
    status_code: int
    body: Any


@dataclass
class RetryPolicy:
    max_attempts: int = 6
    base_delay_s: float = 2.0
    max_delay_s: float = 120.0

    def backoff(self, attempt: int) -> float:
        capped = min(self.max_delay_s, self.base_delay_s * 2 ** (attempt - 1))
        return capped * (0.5 + random.random() / 2)  # noqa: S311


@dataclass
class PacedClient:
    """Spaces calls per (host, path) at `min_interval_s`, honours Retry-After on 429/503."""

    client: httpx.Client
    min_interval_s: Mapping[str, float] = field(default_factory=dict[str, float])
    default_interval_s: float = 0.0
    retry: RetryPolicy = field(default_factory=RetryPolicy)
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    _last_call: dict[str, float] = field(default_factory=dict[str, float])

    def get_json(self, url: str, params: Mapping[str, str | int | float]) -> Response:
        key = self._pace_key(url)
        last_reason = "no attempt made"
        for attempt in range(1, self.retry.max_attempts + 1):
            self._wait_for_slot(key)
            try:
                resp = self.client.get(url, params=dict(params))
            except httpx.TransportError as exc:
                last_reason = f"transport error: {exc!r}"
                delay = self.retry.backoff(attempt)
            else:
                if resp.status_code == HTTP_OK:
                    try:
                        return Response(str(resp.url), resp.status_code, resp.json())
                    except ValueError as exc:
                        raise FetchError(str(resp.url), f"invalid JSON: {exc}") from exc
                if resp.status_code not in RETRYABLE_STATUS:
                    raise FetchError(str(resp.url), f"HTTP {resp.status_code}: {resp.text[:200]}")
                last_reason = f"HTTP {resp.status_code}"
                delay = self._retry_after(resp) or self.retry.backoff(attempt)
            if attempt < self.retry.max_attempts:
                log.warning(
                    "retrying %s in %.1fs (%s, attempt %d)", url, delay, last_reason, attempt
                )
                self.sleep(delay)
        raise FetchError(url, f"gave up after {self.retry.max_attempts} attempts: {last_reason}")

    def _pace_key(self, url: str) -> str:
        parts = urlsplit(url)
        return f"{parts.netloc}{parts.path}"

    def _wait_for_slot(self, key: str) -> None:
        interval = self.min_interval_s.get(key, self.default_interval_s)
        last = self._last_call.get(key)
        if last is not None:
            remaining = interval - (self.clock() - last)
            if remaining > 0:
                self.sleep(remaining)
        self._last_call[key] = self.clock()

    def _retry_after(self, resp: httpx.Response) -> float | None:
        header = resp.headers.get("Retry-After")
        if header is None:
            return None
        try:
            return min(float(header), self.retry.max_delay_s)
        except ValueError:
            pass
        try:
            retry_at = parsedate_to_datetime(header)
        except (TypeError, ValueError):
            return None
        return max(0.0, min(retry_at.timestamp() - time.time(), self.retry.max_delay_s))
