from pyspark import pipelines as dp
from pyspark.sql import DataFrame, SparkSession

from gridwatch.transforms.bronze import SUPPORTED_ENVELOPE_VERSIONS, to_bronze

spark = SparkSession.getActiveSession()
assert spark is not None
LANDING_ROOT = spark.conf.get("gridwatch.landing_root")

ENVELOPE_EXPECTATIONS = {
    "supported_envelope_version": (
        f"envelope_version IN ({', '.join(map(str, SUPPORTED_ENVELOPE_VERSIONS))})"
    ),
    "has_payload": "payload IS NOT NULL",
    "has_fetched_at": "fetched_at IS NOT NULL",
}


def _landed(source: str) -> DataFrame:
    raw = (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "json")
        .option("singleVariantColumn", "record")
        .load(f"{LANDING_ROOT}/{source}/")
    )
    return to_bronze(raw)


@dp.table(
    name="energy_charts_raw",
    comment="Energy-Charts responses as landed, one row per file. CC BY 4.0, energy-charts.info.",
    cluster_by=["dataset", "fetched_at"],
    table_properties={"quality": "bronze"},
)
@dp.expect_all(ENVELOPE_EXPECTATIONS)
def energy_charts_raw() -> DataFrame:
    return _landed("energy_charts")


@dp.table(
    name="open_meteo_raw",
    comment="Open-Meteo API responses as landed, one row per file. CC BY 4.0, open-meteo.com.",
    cluster_by=["dataset", "fetched_at"],
    table_properties={"quality": "bronze"},
)
@dp.expect_all(ENVELOPE_EXPECTATIONS)
def open_meteo_raw() -> DataFrame:
    return _landed("open_meteo")
