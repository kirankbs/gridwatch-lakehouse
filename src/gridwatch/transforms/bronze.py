"""Envelope columns lifted out of the raw VARIANT record; the payload stays VARIANT."""

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

SUPPORTED_ENVELOPE_VERSIONS = (1,)


def _get(record: Column, path: str, type_: str) -> Column:
    return F.try_variant_get(record, f"$.{path}", type_)


def envelope_columns(record: Column) -> list[Column]:
    return [
        _get(record, "envelope_version", "int").alias("envelope_version"),
        _get(record, "source", "string").alias("source"),
        _get(record, "dataset", "string").alias("dataset"),
        _get(record, "request_key", "string").alias("request_key"),
        _get(record, "run_id", "string").alias("producer_run_id"),
        _get(record, "producer_version", "string").alias("producer_version"),
        F.to_timestamp(_get(record, "fetched_at", "string")).alias("fetched_at"),
        F.variant_get(record, "$.request_params", "variant").alias("request_params"),
        F.variant_get(record, "$.payload", "variant").alias("payload"),
    ]


def to_bronze(raw: DataFrame, record_col: str = "record") -> DataFrame:
    """`raw` has one VARIANT column per landed file plus Auto Loader's `_metadata`."""
    record = F.col(record_col)
    return raw.select(
        *envelope_columns(record),
        F.col("_metadata.file_path").alias("_file_path"),
        F.col("_metadata.file_modification_time").alias("_file_modified_at"),
        F.current_timestamp().alias("_ingested_at"),
    )
