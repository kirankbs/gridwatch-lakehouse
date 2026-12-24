# gridwatch-lakehouse

European power grid lakehouse on Databricks: raw ingestion, Spark Declarative Pipelines (bronze → silver → gold), load and price forecasting, metric views, a Genie space and a grid-analyst agent.

Data: [Energy-Charts](https://energy-charts.info) (CC BY 4.0, Fraunhofer ISE; price data from Bundesnetzagentur | SMARD.de) and [Open-Meteo](https://open-meteo.com) (CC BY 4.0).

## Layout

| Path | What |
|---|---|
| `src/gridwatch/producer/` | `gridwatch-produce`: polls the APIs, lands JSON envelopes in a UC Volume. Runs on GitHub Actions ([ADR 0002](docs/adr/0002-ingestion-outside-databricks.md)). |
| `src/gridwatch/transforms/` | Pure PySpark functions; everything the pipeline does lives here so it can be unit-tested. |
| `src/gridwatch/pipelines/` | Thin Spark Declarative Pipeline definitions that call `transforms`. |
| `resources/` | Bundle resources: pipeline, jobs. |
| `infra/` | Catalog bootstrap and Terraform for Unity Catalog, identities and GitHub environments. |

## Environments

One Free Edition workspace, three catalogs: `gridwatch_dev`, `gridwatch_stg`, `gridwatch_prd`.

| Target | Who deploys | Runs as | Schedules |
|---|---|---|---|
| `dev` | you, from the laptop | you | paused (development mode) |
| `stg` | CI on every merge to `main` | `gridwatch-deployer-stg` SP | paused; CI triggers a smoke run |
| `prd` | CI after approval on the `prd` GitHub environment | `gridwatch-deployer-prd` SP | live |

## Working on it

```bash
make sync          # uv env with producer + local Spark, pre-commit hooks
make lint test     # ruff, pyright, unit tests (needs Java 21 for Spark)
databricks auth login --host <workspace-url> --profile gridwatch
export DATABRICKS_CONFIG_PROFILE=gridwatch
make produce-dev   # one real poll into gridwatch_dev
make deploy-dev && databricks bundle run refresh
```
