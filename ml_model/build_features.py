import pandas as pd
import numpy as np
import json
from sqlalchemy import create_engine
import os
from dotenv import load_dotenv

load_dotenv()

engine = create_engine(
    f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}"
    f"@{os.getenv('POSTGRES_HOST')}:{os.getenv('POSTGRES_PORT')}/{os.getenv('POSTGRES_DB')}"
)

def extract_features():
    df = pd.read_sql(
        "SELECT * FROM raw.telemetry_events ORDER BY session_id, timestamp",
        engine
    )
    df["props"] = df["properties"].apply(
        lambda x: json.loads(x) if isinstance(x, str) else x or {}
    )
    df["timestamp"] = pd.to_datetime(df["timestamp"])

    features = []
    for session_id, grp in df.groupby("session_id"):
        grp = grp.sort_values("timestamp")
        label = int("submit_success" in grp["event_type"].values)

        username_events = grp[grp["event_type"] == "username_progress"]
        u_blur = grp[grp["event_type"] == "username_blur"]
        pw_events = grp[grp["event_type"] == "password_progress"]

        max_username_pct = username_events["props"].apply(
            lambda p: p.get("completion_pct", 0)).max() if len(username_events) else 0
        max_username_chars = username_events["props"].apply(
            lambda p: p.get("char_count", 0)).max() if len(username_events) else 0
        username_time_ms = username_events["props"].apply(
            lambda p: p.get("time_in_field_ms", 0)).max() if len(username_events) else 0
        did_delete = u_blur["props"].apply(
            lambda p: int(p.get("did_delete_retype", False))).max() if len(u_blur) else 0
        max_pw_chars = pw_events["props"].apply(
            lambda p: p.get("char_count", 0)).max() if len(pw_events) else 0
        pw_time_ms = pw_events["props"].apply(
            lambda p: p.get("time_in_field_ms", 0)).max() if len(pw_events) else 0

        session_start = grp["timestamp"].min()
        first_keystroke = username_events["timestamp"].min() if len(username_events) else None
        time_to_first_keystroke_ms = int(
            (first_keystroke - session_start).total_seconds() * 1000
        ) if first_keystroke else 0

        features.append({
            "session_id": session_id,
            "max_username_pct": max_username_pct,
            "max_username_chars": max_username_chars,
            "username_time_ms": username_time_ms,
            "did_delete_retype": did_delete,
            "max_pw_chars": max_pw_chars,
            "pw_time_ms": pw_time_ms,
            "time_to_first_keystroke_ms": time_to_first_keystroke_ms,
            "platform_ios": int(grp["platform"].iloc[0] == "ios"),
            "label": label
        })

    feature_df = pd.DataFrame(features)
    os.makedirs("ml_model", exist_ok=True)
    feature_df.to_csv("ml_model/session_features.csv", index=False)
    print(f"Built {len(feature_df)} session feature rows")
    print(f"Label distribution:\n{feature_df['label'].value_counts()}")
    return feature_df

if __name__ == "__main__":
    extract_features()
