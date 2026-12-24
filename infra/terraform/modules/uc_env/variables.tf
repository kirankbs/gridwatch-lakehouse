variable "env" {
  description = "dev, stg or prd."
  type        = string
}

variable "catalog_name" {
  description = "Catalog created by infra/bootstrap and adopted here."
  type        = string
}

variable "owner" {
  description = "Owner of the catalog and schemas. Must stay a principal that can still log in: Free Edition has no metastore admin to recover an orphaned catalog."
  type        = string
}

variable "schemas" {
  description = "Schema name to comment."
  type        = map(string)
}

variable "principals" {
  description = "Role to application id, for the roles present in this env: deployer, producer, agent. Keys must be known at plan time."
  type        = map(string)
  default     = {}

  validation {
    condition     = alltrue([for r in keys(var.principals) : contains(["deployer", "producer", "agent"], r)])
    error_message = "principals keys must be deployer, producer or agent."
  }
}

variable "gold_readers" {
  description = "Account-level principals with read access to gold."
  type        = list(string)
  default     = []
}

variable "allow_ephemeral_schemas" {
  description = "Lets the deployer create schemas, which integration tests do per run."
  type        = bool
  default     = false
}
