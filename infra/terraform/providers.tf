# Credentials come from the environment: DATABRICKS_CONFIG_PROFILE (or HOST/TOKEN) and GITHUB_TOKEN.
provider "databricks" {}

provider "github" {
  owner = var.github_owner
}
