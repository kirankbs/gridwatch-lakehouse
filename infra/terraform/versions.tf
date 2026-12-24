terraform {
  required_version = ">= 1.11, < 2.0"

  required_providers {
    databricks = {
      source  = "databricks/databricks"
      version = "1.149.0"
    }
    github = {
      source  = "integrations/github"
      version = "6.13.0"
    }
    time = {
      source  = "hashicorp/time"
      version = "0.14.2"
    }
  }

  # Organization from TF_CLOUD_ORGANIZATION. The HCP workspace must use local execution:
  # the Databricks provider authenticates as the catalog owner from the operator's machine.
  cloud {
    workspaces {
      name = "gridwatch-platform"
    }
  }
}
