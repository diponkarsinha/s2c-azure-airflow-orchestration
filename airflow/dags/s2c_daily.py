"""
s2c_daily - the single orchestrator of the S2C platform.
Airflow decides WHEN and in WHICH ORDER; Snowflake, dbt and ADF do the work.

  check_new_files -> load_batch -> collect_load_history -> run_dq -> check_gate
                  -> dbt_build -> archive_files (ADF) -> refresh_power_bi (placeholder)

* Batch files (landing/batch) are loaded here. Stream files (landing/stream) are
  auto-ingested by Snowpipe via Event Grid and need no task.
* Connections snowflake_s2c and adf_s2c come from Azure Key Vault (secrets backend);
  no password or key is stored in this repo.
* Watermark: "since" = start of the last successful run, so each run only handles
  files registered / landed after it.
"""
from __future__ import annotations

import base64
import os
import subprocess
from datetime import timedelta

import pendulum
from airflow.decorators import dag, task
from airflow.exceptions import AirflowFailException
from airflow.operators.empty import EmptyOperator
from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator
from airflow.providers.microsoft.azure.operators.data_factory import AzureDataFactoryRunPipelineOperator
from airflow.providers.snowflake.hooks.snowflake import SnowflakeHook

SF_CONN = "snowflake_s2c"
ADF_CONN = "adf_s2c"
RESOURCE_GROUP = "rg-s2c-dev"
FACTORY = "adf-s2c-dev"
DBT_DIR = os.path.expanduser("~/s2c-dbt-analytics")
DBT_BIN = os.path.expanduser("~/.venvs/dbt/bin/dbt")

SINCE = (
    "{{ (prev_start_date_success or macros.datetime(2000, 1, 1))"
    ".strftime('%Y-%m-%dT%H:%M:%SZ') }}"
)

default_args = {
    "owner": "diponkar",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=30),
    "email_on_failure": False,
}


@dag(
    dag_id="s2c_daily",
    description="Load batch files, DQ checks, gate, dbt build, archive (ADF)",
    schedule="0 6 * * *",
    start_date=pendulum.datetime(2026, 11, 1, tz="Europe/Prague"),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    params={"force": False, "full_refresh": False},
    tags=["s2c", "snowflake", "dbt", "adf"],
)
def s2c_daily():

    @task.short_circuit
    def check_new_files(since: str, force: str) -> bool:
        """Skip the whole run if nothing new was registered (unless force=True)."""
        force = str(force).strip().lower() == "true"
        n = SnowflakeHook(snowflake_conn_id=SF_CONN).get_first(
            "select count(*) from AUDIT.FILE_REGISTRY where REGISTERED_AT > %(since)s::timestamp_tz",
            parameters={"since": since},
        )[0]
        print(f"{n} file(s) registered since {since}; force={force}")
        return force or n > 0

    load_batch = SQLExecuteQueryOperator(
        task_id="load_batch", conn_id=SF_CONN, autocommit=True, sql="CALL AUDIT.SP_LOAD_BATCH()"
    )
    collect_load_history = SQLExecuteQueryOperator(
        task_id="collect_load_history", conn_id=SF_CONN, autocommit=True, sql="CALL AUDIT.SP_COLLECT_LOAD_HISTORY()"
    )
    process_risk_events = SQLExecuteQueryOperator(
        task_id="process_risk_events", conn_id=SF_CONN, autocommit=True,
        sql="CALL STREAMING.SP_PROCESS_RISK_EVENTS()",
    )
    run_dq = SQLExecuteQueryOperator(
        task_id="run_dq", conn_id=SF_CONN, autocommit=True, sql="CALL AUDIT.SP_RUN_DQ(TRUE)"
    )

    @task
    def check_gate() -> str:
        """Stop before Gold if blocking data-quality issues are open (no retry)."""
        status, issues = SnowflakeHook(snowflake_conn_id=SF_CONN).get_first(
            "select GATE_STATUS, OPEN_BLOCKING_ISSUES from AUDIT.V_PIPELINE_GATE"
        )
        print(f"gate={status}, open blocking issues={issues}")
        if status != "PASS":
            raise AirflowFailException(
                f"Gate {status}: {issues} blocking issue(s). See AUDIT.V_DQ_OPEN_FAILURES."
            )
        return status

    @task(execution_timeout=timedelta(minutes=45))
    def dbt_build(full_refresh: str) -> None:
        """Run dbt build (staging -> marts + tests) with the CI profile and the Key Vault key.
        full_refresh=True rebuilds incremental models from scratch (use once after a RAW reset)."""
        extra = SnowflakeHook.get_connection(SF_CONN).extra_dejson
        key = extra["private_key_content"]
        if "BEGIN" not in key:
            key = base64.b64decode(key).decode()
        env = {
            **os.environ,
            "DBT_PROFILES_DIR": f"{DBT_DIR}/ci",
            "SNOWFLAKE_ACCOUNT": extra["account"],
            "SNOWFLAKE_DBT_USER": "S2C_DBT_SVC",
            "SNOWFLAKE_PRIVATE_KEY": key,
            "SNOWFLAKE_DATABASE": extra["database"],
        }
        cmd = [DBT_BIN, "build", "--fail-fast"]
        if str(full_refresh).strip().lower() == "true":
            cmd.append("--full-refresh")
        print("Running: dbt " + " ".join(cmd[1:]))
        r = subprocess.run(cmd, cwd=DBT_DIR, env=env,
                           capture_output=True, text=True)
        print(r.stdout[-20000:])
        print(r.stderr[-5000:])
        if r.returncode != 0:
            try:
                import json
                with open(f"{DBT_DIR}/target/run_results.json") as fh:
                    res = json.load(fh)["results"]
                bad = [f'{x["unique_id"]}: {x["message"]}' for x in res if x["status"] in ("error", "fail")]
            except Exception as e:
                bad = [f"could not read run_results.json: {e}"]
            raise RuntimeError("dbt build failed: " + " | ".join(bad))

    archive_files = AzureDataFactoryRunPipelineOperator(
        task_id="archive_files",
        azure_data_factory_conn_id=ADF_CONN,
        resource_group_name=RESOURCE_GROUP,
        factory_name=FACTORY,
        pipeline_name="pl_archive_loaded",
        parameters={"since": SINCE},
        wait_for_termination=True,
        check_interval=15,
        timeout=1800,
    )

    refresh_power_bi = EmptyOperator(task_id="refresh_power_bi")

    (
        check_new_files(SINCE, "{{ params.force }}")
        >> load_batch
        >> collect_load_history
        >> process_risk_events
        >> run_dq
        >> check_gate()
        >> dbt_build("{{ params.full_refresh }}")
        >> archive_files
        >> refresh_power_bi
    )


s2c_daily()
