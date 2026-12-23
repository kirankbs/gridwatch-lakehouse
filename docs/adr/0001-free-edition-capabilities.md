# 0001: What Databricks Free Edition actually allows

- Status: accepted
- Date: 2026-12-23
- Workspace: Free Edition, AWS eu-west-1, Databricks CLI 1.33.0

I ran every row below against the workspace itself. Forum threads said outbound internet was blocked; here it isn't. Catalog creation works in SQL but not through the API, which nobody mentioned.

## Results

| Capability | Result | Consequence |
|---|---|---|
| `CREATE CATALOG` via SQL | works (Default Storage) | catalogs are created by a SQL bootstrap step |
| Catalog via REST API / Terraform | **refused**: "Please use the UI to create a catalog with Default Storage", even with `storage_root` set to the managed location | Terraform adopts catalogs with `import` and manages everything below them |
| External locations, storage credentials | only `__databricks_managed_storage_location` | managed tables and volumes only |
| Schemas, managed volumes via REST | work | Terraform-managed |
| UC tags (`SET TAGS`), metric views (`WITH METRICS LANGUAGE YAML`) | work | governance tags and metric views are in scope |
| Workspace groups | only `admins`, `users` exist; SCIM groups API available | Terraform creates `gridwatch-*` groups |
| Workspace service principal + OAuth secret (`service-principal-secrets-proxy`) | works, secret valid 2 years | CI authenticates as a service principal with OAuth M2M |
| GitHub OIDC workload identity federation | no account console, so no account-level federation policy | not used; revisit if a workspace-level policy API appears |
| Files API upload from outside, nested dirs auto-created, `overwrite=false` | works | the producer writes straight into a UC Volume |
| Serverless egress to `api.energy-charts.info`, `api.open-meteo.com`, `pypi.org`, `api.github.com` | **works** (HTTP 200) | see ADR 0002 for why ingestion still runs outside |
| Serverless runtime | Spark 4.2.0 server-side, Python 3.12 | local tests pin `pyspark` 4.2 |
| Serverless environment 5 + `mlflow==3.19.0`, `lightgbm==4.7.0` | installs and runs; registry URI `databricks-uc` | ML jobs use environment 5 with pinned deps |
| SDP pipeline, serverless, deployed by bundle (direct engine) | works | one pipeline per env, triggered |
| Auto Loader `singleVariantColumn` on the landing volume | works | bronze keeps each envelope as one VARIANT column |
| `variant_explode` in a select expression | **fails**: it is a table-valued function | explode with `explode(cast(v as array<variant>))` |
| `genie_agents` bundle resource incl. benchmarks, column configs, instructions | works | the Genie agent is bundle-managed |
| Genie benchmark eval API (`genie-create-eval-run`, Beta) | works, 1/1 correct on spike | the CI Genie gate uses the native eval run, not a custom scorer |
| Genie Conversation API | works | agent tool calls Genie over the API |
| Foundation Model APIs | `gpt-oss-120b`, `llama-3-3-70b`, `llama-4-maverick`, `qwen3-next-80b`, `qwen35-122b`, `gemma-3-12b`, embeddings `gte-large-en` | agent LLM picked from these; no Claude endpoints |
| System tables | `billing`, `lakeflow`, `query`, `serving`, `access`, `compute`, `storage` readable | cost and pipeline-health dashboards come from system tables |
| Deployment history (Beta) | warns for `genie_agents` resources, deploy still succeeds | ignore the warning |

## Not yet verified

Each gets checked in the phase that first needs it:
- Custom model serving endpoint (CPU) for the agent: Phase 8.
- Databricks Apps: Phase 8.
- Agent Bricks Supervisor Agent: Phase 8.
- Data quality monitoring: Phase 5.
- Terraform provider resources below the catalog: Phase 2.

## Upstream API facts

- Energy-Charts:
  - Rate limit is 2 requests/min per endpoint, burst 4. `/price` allows a burst of only 2, and limits drop under load.
  - 429 responses carry `Retry-After`. 503s are frequent and transient.
  - A full incremental poll of 5 zones takes about 3 minutes.
- Licences:
  - Energy-Charts data is CC BY 4.0 with attribution to energy-charts.info.
  - Day-ahead prices for DE-LU, FR, NL, AT and CH are CC BY 4.0 from Bundesnetzagentur | SMARD.de.
  - Open-Meteo is CC BY 4.0.
- Resolution:
  - `public_power` is PT15M for DE-LU, FR, NL and AT, and PT1H for CH.
  - `price` is PT15M for all zones.
  - Payload timestamps are local time with an offset.
