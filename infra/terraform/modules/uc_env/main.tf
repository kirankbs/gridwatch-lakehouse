locals {
  write_privileges = [
    "USE_SCHEMA", "SELECT", "MODIFY", "EXECUTE", "REFRESH",
    "CREATE_TABLE", "CREATE_MATERIALIZED_VIEW", "CREATE_FUNCTION", "CREATE_MODEL", "CREATE_VOLUME",
    "READ_VOLUME", "WRITE_VOLUME",
  ]
  read_privileges = ["USE_SCHEMA", "SELECT", "EXECUTE"]

  has     = { for r in ["deployer", "producer", "agent"] : r => contains(keys(var.principals), r) }
  readers = { for p in var.gold_readers : "reader:${p}" => p }

  # Keyed by role, not principal: application ids are unknown until the SPs exist.
  catalog_grants = merge(
    local.has.deployer ? {
      deployer = { principal = var.principals.deployer, privileges = concat(["USE_CATALOG", "BROWSE"], var.allow_ephemeral_schemas ? ["CREATE_SCHEMA"] : []) }
    } : {},
    local.has.producer ? { producer = { principal = var.principals.producer, privileges = ["USE_CATALOG"] } } : {},
    local.has.agent ? { agent = { principal = var.principals.agent, privileges = ["USE_CATALOG"] } } : {},
    { for k, p in local.readers : k => { principal = p, privileges = ["USE_CATALOG"] } },
  )

  schema_grants = {
    for s in keys(var.schemas) : s => merge(
      local.has.deployer ? {
        deployer = { principal = var.principals.deployer, privileges = s == "landing" ? ["USE_SCHEMA"] : local.write_privileges }
      } : {},
      local.has.producer && s == "landing" ? { producer = { principal = var.principals.producer, privileges = ["USE_SCHEMA"] } } : {},
      local.has.agent && s == "gold" ? { agent = { principal = var.principals.agent, privileges = local.read_privileges } } : {},
      s == "gold" ? { for k, p in local.readers : k => { principal = p, privileges = local.read_privileges } } : {},
    )
  }

  volume_grants = merge(
    local.has.deployer ? { deployer = { principal = var.principals.deployer, privileges = ["READ_VOLUME", "WRITE_VOLUME"] } } : {},
    local.has.producer ? { producer = { principal = var.principals.producer, privileges = ["READ_VOLUME", "WRITE_VOLUME"] } } : {},
  )
}

resource "databricks_catalog" "this" {
  name           = var.catalog_name
  owner          = var.owner
  comment        = "gridwatch ${var.env}: European power grid lakehouse."
  isolation_mode = "OPEN"
  force_destroy  = false
  properties = {
    collation = "UTF8_BINARY"
  }

  lifecycle {
    prevent_destroy = true
    # Free Edition assigns Default Storage; the API rejects any explicit value.
    ignore_changes = [storage_root]
  }
}

resource "databricks_schema" "this" {
  for_each = var.schemas

  catalog_name  = databricks_catalog.this.name
  name          = each.key
  owner         = var.owner
  comment       = each.value
  force_destroy = false
}

resource "databricks_volume" "landing_raw" {
  catalog_name = databricks_catalog.this.name
  schema_name  = databricks_schema.this["landing"].name
  name         = "raw"
  volume_type  = "MANAGED"
  owner        = var.owner
  comment      = "One JSON envelope per upstream response, written by gridwatch-produce. Never overwritten."
}

resource "databricks_grants" "catalog" {
  count   = length(local.catalog_grants) > 0 ? 1 : 0
  catalog = databricks_catalog.this.name

  dynamic "grant" {
    for_each = local.catalog_grants
    content {
      principal  = grant.value.principal
      privileges = grant.value.privileges
    }
  }
}

resource "databricks_grants" "schema" {
  for_each = { for s, g in local.schema_grants : s => g if length(g) > 0 }
  schema   = databricks_schema.this[each.key].id

  dynamic "grant" {
    for_each = each.value
    content {
      principal  = grant.value.principal
      privileges = grant.value.privileges
    }
  }
}

resource "databricks_grants" "landing_raw" {
  count  = length(local.volume_grants) > 0 ? 1 : 0
  volume = databricks_volume.landing_raw.id

  dynamic "grant" {
    for_each = local.volume_grants
    content {
      principal  = grant.value.principal
      privileges = grant.value.privileges
    }
  }
}

resource "databricks_entity_tag_assignment" "catalog_env" {
  entity_type = "catalogs"
  entity_name = databricks_catalog.this.name
  tag_key     = "env"
  tag_value   = var.env
}

resource "databricks_entity_tag_assignment" "schema_layer" {
  for_each = databricks_schema.this

  entity_type = "schemas"
  entity_name = each.value.id
  tag_key     = "layer"
  tag_value   = each.key
}

resource "databricks_entity_tag_assignment" "landing_license" {
  entity_type = "volumes"
  entity_name = databricks_volume.landing_raw.id
  tag_key     = "data_license"
  tag_value   = "CC-BY-4.0"
}
