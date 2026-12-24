output "catalog" {
  description = "Catalog name."
  value       = databricks_catalog.this.name
}

output "landing_volume_path" {
  description = "Path the producer and Auto Loader use."
  value       = "/Volumes/${databricks_catalog.this.name}/${databricks_schema.this["landing"].name}/${databricks_volume.landing_raw.name}"
}
