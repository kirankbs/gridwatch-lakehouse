# 0003: Identity and governance on a workspace without an account console

- Status: accepted
- Date: 2026-12-23

## What I found

These came from probing the workspace, on top of ADR 0001:

- Groups created through the workspace SCIM API are workspace-local. `GRANT ... TO` a group fails with `PRINCIPAL_DOES_NOT_EXIST`, and so does granting to the built-in `users` group. `account users` works.
- Service principals created through the workspace API are account-level. They can be granted privileges and can own securables.
- The human user isn't metastore admin; an internal Databricks principal is. Whoever owns a catalog is the only one who can manage it.
- I moved a spike catalog's ownership to a service principal and then deleted that principal. That left a catalog nobody could alter or drop. I got it back by re-adding the same application id to the workspace and running `ALTER ... OWNER` as it. On a real catalog with data in it, that recovery path is the only one, and it isn't one I want to depend on.
- Governed tags (`databricks_tag_policy`) and `databricks_entity_tag_assignment` work.

## Decision

### Ownership

The human operator owns every catalog, schema and volume. `uc_env` takes `owner` as an input and sets it explicitly, so drift shows up in plan.

### Service principals

One per job:

| SP | Gets | Logs in from |
|---|---|---|
| `gridwatch-deployer-stg` / `-prd` | deploys and runs the bundle; write on bronze to ops, read/write on the landing volume. stg also gets `CREATE_SCHEMA` for integration-test schemas. | GitHub environments `stg`, `prd` |
| `gridwatch-producer` | `USE_CATALOG`, `USE_SCHEMA` on landing, read/write on `gridwatch_prd.landing.raw` only | GitHub environment `producer` |
| `gridwatch-agent-stg` / `-prd` | read and execute on gold | serving endpoint / app (Phase 8) |

### Grants

`databricks_grants` is authoritative per securable, so a grant made by hand disappears on the next apply. dev has no grants beyond the owner. Analysts are `account users` with read on gold in stg and prd. On Free Edition that's only me; in a real account it would be an account group.

`gridwatch-engineers` still exists, for workspace object ACLs on jobs, pipelines, Genie and the warehouse. Workspace-local groups work fine there.

### Secrets

Terraform creates the CI service principals' OAuth secrets with a 180-day lifetime, replaces them every 90 days on apply, and writes them straight into GitHub environment secrets. They pass through Terraform state (encrypted, in HCP Terraform) and never land in a laptop file or a terminal.

### Who runs Terraform

The operator, locally. Only the catalog owner can manage grants, and I'd rather not hand CI an owner credential to save one terminal command. CI runs static checks only.

### Catalogs

`infra/bootstrap/create_catalogs.sh` creates them with SQL. Terraform adopts them with `import` blocks and refuses to delete them (`prevent_destroy`). `storage_root` is ignored, since Free Edition assigns Default Storage and rejects any value.

## Consequences

- Losing the operator account loses management of every catalog. That's acceptable for a personal workspace. In a real account the owner would be an account group.
- A prd grant change needs a local apply by the owner. That's deliberate: it keeps the admin plane out of CI.
