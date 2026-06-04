import pandas as pd
from sqlalchemy import create_engine
import os
from dotenv import load_dotenv

load_dotenv()

engine = create_engine(
    f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}"
    f"@{os.getenv('POSTGRES_HOST')}:{os.getenv('POSTGRES_PORT')}/{os.getenv('POSTGRES_DB')}"
)

df = pd.read_csv("dummy_data/telemetry_events.csv")
df["timestamp"] = pd.to_datetime(df["timestamp"])

df.to_sql(
    "telemetry_events",
    engine,
    schema="raw",
    if_exists="append",
    index=False,
    method="multi",
    chunksize=500
)

print(f"Loaded {len(df)} rows into raw.telemetry_events")

with engine.connect() as conn:
    result = conn.execute("SELECT COUNT(*) FROM raw.telemetry_events")
    print(f"Row count in DB: {result.scalar()}")
