from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ProducerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GRIDWATCH_", env_nested_delimiter="__")

    writer: Literal["volume", "local"] = "volume"
    landing_root: str = Field(
        description="`/Volumes/<catalog>/landing/raw` for writer=volume, a local dir otherwise",
    )
    run_id: str = "local"
    http_timeout_s: float = 60.0
    max_attempts: int = 6
    # Energy-Charts allows 2 req/min per endpoint and lowers it under load.
    energy_charts_interval_s: float = 31.0
    open_meteo_interval_s: float = 1.0
    user_agent: str = "gridwatch-lakehouse (+https://github.com/kirankbs/gridwatch-lakehouse)"
