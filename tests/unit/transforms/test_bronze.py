from datetime import UTC, datetime
from pathlib import Path

import pytest
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from gridwatch.transforms.bronze import to_bronze

pytestmark = pytest.mark.spark


def _raw(spark: SparkSession, files: list[Path]) -> DataFrame:
    rows = [(f.read_text(), str(f), datetime(2026, 12, 23, tzinfo=UTC)) for f in files]
    return spark.createDataFrame(rows, "text string, path string, mtime timestamp").select(
        F.parse_json("text").alias("record"),
        F.struct(
            F.col("path").alias("file_path"), F.col("mtime").alias("file_modification_time")
        ).alias("_metadata"),
    )


def test_lifts_envelope_fields_and_keeps_payload_as_variant(
    spark: SparkSession, fixtures_dir: Path
) -> None:
    files = sorted((fixtures_dir / "landing/energy_charts/price").rglob("DE-LU_*.json"))
    row = to_bronze(_raw(spark, files)).collect()[0]
    assert (row.envelope_version, row.source, row.dataset) == (1, "energy_charts", "price")
    assert row.request_key == "DE-LU_2026-12-22_2026-12-24"
    assert row.fetched_at == datetime(2026, 12, 23, 20, 6, 9, 383000)  # noqa: DTZ001
    assert row._file_path.endswith(".json")


def test_payload_is_queryable_with_variant_paths(spark: SparkSession, fixtures_dir: Path) -> None:
    files = sorted((fixtures_dir / "landing/energy_charts/price").rglob("*.json"))
    zones = (
        to_bronze(_raw(spark, files))
        .select(F.try_variant_get("payload", "$.bidding_zone", "string").alias("zone"))
        .collect()
    )
    assert sorted(r.zone for r in zones) == ["AT", "CH", "DE-LU", "FR", "NL"]


def test_unknown_envelope_shape_yields_nulls_not_errors(spark: SparkSession) -> None:
    raw = spark.createDataFrame(
        [('{"surprise": true}', "p", None)], "text string, path string, mtime timestamp"
    ).select(
        F.parse_json("text").alias("record"),
        F.struct(
            F.col("path").alias("file_path"), F.col("mtime").alias("file_modification_time")
        ).alias("_metadata"),
    )
    row = to_bronze(raw).collect()[0]
    assert row.envelope_version is None
    assert row.payload is None
