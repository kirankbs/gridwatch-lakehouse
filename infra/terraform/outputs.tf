output "service_principals" {
  description = "Application ids; secrets go straight to GitHub environments and are never output."
  value       = { for k, sp in databricks_service_principal.this : k => sp.application_id }
}

output "landing_volumes" {
  description = "Landing volume path per env; the producer writes to prd."
  value       = { for env, m in module.uc_env : env => m.landing_volume_path }
}

output "warehouse_id" {
  description = "SQL warehouse granted to the service principals."
  value       = data.databricks_sql_warehouse.this.id
}
