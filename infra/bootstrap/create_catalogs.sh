#!/usr/bin/env bash
# Creates the gridwatch catalogs with SQL; Free Edition refuses Default Storage catalogs over REST.
# Idempotent. Run as the human owner, once, before the first terraform apply.
#
#   DATABRICKS_CONFIG_PROFILE=gridwatch infra/bootstrap/create_catalogs.sh [dev stg prd]
set -euo pipefail

if (($#)); then envs=("$@"); else envs=(dev stg prd); fi

warehouse_id="${DATABRICKS_WAREHOUSE_ID:-$(
  databricks warehouses list -o json |
    python3 -c 'import json,sys; print(next(w["id"] for w in json.load(sys.stdin) if w["name"] == "Serverless Starter Warehouse"))'
)}"

for env in "${envs[@]}"; do
  case "$env" in dev | stg | prd) ;; *) echo "unknown env: $env" >&2; exit 2 ;; esac
  catalog="gridwatch_${env}"
  body=$(python3 -c 'import json,sys; print(json.dumps({"warehouse_id": sys.argv[1], "statement": f"CREATE CATALOG IF NOT EXISTS {sys.argv[2]}", "wait_timeout": "50s"}))' "$warehouse_id" "$catalog")
  state=$(databricks api post /api/2.0/sql/statements --json "$body" |
    python3 -c 'import json,sys; s=json.load(sys.stdin)["status"]; print(s["state"], s.get("error", {}).get("message", ""))')
  echo "$catalog: $state"
  [[ "$state" == SUCCEEDED* ]] || exit 1
done
