# Catalogs come from infra/bootstrap (the REST API refuses Default Storage catalogs); adopt them.
import {
  for_each = local.envs
  to       = module.uc_env[each.key].databricks_catalog.this
  id       = each.value.catalog
}

module "uc_env" {
  source   = "./modules/uc_env"
  for_each = local.envs

  env          = each.key
  catalog_name = each.value.catalog
  owner        = data.databricks_current_user.me.user_name
  schemas      = local.schemas

  principals = {
    for role in ["deployer", "producer", "agent"] :
    role => databricks_service_principal.this[each.value[role]].application_id
    if each.value[role] != null
  }
  gold_readers = each.key == "dev" ? [] : var.gold_readers

  allow_ephemeral_schemas = each.key == "stg"

  depends_on = [databricks_tag_policy.layer, databricks_tag_policy.env, databricks_tag_policy.data_license]
}
