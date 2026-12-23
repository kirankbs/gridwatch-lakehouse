"""Fetch a batch of requests and land each response; one failure does not stop the batch."""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime

from gridwatch.producer.http import FetchError, PacedClient
from gridwatch.producer.landing import Envelope, LandingWriter
from gridwatch.producer.sources import FetchRequest

log = logging.getLogger(__name__)


@dataclass
class RunResult:
    written: list[str] = field(default_factory=list[str])
    failed: list[tuple[FetchRequest, str]] = field(default_factory=list[tuple[FetchRequest, str]])

    @property
    def ok(self) -> bool:
        return not self.failed


def land(
    requests: Sequence[FetchRequest],
    client: PacedClient,
    writer: LandingWriter,
    *,
    producer_version: str,
    run_id: str,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> RunResult:
    result = RunResult()
    for req in requests:
        try:
            resp = client.get_json(req.url, req.params)
        except FetchError as exc:
            log.error("fetch failed for %s/%s %s: %s", req.source, req.dataset, req.key, exc.reason)
            result.failed.append((req, exc.reason))
            continue
        envelope = Envelope(
            request=req,
            url=resp.url,
            status_code=resp.status_code,
            fetched_at=now(),
            producer_version=producer_version,
            run_id=run_id,
            payload=resp.body,
        )
        path = writer.write(envelope.relative_path(), envelope.to_json())
        log.info("landed %s", path)
        result.written.append(path)
    return result
