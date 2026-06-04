from prefect import flow, task, get_run_logger
import pandas as pd
from sqlalchemy import create_engine
from google.cloud import bigquery
import os
from dotenv import load_dotenv

load_dotenv()

TABLES_TO_SYNC = ["stg_sessions", "login_funnel"]

@task
def sync_table(table_name: str):
    logger = get_run_logger()
    engine = create_engine(
        f"postgresql://analytics:analytics123@localhost:5432/telemetry"
    )
    df = pd.read_sql(f"SELECT * FROM marts.{table_name}", engine)
    bq_client = bigquery.Client(project=os.getenv("GCP_PROJECT_ID"))
    table_ref = f"{os.getenv('GCP_PROJECT_ID')}.{os.getenv('BQ_DATASET')}.{table_name}"
    job = bq_client.load_table_from_dataframe(
        df, table_ref,
        job_config=bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
    )
    job.result()
    logger.info(f"Synced {len(df)} rows to {table_ref}")

@flow(name="bigquery-sync", log_prints=True)
def bq_sync():
    for table in TABLES_TO_SYNC:
        sync_table(table)

if __name__ == "__main__":
    bq_sync()
