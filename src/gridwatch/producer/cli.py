"""`gridwatch-produce incremental|backfill`: poll upstream APIs and land raw envelopes."""

import argparse
import logging
import sys
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from gridwatch.catalogue import WEATHER_POINTS, ZONES
from gridwatch.producer.config import ProducerSettings
from gridwatch.producer.http import PacedClient, RetryPolicy
from gridwatch.producer.landing import LandingWriter, LocalWriter, VolumeWriter
from gridwatch.producer.run import land
from gridwatch.producer.sources import (
    Endpoints,
    FetchRequest,
    date_chunks,
    energy_charts_requests,
    open_meteo_forecast_request,
    open_meteo_history_requests,
)

SOURCES = ("grid", "weather")


def _producer_version() -> str:
    try:
        return version("gridwatch")
    except PackageNotFoundError:
        return "0.0.0+unknown"


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="gridwatch-produce")
    sub = parser.add_subparsers(dest="mode", required=True)

    inc = sub.add_parser("incremental", help="recent window; run on a schedule")
    inc.add_argument("--sources", default="grid,weather")
    inc.add_argument(
        "--lookback-days",
        type=int,
        default=1,
        help="grid days before today to re-fetch; upstream revises recent intervals",
    )

    bf = sub.add_parser("backfill", help="historical range; run once or on demand")
    bf.add_argument("--sources", default="grid,weather")
    bf.add_argument("--start", type=date.fromisoformat, required=True)
    bf.add_argument("--end", type=date.fromisoformat, required=True)
    bf.add_argument("--chunk-days", type=int, default=31)

    parser.add_argument("--log-level", default="INFO")
    return parser.parse_args(argv)


def build_requests(
    args: argparse.Namespace, today: date, endpoints: Endpoints
) -> list[FetchRequest]:
    sources = {s.strip() for s in args.sources.split(",") if s.strip()}
    if unknown := sources - set(SOURCES):
        raise SystemExit(f"unknown sources: {sorted(unknown)}")

    requests: list[FetchRequest] = []
    if args.mode == "incremental":
        if "grid" in sources:
            # +1 day picks up the day-ahead auction published around 13:00 CET.
            start = today - timedelta(days=args.lookback_days)
            requests += energy_charts_requests(ZONES, start, today + timedelta(days=1), endpoints)
        if "weather" in sources:
            requests.append(open_meteo_forecast_request(WEATHER_POINTS, endpoints))
    else:
        if args.end < args.start:
            raise SystemExit("--end must not be before --start")
        if "grid" in sources:
            for s, e in date_chunks(args.start, args.end, args.chunk_days):
                requests += energy_charts_requests(ZONES, s, e, endpoints)
        if "weather" in sources:
            requests += open_meteo_history_requests(
                WEATHER_POINTS, args.start, args.end, endpoints, args.chunk_days
            )
    return requests


def _writer(settings: ProducerSettings) -> LandingWriter:
    if settings.writer == "local":
        return LocalWriter(Path(settings.landing_root))
    from databricks.sdk import WorkspaceClient  # noqa: PLC0415

    return VolumeWriter(WorkspaceClient().files, settings.landing_root)


def _client(settings: ProducerSettings, endpoints: Endpoints) -> PacedClient:
    def key(url: str) -> str:
        parts = urlsplit(url)
        return f"{parts.netloc}{parts.path}"

    ec = endpoints.energy_charts.rstrip("/")
    intervals = {
        key(f"{ec}/v2/{p}"): settings.energy_charts_interval_s for p in ("public_power", "price")
    }
    for url in (
        endpoints.open_meteo_forecast,
        endpoints.open_meteo_historical_forecast,
        endpoints.open_meteo_archive,
    ):
        intervals[key(url)] = settings.open_meteo_interval_s
    http = httpx.Client(
        timeout=settings.http_timeout_s,
        headers={"User-Agent": settings.user_agent},
        follow_redirects=True,
    )
    return PacedClient(http, intervals, retry=RetryPolicy(max_attempts=settings.max_attempts))


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=args.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    settings = ProducerSettings()  # pyright: ignore[reportCallIssue]
    endpoints = Endpoints()
    requests = build_requests(args, datetime.now(UTC).date(), endpoints)
    result = land(
        requests,
        _client(settings, endpoints),
        _writer(settings),
        producer_version=_producer_version(),
        run_id=settings.run_id,
    )
    logging.getLogger(__name__).info(
        "landed %d of %d responses, %d failed",
        len(result.written),
        len(requests),
        len(result.failed),
    )
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
