import uuid
import random
import json
import pandas as pd
from datetime import datetime, timedelta
from faker import Faker
import os
from dotenv import load_dotenv

load_dotenv()

fake = Faker()
random.seed(int(os.getenv("RANDOM_STATE", 42)))

NUM_SESSIONS = 1000
START_DATE = datetime.now() - timedelta(days=90)
PLATFORMS = ["ios", "android"]
APP_VERSIONS = ["2.0.0", "2.1.0", "2.1.1", "2.2.0"]

def generate_session_id():
    return str(uuid.uuid4())

def iso_ts(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"

def simulate_typing(target_length, base_time, interval_ms=500):
    events = []
    current = 0
    t = base_time
    did_delete = False
    while current < target_length:
        chars_per_interval = random.randint(1, 3)
        current = min(current + chars_per_interval, target_length)
        t = t + timedelta(milliseconds=interval_ms + random.randint(-100, 200))
        if random.random() < 0.20 and current > 3 and not did_delete:
            did_delete = True
            current = max(1, current - random.randint(1, 3))
        completion_pct = round((current / target_length) * 100, 1)
        events.append({
            "char_count": current,
            "completion_pct": completion_pct,
            "timestamp": t,
            "did_delete_retype": did_delete
        })
    return events

def generate_session(session_type="login"):
    session_id = generate_session_id()
    platform = random.choice(PLATFORMS)
    app_version = random.choices(APP_VERSIONS, weights=[5, 30, 40, 25])[0]
    session_start = START_DATE + timedelta(
        seconds=random.randint(0, 90 * 24 * 3600)
    )
    events = []
    t = session_start

    def make_event(event_type, screen_name, properties, timestamp):
        return {
            "session_id": session_id,
            "event_type": event_type,
            "timestamp": iso_ts(timestamp),
            "platform": platform,
            "app_version": app_version,
            "device_type": "mobile",
            "screen_name": screen_name,
            "properties": properties
        }

    events.append(make_event("app_open", "splash", {
        "platform": platform, "app_version": app_version
    }, t))
    t += timedelta(seconds=random.uniform(1, 3))

    screen = "login" if session_type == "login" else "signup"
    events.append(make_event("screen_view", screen, {"screen_name": screen}, t))
    t += timedelta(seconds=random.uniform(0.5, 2))

    username_length = random.randint(6, 14)
    events.append(make_event("field_focus", screen, {"field_name": "username"}, t))
    t += timedelta(milliseconds=random.randint(200, 800))

    username_events = simulate_typing(username_length, t)
    for ue in username_events:
        events.append(make_event("username_progress", screen, {
            "char_count": ue["char_count"],
            "completion_pct": ue["completion_pct"],
            "time_in_field_ms": int((ue["timestamp"] - t).total_seconds() * 1000)
        }, ue["timestamp"]))
    t = username_events[-1]["timestamp"] if username_events else t
    t += timedelta(milliseconds=random.randint(100, 500))

    events.append(make_event("username_blur", screen, {
        "final_char_count": username_length,
        "time_spent_ms": int((t - session_start).total_seconds() * 1000),
        "did_delete_retype": username_events[-1]["did_delete_retype"] if username_events else False
    }, t))
    t += timedelta(milliseconds=random.randint(100, 400))

    password_length = random.randint(8, 16)
    events.append(make_event("field_focus", screen, {"field_name": "password"}, t))
    t += timedelta(milliseconds=random.randint(200, 600))

    password_events = simulate_typing(password_length, t)
    for pe in password_events:
        events.append(make_event("password_progress", screen, {
            "char_count": pe["char_count"],
            "time_in_field_ms": int((pe["timestamp"] - t).total_seconds() * 1000)
        }, pe["timestamp"]))
    t = password_events[-1]["timestamp"] if password_events else t
    t += timedelta(milliseconds=random.randint(100, 500))

    events.append(make_event("password_blur", screen, {
        "final_char_count": password_length,
        "time_spent_ms": int((t - session_start).total_seconds() * 1000)
    }, t))
    t += timedelta(milliseconds=random.randint(200, 600))

    will_submit = random.random() < 0.85
    if will_submit:
        events.append(make_event("submit_attempt", screen, {
            "username_complete": True,
            "password_complete": True,
            "total_time_ms": int((t - session_start).total_seconds() * 1000)
        }, t))
        t += timedelta(seconds=random.uniform(1, 3))

        if random.random() < 0.90:
            events.append(make_event("submit_success", screen, {
                "total_time_ms": int((t - session_start).total_seconds() * 1000)
            }, t))
            t += timedelta(seconds=random.uniform(1, 2))

            if session_type == "signup":
                events.append(make_event("screen_view", "funding", {}, t))
                t += timedelta(seconds=random.uniform(2, 5))
                amount = round(random.uniform(100, 5000), 2)
                events.append(make_event("amount_entered", "funding", {
                    "amount_value": amount
                }, t))
                t += timedelta(seconds=random.uniform(1, 3))
                method = random.choice(["bank_transfer", "debit_card", "credit_card"])
                events.append(make_event("funding_method_selected", "funding", {
                    "method_type": method
                }, t))
                t += timedelta(seconds=random.uniform(1, 2))
                events.append(make_event("funding_submitted", "funding", {
                    "amount_value": amount, "method_type": method
                }, t))
                t += timedelta(seconds=random.uniform(2, 5))
                if random.random() < 0.92:
                    events.append(make_event("funding_success", "funding", {
                        "total_time_ms": int((t - session_start).total_seconds() * 1000)
                    }, t))
                else:
                    events.append(make_event("funding_failure", "funding", {
                        "error_code": "INSUFFICIENT_FUNDS",
                        "total_time_ms": int((t - session_start).total_seconds() * 1000)
                    }, t))
        else:
            events.append(make_event("submit_failure", screen, {
                "error_code": random.choice(["INVALID_CREDENTIALS", "ACCOUNT_LOCKED"]),
                "total_time_ms": int((t - session_start).total_seconds() * 1000)
            }, t))

    t += timedelta(seconds=random.uniform(30, 300))
    events.append(make_event("logout", "home", {
        "session_duration_ms": int((t - session_start).total_seconds() * 1000)
    }, t))

    return events

def generate_all_sessions():
    all_events = []
    for i in range(NUM_SESSIONS):
        session_type = "signup" if i < NUM_SESSIONS * 0.3 else "login"
        all_events.extend(generate_session(session_type))
        if (i + 1) % 100 == 0:
            print(f"Generated {i + 1} sessions...")
    return all_events

def save_to_csv(events):
    rows = []
    for e in events:
        row = {
            "session_id": e["session_id"],
            "event_type": e["event_type"],
            "timestamp": e["timestamp"],
            "platform": e["platform"],
            "app_version": e["app_version"],
            "device_type": e["device_type"],
            "screen_name": e["screen_name"],
            "properties": json.dumps(e["properties"])
        }
        rows.append(row)
    df = pd.DataFrame(rows)
    os.makedirs("dummy_data", exist_ok=True)
    df.to_csv("dummy_data/telemetry_events.csv", index=False)
    print(f"Saved {len(df)} events to dummy_data/telemetry_events.csv")
    return df

if __name__ == "__main__":
    print("Generating dummy telemetry events...")
    events = generate_all_sessions()
    print(f"Total events: {len(events)}")
    df = save_to_csv(events)
    print(f"\nEvent type breakdown:")
    print(df["event_type"].value_counts())
