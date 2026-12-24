data "databricks_current_user" "me" {}

data "databricks_sql_warehouse" "this" {
  name = var.warehouse_name
}

# Workspace-local: usable for job, pipeline and Genie ACLs, not for Unity Catalog grants (ADR 0003).
resource "databricks_group" "engineers" {
  display_name = "gridwatch-engineers"
}

resource "databricks_group_member" "me_engineer" {
  group_id  = databricks_group.engineers.id
  member_id = data.databricks_current_user.me.id
}

resource "databricks_service_principal" "this" {
  for_each = local.service_principals

  display_name          = each.value.name
  workspace_access      = true
  databricks_sql_access = each.value.sql
  allow_cluster_create  = false
  active                = true
}

resource "time_rotating" "sp_secret" {
  rotation_days = var.sp_secret_rotation_days
}

resource "databricks_service_principal_secret" "ci" {
  for_each = local.ci_principals

  service_principal_id = databricks_service_principal.this[each.key].id
  api                  = "workspace"
  # Twice the rotation period, so a missed apply does not break CI.
  lifetime      = "${var.sp_secret_rotation_days * 2 * 86400}s"
  time_rotating = "rotated ${time_rotating.sp_secret.rfc3339}"
}

# Authoritative: keeps the starter warehouse's default `users` access and adds the SPs.
resource "databricks_permissions" "warehouse" {
  sql_endpoint_id = data.databricks_sql_warehouse.this.id

  access_control {
    group_name       = "users"
    permission_level = "CAN_USE"
  }

  access_control {
    group_name       = databricks_group.engineers.display_name
    permission_level = "CAN_MANAGE"
  }

  dynamic "access_control" {
    for_each = { for k, v in local.service_principals : k => v if v.sql }
    content {
      service_principal_name = databricks_service_principal.this[access_control.key].application_id
      permission_level       = "CAN_USE"
    }
  }
}
