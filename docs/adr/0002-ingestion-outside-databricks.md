# 0002: Poll upstream APIs from GitHub Actions, not from Databricks

- Status: accepted
- Date: 2026-12-23

## Context

ADR 0001 showed serverless compute can reach both upstream APIs, so the producer could run as a Databricks job.

I still don't want it there:
- A poll spends most of its ~3 minutes waiting out Energy-Charts' 2 req/min limit and retrying 503s.
- At a 15-minute cadence that is about 5 hours of serverless time a day spent sleeping.
- Free Edition has a daily fair-use quota. Once it is exhausted, compute is shut down until the next day, and that would take the pipeline, ML jobs and Genie down with it.
- Egress goes through an unpublished allowlist that has changed under people before. Building on it is a bet I'd lose eventually.

## Decision

- A scheduled GitHub Actions workflow runs `gridwatch-produce incremental` and writes envelopes into `/Volumes/gridwatch_prd/landing/raw` through the Files API.
- It authenticates as the `gridwatch-producer` service principal, which can only write to that volume.
- The pipeline reads the volume with Auto Loader.

## Consequences

- Polling costs no Databricks quota. GitHub Actions minutes are free for public repos.
- Landing files are the replay log. Bronze can be rebuilt from them at any time.
- GitHub cron is best effort: runs start late and are sometimes dropped under load. The freshness SLA is set at 2h, not 15 min. The silver revision window absorbs missed runs because every poll re-fetches the previous day.
- If GitHub-side scheduling proves too unreliable, the same CLI can run as a Databricks job. It is the same code with `GRIDWATCH_WRITER=volume` and a different trigger.
