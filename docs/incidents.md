# Incidents during the v2.0 build

Real problems found while building and migrating, with the root cause, the fix and the guard that stops them coming back.
★ = the 4 biggest migration incidents (mentioned in the CV).

| # | Where | What we saw | Root cause | Fix | Guard (so it cannot come back silently) |
|---|---|---|---|---|---|
| I1 | GitHub → Azure (P1) | Upload failed: `AADSTS700213` | GitHub sends an ID-format OIDC subject (`repo:owner@id/repo@id:ref:…`), not the classic `repo:owner/repo:…` | Added a federated credential with the ID-format subject | Credential for `main` created the same way before the merge |
| I2 | Azure → Snowflake | DQ rule AUD-F07 failed on SAP invoices (Parquet parse error) | ADLS Gen2 (hierarchical namespace) lists folders as 0-byte objects, and COPY tried to read them | `PATTERN = '.*[.][A-Za-z0-9]+'` on every COPY (only files with an extension) | In `05_load_procedures.sql`; waves 1–12 passed |
| I3 ★ | Airflow → Snowflake | `load_batch` failed: *Scoped transaction … incomplete and rolled back* (090232) | The Airflow Snowflake session runs with autocommit off, so the COPY inside the procedure was never committed | `autocommit=True` on the SQL tasks | In the DAG; every run since is green |
| I4 ★ | Azure → Snowflake (P3) | Quality gate blocked: 9 × AUD-F05 "uploaded but not loaded", although the files were loaded | On Azure, Snowpipe reports the file name relative to the pipe folder, so `risk_events/` was missing and names did not match the registry | Collector rebuilds the full path from `STAGE_LOCATION`; duplicate check uses `ENDSWITH` | In `05_load_procedures.sql`; waves 2, 5 and 12 passed |
| I5 ★ | GitHub → Azure (P1) | Day-one files uploaded twice | The first push started about 5 minutes late; a "retrigger" empty commit started a second upload into a new commit folder | Dry run, then `az storage blob delete-batch` on the extra folder; extra registry rows deleted | Rule: wait up to 5 minutes before retriggering; before a release merge, `git diff --stat origin/main..branch -- data/` and `[skip ci]` when nothing should upload |
| I6 ★ | dbt (Gold) | Test `assert_spend_reconciles_to_staging` failed after a test reset | Incremental models kept the old rows while staging had only the new data | DAG parameter `full_refresh` → `dbt build --full-refresh` | The DAG error now names the failing dbt tests (read from `run_results.json`), so the cause is never hidden in a long log |
| I7 | Airflow | UI warning "scheduler not running"; then port conflicts on restart | The scheduler stopped while the web server and triggerer kept running | Stopped every Airflow process (`pkill -f airflow`) and started `airflow standalone` again in its own terminal tab | Airflow runs alone in one tab; managed Airflow planned for later |
| I8 | Snowflake stream | No risk alerts, although stream events were loaded | The stream task was suspended (one scheduler only), so nothing processed the events | New DAG task `process_risk_events` before the DQ checks | Waves 12–14 and the smoke test processed automatically |

## Planned drills (both passed)

| Drill | Break | Detected | Recovered |
|---|---|---|---|
| Wave 13 | Event Grid filter pointed to a wrong folder | AUD-F05 → quality gate red | Filter fixed, `ALTER PIPE … REFRESH PREFIX` |
| Wave 14 | Data Factory lost write access to `archive` | `archive_files` failed, Airflow retry | Role restored, automatic retry succeeded |

Lesson from wave 13: `ALTER PIPE … REFRESH` with `MODIFIED_AFTER` loaded nothing; pointing `PREFIX` at the exact folder of the missed file worked and touches nothing else.
