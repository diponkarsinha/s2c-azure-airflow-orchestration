# Traceability matrix (v2.0)

Every requirement is linked to where it is built and how it was proven.
House IDs: **G** GitHub · **A** Azure · **S** Snowflake · **D** dbt · **F** Airflow. Pipes **P1–P10** are the connections between houses.

Evidence: [test_results.md](test_results.md) · [incidents.md](incidents.md)

| ID | Requirement | Built in | Test | Evidence | Status |
|---|---|---|---|---|---|
| R1 | No stored secrets anywhere | G → A (P1): GitHub OIDC federated credentials · A: Key Vault for Airflow connections · S: key-pair service users | Push to `main` uploads without any password; Airflow reads connections from Key Vault | Upload runs green on `azure-landing` and `main`; incident I1 | Pass |
| R2 | Source files land in Azure, split into batch and stream | G → A (P1, P2): uploader with `LANDING=azure`, `landing/batch/`, `landing/stream/` | Day-one load of 14 files | 14 files in ADLS and in `AUDIT.FILE_REGISTRY` | Pass |
| R3 | Stream files load automatically, without a scheduler | A → S (P3): Event Grid → storage queue → Snowpipe auto-ingest | Wave 2 and smoke test | Wave 2: 41 rows · smoke event: 559 → 560 | Pass |
| R4 | Every file loads exactly once | S: COPY load history + stage paths per commit · F: `check_new_files` watermark | Day one vs generator; second trigger with no new files | 3,244 PO lines and 2,451 invoice lines = generator; repeat runs skipped | Pass |
| R5 | Bad data never reaches Gold | S: 27 DQ rules + `V_PIPELINE_GATE` · F: `check_gate` stops the run | 12 waves with 214 planted issues | 214 / 214 caught, 0 missed | Pass |
| R6 | A missed notification is detected and recoverable | S: rule AUD-F05 + `ALTER PIPE … REFRESH` | Wave 13 drill | Gate red, then recovered to 561, no data loss | Pass |
| R7 | Gold matches Silver | D: test `assert_spend_reconciles_to_staging` | Every dbt build | Caught stale incremental models after a reset (incident I6) | Pass |
| R8 | The migration changes no business numbers | Whole route v2.0 vs v1.0 | Table-by-table reconciliation | 13 / 13 RAW tables + FCT_SPEND identical | Pass |
| R9 | One scheduler, with automatic retries | F: `s2c_daily` (retries = 2) · S: Snowflake tasks suspended | `SHOW TASKS` · wave 14 drill | All tasks suspended · retry succeeded after a permission failure | Pass |
| R10 | Loaded files are archived | A (P8): Data Factory `pl_archive_loaded` with a `since` watermark | ADF test run · every DAG run | 43 files moved landing → archive; wave 14 file archived | Pass |
| R11 | Stream events are processed into alerts | F: `process_risk_events` task · S: `SP_PROCESS_RISK_EVENTS` | Waves 2 and 12 | Spike alert raised · 503 processed, 5 dead-lettered, 92 alerts | Pass |
| R12 | Cost stays under €1 a month | A: budget, anomaly alert, Azure Policy (location, SKU, types, tags) | Cost analysis | €0.19 this month, forecast €0.52, no alerts | Pass |
| R13 | No private data in the public repos | Sanitised exports · noreply commit email · blurred screenshots | `grep` checks before every commit | Subscription and tenant IDs and the tenant domain replaced in `azure/dashboard.json` | Pass |
| R14 | Failures send an alert to a person | F: email or Slack on failure | Wave 14 drill | Not built yet | **Open (v2.1)** |
