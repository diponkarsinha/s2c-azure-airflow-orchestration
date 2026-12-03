# v2.0 test results (2026-12-03)

## Regression: 12 waves on S2C_AZ (Azure landing + Airflow)
- 214 planted issues: 37 caught by audit/DQ/stream + 177 covered by dbt
- MISSED: 0 · not yet: 0

## Reconciliation: S2C_AZ vs S2C_DEV (v1.0 baseline)
- RAW: 13 of 13 tables MATCH (e.g. SAP_PO_ITEMS 22,882 · SAP_INVOICES 2,541 · RISK_EVENTS 559)
- MARTS.FCT_SPEND: 2,541 rows, total 471,081,775.36 on both -> MATCH
