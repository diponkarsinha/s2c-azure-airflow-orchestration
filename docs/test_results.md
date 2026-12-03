# v2.0 test results

Release `v2.0` · Azure landing (ADLS Gen2, Event Grid, Data Factory, Key Vault) + Airflow orchestration · tested 2026-12-02 to 2026-12-03

| Test | Result |
|---|---|
| Regression: 12 delivery waves, 214 planted data issues | **214 / 214 caught, 0 missed** |
| Reconciliation with v1.0 (S2C_DEV baseline) | **13 / 13 RAW tables match · FCT_SPEND identical** |
| Production smoke test after cutover | **Pass** (gate PASS, 0 blocking issues) |
| Failure drill 13: missed event notification | **Detected and recovered, no data loss** |
| Failure drill 14: archive loses storage permission | **Airflow retried and succeeded** |
| Cost during testing | **€0.19 this month** (forecast €0.52, budget €1) |

Full requirement-to-test map: [traceability_matrix.md](traceability_matrix.md) · What broke and how it was fixed: [incidents.md](incidents.md)

---

## 1. Regression: 12 waves on the Azure route

Method: reset the test database (S2C_AZ) to empty, load day one, then drop each wave with `drop_wave.py N --push` → GitHub Actions uploads to ADLS → Airflow `s2c_daily` → `check_planted.py` compares what was caught with the answer key (`answer_key/planted_issues.csv`).

| Wave | What it tests | Caught by | Running total (audit / DQ / stream) |
|---|---|---|---|
| 1 | Normal daily batch | audit | 12 |
| 2 | Risk stream: normal events + one spike | stream alerts | 13 |
| 3 | Exact duplicate file | AUD-F02 | 14 |
| 4 | Same content, different name | AUD-F04 (MD5) | 15 |
| 5 | Same name, different content (batch + stream) | AUD-F03 | 17 |
| 6 | Bad rows | DQ rules | 22 |
| 7 | Late, changed and deleted records (18 issues) | dbt (lookback, latest version, delete flag) | 22 |
| 8 | Supplier master changes (9 issues) | dbt (SCD2 snapshot, golden ID per VAT) | 22 |
| 9 | Schema drift (batch + stream) | audit | 24 |
| 10 | Contract and sourcing updates | audit | 25 |
| 11 | Empty, header-only and bulk files | audit | 28 |
| 12 | Stream chaos + manual Excel + FX | stream (508 read, 503 processed, 5 dead-lettered, 92 alerts) | 37 |

**Final: 37 caught by audit / DQ / stream + 177 covered by dbt tests = 214. MISSED 0 · not yet 0.**

Notes
- `check_planted.py` matches on file name, so a later wave that re-sends a wave-1 file name shows as MISSED until that wave is dropped (PI-0146, PI-0153, PI-0154). Verified against the answer key; all three turned to caught on their own waves.
- Always run the check after the Airflow run is green; checking earlier gives a false miss (seen once on wave 4).

## 2. Reconciliation: v2.0 (S2C_AZ) vs v1.0 (S2C_DEV)

| Table | v2.0 | v1.0 | Result |
|---|---:|---:|---|
| SAP_PO_ITEMS | 22,882 | 22,882 | MATCH |
| SAP_INVOICES | 2,541 | 2,541 | MATCH |
| SAP_SUPPLIERS | 417 | 417 | MATCH |
| SAP_COST_CENTERS | 21 | 21 | MATCH |
| SAP_FX_RATES | 23 | 23 | MATCH |
| ARIBA_SOURCING_REQUESTS | 6 | 6 | MATCH |
| ARIBA_SOURCING_EVENTS | 2 | 2 | MATCH |
| ARIBA_CONTRACTS | 2 | 2 | MATCH |
| ARIBA_CONTRACT_APPROVALS | 579 | 579 | MATCH |
| RISK_ESG | 1 | 1 | MATCH |
| RISK_EVENTS | 559 | 559 | MATCH |
| REF_CATEGORIES | 26 | 26 | MATCH |
| MANUAL_SAVINGS | 132 | 132 | MATCH |
| **MARTS.FCT_SPEND** | **2,541 rows · 471,081,775.36** | **2,541 rows · 471,081,775.36** | **MATCH** |

The migration changed the route, not the numbers.

## 3. Production smoke test (after cutover to S2C_DEV)

One new stream event (`RSK-2026120301`) pushed through the full route:
GitHub Actions (OIDC) → ADLS `landing/stream/` → Event Grid → Snowpipe → Airflow (9 tasks).

| Check | Result |
|---|---|
| RAW.RISK_EVENTS in S2C_DEV | 559 → 560 |
| Test database (pipe paused) | stayed 559, no double load |
| Airflow run | all 9 tasks green |
| Quality gate | PASS, 0 blocking issues |
| Event processed by `process_risk_events` | yes (1 row in STREAMING.RISK_EVENT_LOG) |

## 4. Failure drills on production

### Wave 13: missed event notification
| Step | What happened |
|---|---|
| Break | Event Grid filter changed to a folder that does not exist (`stream-DRILL/`) |
| Effect | Drill event uploaded and registered, but never loaded (RAW stayed 560) |
| Detect | After 30 minutes, rule AUD-F05 ("uploaded but not loaded") fired → `check_gate` red → dbt and archive did not run |
| Fix | Filter restored to `/blobServices/default/containers/landing/blobs/stream/` |
| Recover | `ALTER PIPE … REFRESH PREFIX = '<folder of the missed file>'` → RAW 561 |
| Close | Issue acknowledged with the reason → next run all green |

### Wave 14: archive loses storage permission
| Step | What happened |
|---|---|
| Break | Removed Data Factory's Storage Blob Data Contributor role on the `archive` container |
| Effect | `archive_files` failed → Airflow set it to `up_for_retry` (retries = 2, 5 minutes apart) |
| Fix | Role recreated during the retry delay |
| Recover | Automatic retry succeeded → run green, file archived |
| Gap | No failure email yet: alerting is planned for v2.1 |

## 5. Cost

€0.19 so far this month (Data Factory €0.16 from about 15 test runs, storage €0.02, Event Grid and Key Vault below €0.01). Forecast €0.52, budget €1, no budget or anomaly alerts.
