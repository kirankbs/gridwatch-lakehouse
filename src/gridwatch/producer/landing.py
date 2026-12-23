"""Raw landing format: one JSON envelope per upstream response."""

import hashlib
import io
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from gridwatch.producer.sources import FetchRequest

ENVELOPE_VERSION = 1


@dataclass(frozen=True, slots=True)
class Envelope:
    request: FetchRequest
    url: str
    status_code: int
    fetched_at: datetime
    producer_version: str
    run_id: str
    payload: Any

    def to_json(self) -> str:
        return json.dumps(
            {
                "envelope_version": ENVELOPE_VERSION,
                "source": self.request.source,
                "dataset": self.request.dataset,
                "request_key": self.request.key,
                "request_url": self.url,
                "request_params": self.request.params,
                "status_code": self.status_code,
                "fetched_at": self.fetched_at.astimezone(UTC).isoformat(timespec="milliseconds"),
                "producer_version": self.producer_version,
                "run_id": self.run_id,
                "payload": self.payload,
            },
            separators=(",", ":"),
            sort_keys=True,
        )

    def relative_path(self) -> str:
        """`<source>/<dataset>/ingest_date=YYYY-MM-DD/<key>__<fetched_at>__<sha8>.json`.

        The hash covers the payload only, so a re-poll returning identical data still gets its
        own file; dedup happens in silver, not here.
        """
        ts = self.fetched_at.astimezone(UTC)
        digest = hashlib.sha256(json.dumps(self.payload, sort_keys=True).encode()).hexdigest()[:8]
        safe_key = "".join(c if c.isalnum() or c in "-_." else "_" for c in self.request.key)
        return (
            f"{self.request.source}/{self.request.dataset}/ingest_date={ts:%Y-%m-%d}/"
            f"{safe_key}__{ts:%Y%m%dT%H%M%S%fZ}__{digest}.json"
        )


class LandingWriter(Protocol):
    def write(self, relative_path: str, content: str) -> str: ...


@dataclass
class LocalWriter:
    root: Path

    def write(self, relative_path: str, content: str) -> str:
        target = self.root / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x", encoding="utf-8") as fh:
            fh.write(content)
        return str(target)


class FilesApi(Protocol):
    def upload(
        self, file_path: str, contents: io.BytesIO, *, overwrite: bool | None = None
    ) -> Any: ...


@dataclass
class VolumeWriter:
    """Writes into a UC Volume through the Files API, never overwriting an existing file."""

    files: FilesApi
    volume_root: str

    def __post_init__(self) -> None:
        if not self.volume_root.startswith("/Volumes/"):
            raise ValueError(f"volume_root must start with /Volumes/, got {self.volume_root!r}")

    def write(self, relative_path: str, content: str) -> str:
        target = f"{self.volume_root.rstrip('/')}/{relative_path}"
        self.files.upload(target, io.BytesIO(content.encode("utf-8")), overwrite=False)
        return target
