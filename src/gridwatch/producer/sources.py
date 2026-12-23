"""Request specs for each upstream dataset."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import chain
from typing import Literal

from gridwatch.catalogue import WeatherPoint, Zone

Source = Literal["energy_charts", "open_meteo"]

HOURLY_WEATHER_VARS = (
    "temperature_2m",
    "relative_humidity_2m",
    "cloud_cover",
    "shortwave_radiation",
    "direct_normal_irradiance",
    "wind_speed_10m",
    "wind_speed_100m",
    "precipitation",
)


@dataclass(frozen=True, slots=True)
class FetchRequest:
    source: Source
    dataset: str
    key: str
    url: str
    params: dict[str, str | int | float]


@dataclass(frozen=True, slots=True)
class Endpoints:
    energy_charts: str = "https://api.energy-charts.info"
    open_meteo_forecast: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_historical_forecast: str = (
        "https://historical-forecast-api.open-meteo.com/v1/forecast"
    )
    open_meteo_archive: str = "https://archive-api.open-meteo.com/v1/archive"


def date_chunks(start: date, end: date, days: int) -> Iterator[tuple[date, date]]:
    """Inclusive [start, end] split into inclusive chunks of at most `days` days."""
    if end < start:
        raise ValueError(f"end {end} before start {start}")
    cursor = start
    while cursor <= end:
        chunk_end = min(end, cursor + timedelta(days=days - 1))
        yield cursor, chunk_end
        cursor = chunk_end + timedelta(days=1)


def energy_charts_requests(
    zones: Sequence[Zone], start: date, end: date, endpoints: Endpoints
) -> list[FetchRequest]:
    """public_power and price per zone, interleaved so per-endpoint pacing overlaps."""
    base = endpoints.energy_charts.rstrip("/")
    window = {"start": start.isoformat(), "end": end.isoformat()}
    power = (
        FetchRequest(
            "energy_charts",
            "public_power",
            f"{z.code}_{start}_{end}",
            f"{base}/v2/public_power",
            {"country": z.energy_charts_country, **window},
        )
        for z in zones
    )
    price = (
        FetchRequest(
            "energy_charts",
            "price",
            f"{z.code}_{start}_{end}",
            f"{base}/v2/price",
            {"bzn": z.energy_charts_bzn, **window},
        )
        for z in zones
    )
    return [r for pair in zip(power, price, strict=True) for r in pair]


def _coords(points: Sequence[WeatherPoint]) -> dict[str, str | int | float]:
    return {
        "latitude": ",".join(f"{p.latitude:.4f}" for p in points),
        "longitude": ",".join(f"{p.longitude:.4f}" for p in points),
        "hourly": ",".join(HOURLY_WEATHER_VARS),
        "timezone": "UTC",
        "wind_speed_unit": "ms",
    }


def open_meteo_forecast_request(
    points: Sequence[WeatherPoint], endpoints: Endpoints, past_days: int = 2, forecast_days: int = 3
) -> FetchRequest:
    return FetchRequest(
        "open_meteo",
        "forecast",
        f"all_points_p{past_days}_f{forecast_days}",
        endpoints.open_meteo_forecast,
        {**_coords(points), "past_days": past_days, "forecast_days": forecast_days},
    )


def open_meteo_history_requests(
    points: Sequence[WeatherPoint], start: date, end: date, endpoints: Endpoints, chunk_days: int
) -> list[FetchRequest]:
    """Historical forecasts (model features without leakage) and ERA5 archive (observed)."""
    hist = (
        FetchRequest(
            "open_meteo",
            "historical_forecast",
            f"all_points_{s}_{e}",
            endpoints.open_meteo_historical_forecast,
            {**_coords(points), "start_date": s.isoformat(), "end_date": e.isoformat()},
        )
        for s, e in date_chunks(start, end, chunk_days)
    )
    archive = (
        FetchRequest(
            "open_meteo",
            "archive",
            f"all_points_{s}_{e}",
            endpoints.open_meteo_archive,
            {**_coords(points), "start_date": s.isoformat(), "end_date": e.isoformat()},
        )
        for s, e in date_chunks(start, end, chunk_days)
    )
    return list(chain(hist, archive))
