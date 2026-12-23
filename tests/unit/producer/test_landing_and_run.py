import io
import json
from datetime import UTC, date, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from gridwatch.catalogue import WEATHER_POINTS, ZONES
from gridwatch.producer.cli import _parse_args, build_requests  # pyright: ignore[reportPrivateUsage]
from gridwatch.producer.http import PacedClient, RetryPolicy
from gridwatch.producer.landing import Envelope, LocalWriter, VolumeWriter
from gridwatch.producer.run import land
from gridwatch.producer.sources import Endpoints, FetchRequest, date_chunks

FIXTURES = Path(__file__).parents[2] / "fixtures"
FETCHED_AT = datetime(2026, 12, 23, 13, 45, 1, 123000, tzinfo=UTC)


def _req(key: str = "DE-LU_2026-12-22_2026-12-24") -> FetchRequest:
    return FetchRequest(
        "energy_charts", "public_power", key, "https://x.test/v2/public_power", {"country": "de"}
    )


def _envelope(payload: Any) -> Envelope:
    return Envelope(
        _req(),
        "https://x.test/v2/public_power?country=de",
        200,
        FETCHED_AT,
        "1.2.3",
        "run-7",
        payload,
    )


def test_envelope_path_is_partitioned_and_content_addressed() -> None:
    path = _envelope({"a": 1}).relative_path()
    assert path.startswith("energy_charts/public_power/ingest_date=2026-12-23/")
    assert "DE-LU_2026-12-22_2026-12-24__20261223T134501123000Z__" in path
    assert path != _envelope({"a": 2}).relative_path()


def test_envelope_json_keeps_payload_untouched() -> None:
    payload = json.loads((FIXTURES / "energy_charts/public_power_de_2026-12-21.json").read_text())
    doc = json.loads(_envelope(payload).to_json())
    assert doc["payload"] == payload
    assert doc["envelope_version"] == 1
    assert doc["fetched_at"] == "2026-12-23T13:45:01.123+00:00"
    assert doc["request_params"] == {"country": "de"}


def test_local_writer_refuses_to_overwrite(tmp_path: Path) -> None:
    writer = LocalWriter(tmp_path)
    writer.write("a/b.json", "{}")
    with pytest.raises(FileExistsError):
        writer.write("a/b.json", "{}")


class RecordingFiles:
    def __init__(self) -> None:
        self.calls: list[tuple[str, bytes, bool | None]] = []

    def upload(
        self, file_path: str, contents: io.BytesIO, *, overwrite: bool | None = None
    ) -> None:
        self.calls.append((file_path, contents.read(), overwrite))


def test_volume_writer_never_overwrites() -> None:
    files = RecordingFiles()
    target = VolumeWriter(files, "/Volumes/gridwatch_prd/landing/raw/").write("x/y.json", "{}")
    assert target == "/Volumes/gridwatch_prd/landing/raw/x/y.json"
    assert files.calls == [(target, b"{}", False)]


def test_volume_writer_rejects_non_volume_root() -> None:
    with pytest.raises(ValueError, match="/Volumes/"):
        VolumeWriter(RecordingFiles(), "/tmp/raw")  # noqa: S108


@respx.mock
def test_land_continues_after_a_failed_request(tmp_path: Path) -> None:
    respx.get("https://x.test/v2/public_power", params={"country": "de"}).mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    respx.get("https://x.test/v2/public_power", params={"country": "fr"}).mock(
        return_value=httpx.Response(404)
    )
    good = _req()
    bad = FetchRequest(
        "energy_charts", "public_power", "FR", "https://x.test/v2/public_power", {"country": "fr"}
    )
    client = PacedClient(httpx.Client(), retry=RetryPolicy(max_attempts=1), sleep=lambda _: None)
    result = land(
        [bad, good],
        client,
        LocalWriter(tmp_path),
        producer_version="1",
        run_id="r",
        now=lambda: FETCHED_AT,
    )
    assert not result.ok
    assert [r.key for r, _ in result.failed] == ["FR"]
    assert len(result.written) == 1
    assert json.loads(Path(result.written[0]).read_text())["payload"] == {"data": []}


def test_date_chunks_cover_range_inclusively() -> None:
    chunks = list(date_chunks(date(2026, 1, 1), date(2026, 3, 1), 31))
    assert chunks[0] == (date(2026, 1, 1), date(2026, 1, 31))
    assert chunks[-1][1] == date(2026, 3, 1)
    assert all(b[0] == a[1] + timedelta(days=1) for a, b in pairwise(chunks))
    assert sum((e - s).days + 1 for s, e in chunks) == 60


def test_incremental_requests_cover_every_zone_and_one_weather_call() -> None:
    reqs = build_requests(_parse_args(["incremental"]), date(2026, 12, 23), Endpoints())
    grid = [r for r in reqs if r.source == "energy_charts"]
    weather = [r for r in reqs if r.source == "open_meteo"]
    assert len(grid) == 2 * len(ZONES)
    assert {r.params["start"] for r in grid} == {"2026-12-22"}
    assert {r.params["end"] for r in grid} == {"2026-12-24"}
    assert [r.dataset for r in grid[:2]] == ["public_power", "price"]
    assert len(weather) == 1
    assert str(weather[0].params["latitude"]).count(",") == len(WEATHER_POINTS) - 1


def test_backfill_rejects_inverted_range() -> None:
    args = _parse_args(["backfill", "--start", "2026-02-01", "--end", "2026-01-01"])
    with pytest.raises(SystemExit):
        build_requests(args, date(2026, 12, 23), Endpoints())
