# S2C Azure + Airflow orchestration

Azure landing (ADLS Gen2, Event Grid, ADF) and Airflow orchestration for the
S2C data platform.

Part of a three-repo project:
- [s2c-snowflake-data-source](https://github.com/diponkarsinha/s2c-snowflake-data-source): source data, ingestion, 27 data quality checks
- [s2c-dbt-analytics](https://github.com/diponkarsinha/s2c-dbt-analytics): dbt models, tests, KPIs
- **s2c-azure-airflow-orchestration** (this repo): Azure infrastructure and the Airflow DAG

## Status
In progress: Phase 1 (storage)

## Documents
- [Project charter](docs/project_charter.md)
- [Baseline v1 numbers](docs/baseline_v1/)
- [Requirements](docs/requirements.md)
- [Cost estimate](docs/cost_estimate.md)
- [Design document](docs/design.md)
- [Backlog board](https://github.com/users/diponkarsinha/projects/1)

## Azure health dashboard

One shared Azure dashboard (`s2c-dev-health`) for the platform: storage size, Event Grid delivered vs failed, ADF archive runs succeeded vs failed, budget and accumulated cost, plus links to Airflow, Snowflake and GitHub Actions. Exported as code in [`azure/dashboard.json`](azure/dashboard.json) (IDs replaced).

![Azure health dashboard](docs/images/azure/43-dashboard.png)

## Testing and traceability

12-wave regression (214/214 planted issues caught), 1:1 reconciliation with v1.0, two failure drills on production, every requirement traced to a test.
→ [Test results](docs/test_results.md) · [Traceability matrix](docs/traceability_matrix.md) · [Incidents](docs/incidents.md)
