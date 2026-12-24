locals {
  envs = {
    dev = { catalog = "gridwatch_dev", deployer = null, producer = null, agent = null }
    stg = { catalog = "gridwatch_stg", deployer = "deployer_stg", producer = null, agent = "agent_stg" }
    prd = { catalog = "gridwatch_prd", deployer = "deployer_prd", producer = "producer", agent = "agent_prd" }
  }

  # ci = true: CI logs in as it, so it gets an OAuth secret pushed to a GitHub environment.
  service_principals = {
    deployer_stg = { name = "gridwatch-deployer-stg", sql = true, ci_environment = "stg" }
    deployer_prd = { name = "gridwatch-deployer-prd", sql = true, ci_environment = "prd" }
    producer     = { name = "gridwatch-producer", sql = false, ci_environment = "producer" }
    agent_stg    = { name = "gridwatch-agent-stg", sql = true, ci_environment = null }
    agent_prd    = { name = "gridwatch-agent-prd", sql = true, ci_environment = null }
  }

  ci_principals = { for k, v in local.service_principals : k => v if v.ci_environment != null }

  schemas = {
    landing = "Raw API responses as landed by the producer."
    bronze  = "Landed envelopes, append-only, one row per file."
    silver  = "Typed, deduplicated time series and dimensions."
    gold    = "Analyst-facing facts, metric views, predictions and agent functions."
    ml      = "Feature tables and registered models."
    ops     = "Pipeline event logs, quality results, cost and freshness views."
  }
}
