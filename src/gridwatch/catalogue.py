"""Bidding zones and weather points the lakehouse tracks."""

from dataclasses import dataclass
from typing import Literal

WeatherRole = Literal["load", "wind", "solar"]


@dataclass(frozen=True, slots=True)
class Zone:
    code: str
    energy_charts_country: str
    energy_charts_bzn: str
    timezone: str


@dataclass(frozen=True, slots=True)
class WeatherPoint:
    zone: str
    name: str
    latitude: float
    longitude: float
    role: WeatherRole
    weight: float


ZONES: tuple[Zone, ...] = (
    Zone("DE-LU", "de", "DE-LU", "Europe/Berlin"),
    Zone("FR", "fr", "FR", "Europe/Paris"),
    Zone("NL", "nl", "NL", "Europe/Amsterdam"),
    Zone("AT", "at", "AT", "Europe/Vienna"),
    Zone("CH", "ch", "CH", "Europe/Zurich"),
)

# Load points are weighted by metro population share within the zone, rounded.
WEATHER_POINTS: tuple[WeatherPoint, ...] = (
    WeatherPoint("DE-LU", "Berlin", 52.52, 13.41, "load", 0.25),
    WeatherPoint("DE-LU", "Hamburg", 53.55, 9.99, "load", 0.15),
    WeatherPoint("DE-LU", "Munich", 48.14, 11.58, "load", 0.20),
    WeatherPoint("DE-LU", "Essen", 51.46, 7.01, "load", 0.40),
    WeatherPoint("DE-LU", "Husum", 54.48, 9.05, "wind", 1.0),
    WeatherPoint("DE-LU", "Wuerzburg", 49.79, 9.95, "solar", 1.0),
    WeatherPoint("FR", "Paris", 48.86, 2.35, "load", 0.55),
    WeatherPoint("FR", "Lyon", 45.76, 4.84, "load", 0.25),
    WeatherPoint("FR", "Marseille", 43.30, 5.37, "load", 0.20),
    WeatherPoint("FR", "Montpellier", 43.61, 3.88, "solar", 1.0),
    WeatherPoint("NL", "Amsterdam", 52.37, 4.90, "load", 0.55),
    WeatherPoint("NL", "Rotterdam", 51.92, 4.48, "load", 0.45),
    WeatherPoint("NL", "Den Helder", 52.96, 4.76, "wind", 1.0),
    WeatherPoint("AT", "Vienna", 48.21, 16.37, "load", 0.70),
    WeatherPoint("AT", "Graz", 47.07, 15.44, "load", 0.30),
    WeatherPoint("AT", "Neusiedl am See", 47.95, 16.84, "wind", 1.0),
    WeatherPoint("CH", "Zurich", 47.38, 8.54, "load", 0.60),
    WeatherPoint("CH", "Geneva", 46.20, 6.15, "load", 0.40),
)


def zone_by_code(code: str) -> Zone:
    for zone in ZONES:
        if zone.code == code:
            return zone
    raise KeyError(code)
