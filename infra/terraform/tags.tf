# Governed tags: only the listed values can be assigned anywhere in the metastore.
resource "databricks_tag_policy" "layer" {
  tag_key     = "layer"
  description = "Medallion layer of a schema or table."
  values      = [for s in keys(local.schemas) : { name = s }]
}

resource "databricks_tag_policy" "env" {
  tag_key     = "env"
  description = "Deployment environment the catalog belongs to."
  values      = [for e in keys(local.envs) : { name = e }]
}

resource "databricks_tag_policy" "data_license" {
  tag_key     = "data_license"
  description = "Licence of the upstream data the object is derived from."
  values      = [{ name = "CC-BY-4.0" }]
}
