data "github_repository" "this" {
  name = var.github_repository
}

data "github_user" "prd_reviewer" {
  for_each = toset(var.prd_reviewers)
  username = each.value
}

locals {
  github_environments = toset([for v in values(local.ci_principals) : v.ci_environment])
}

resource "github_repository_environment" "this" {
  for_each = local.github_environments

  repository  = data.github_repository.this.name
  environment = each.value

  dynamic "reviewers" {
    for_each = each.value == "prd" ? [1] : []
    content {
      users = [for u in data.github_user.prd_reviewer : u.id]
    }
  }

  deployment_branch_policy {
    protected_branches     = false
    custom_branch_policies = true
  }
}

# stg validates on PRs from any branch; deploys and the producer only run from main.
resource "github_repository_environment_deployment_policy" "main_only" {
  for_each = { for e in local.github_environments : e => e if e != "stg" }

  repository     = data.github_repository.this.name
  environment    = github_repository_environment.this[each.key].environment
  branch_pattern = "main"
}

resource "github_repository_environment_deployment_policy" "stg_any" {
  repository     = data.github_repository.this.name
  environment    = github_repository_environment.this["stg"].environment
  branch_pattern = "*"
}

resource "github_actions_environment_variable" "host" {
  for_each = local.github_environments

  repository    = data.github_repository.this.name
  environment   = github_repository_environment.this[each.key].environment
  variable_name = "DATABRICKS_HOST"
  value         = data.databricks_current_user.me.workspace_url
}

resource "github_actions_environment_variable" "client_id" {
  for_each = local.ci_principals

  repository    = data.github_repository.this.name
  environment   = github_repository_environment.this[each.value.ci_environment].environment
  variable_name = "DATABRICKS_CLIENT_ID"
  value         = databricks_service_principal.this[each.key].application_id
}

resource "github_actions_environment_secret" "client_secret" {
  for_each = local.ci_principals

  repository  = data.github_repository.this.name
  environment = github_repository_environment.this[each.value.ci_environment].environment
  secret_name = "DATABRICKS_CLIENT_SECRET"
  value       = databricks_service_principal_secret.ci[each.key].secret
}

resource "github_actions_environment_secret" "alert_email" {
  for_each = toset(["stg", "prd"])

  repository  = data.github_repository.this.name
  environment = github_repository_environment.this[each.key].environment
  secret_name = "ALERT_EMAIL"
  value       = var.alert_email
}

resource "github_branch_protection" "main" {
  repository_id = data.github_repository.this.node_id
  pattern       = "main"

  required_status_checks {
    strict   = true
    contexts = ["lint", "unit-tests", "secrets-scan", "pr-title", "bundle-validate", "terraform"]
  }

  required_pull_request_reviews {
    required_approving_review_count = 0
  }

  required_linear_history = true
  allows_force_pushes     = false
  # Solo maintainer: admins can still merge when CI itself is broken.
  enforce_admins = false
}
