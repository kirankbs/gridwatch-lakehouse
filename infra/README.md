# infra

Admin plane: catalogs, schemas, volumes, grants, governed tags, service principals, the warehouse ACL, and the GitHub environments CI deploys through. Why it's shaped like this: [ADR 0003](../docs/adr/0003-identity-and-governance.md).

## One-time setup

1. Create an [HCP Terraform](https://app.terraform.io) organization and a workspace named `gridwatch-platform`. Set its execution mode to **Local**; the state lives in HCP and runs happen on your machine.
2. `terraform login`.

## Apply

```bash
export DATABRICKS_CONFIG_PROFILE=gridwatch
export TF_CLOUD_ORGANIZATION=<your-hcp-org>
export GITHUB_TOKEN=$(gh auth token)     # needs repo admin, to manage environments and branch protection
export TF_VAR_alert_email=<where failures should go>

infra/bootstrap/create_catalogs.sh      # idempotent; SQL, since the REST API refuses catalogs here
cd infra/terraform
terraform init
terraform plan
terraform apply
```

The first apply imports the three catalogs and creates everything below them. It also creates the service principals and pushes their OAuth secrets into the `stg`, `prd` and `producer` GitHub environments.

## Rotating secrets

Secrets live 180 days. `time_rotating` replaces them on the first apply after 90 days, and the new value goes straight to GitHub. If nobody applies for a while, run `terraform apply` before day 180.

## Never

- Change a catalog's owner away from a human who can log in. See ADR 0003 for how that went.
- Grant by hand. `databricks_grants` is authoritative, so the next apply removes it.
