from prefect import flow, task, get_run_logger
import subprocess
import os

DBT_DIR = os.path.join(os.path.dirname(__file__), "../dbt/telemetry_dbt")

@task
def run_dbt_staging():
    logger = get_run_logger()
    logger.info("Running dbt staging models...")
    result = subprocess.run(
        ["dbt", "run", "--select", "staging"],
        cwd=DBT_DIR, capture_output=True, text=True
    )
    logger.info(result.stdout)
    if result.returncode != 0:
        raise Exception(result.stderr)

@task
def run_dbt_marts():
    logger = get_run_logger()
    logger.info("Running dbt mart models...")
    result = subprocess.run(
        ["dbt", "run", "--select", "marts"],
        cwd=DBT_DIR, capture_output=True, text=True
    )
    logger.info(result.stdout)
    if result.returncode != 0:
        raise Exception(result.stderr)

@task
def run_dbt_tests():
    logger = get_run_logger()
    result = subprocess.run(
        ["dbt", "test"], cwd=DBT_DIR, capture_output=True, text=True
    )
    logger.info(result.stdout)
    if result.returncode != 0:
        raise Exception(result.stderr)

@flow(name="dbt-telemetry-pipeline", log_prints=True)
def dbt_pipeline():
    staging = run_dbt_staging()
    marts = run_dbt_marts(wait_for=[staging])
    run_dbt_tests(wait_for=[marts])

if __name__ == "__main__":
    dbt_pipeline()
