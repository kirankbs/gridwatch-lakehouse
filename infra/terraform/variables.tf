variable "github_owner" {
  description = "GitHub account that owns the repository."
  type        = string
  default     = "kirankbs"
}

variable "github_repository" {
  description = "Repository whose environments and secrets are managed here."
  type        = string
  default     = "gridwatch-lakehouse"
}

variable "prd_reviewers" {
  description = "GitHub usernames allowed to approve prd deployments."
  type        = list(string)
  default     = ["kirankbs"]
}

variable "alert_email" {
  description = "Recipient for job and pipeline failure mail. Kept out of the repo; set TF_VAR_alert_email."
  type        = string
  sensitive   = true
}

variable "warehouse_name" {
  description = "SQL warehouse used by SQL tasks, Genie and the agent."
  type        = string
  default     = "Serverless Starter Warehouse"
}

variable "gold_readers" {
  description = "Account-level principals with read access to gold in stg and prd."
  type        = list(string)
  default     = ["account users"]
}

variable "sp_secret_rotation_days" {
  description = "Service principal OAuth secrets are replaced on the first apply after this many days."
  type        = number
  default     = 90
}
