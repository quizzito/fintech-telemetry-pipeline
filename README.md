# fintech-telemetry-pipeline

> A production-grade, real-time data engineering pipeline for a digital banking app —
> capturing every keystroke, scoring login intent with ML, and delivering insights to dashboards.

---

## WHY — The Problem This Solves

Most fintech analytics teams are flying blind on the sign-in page.

They know how many users logged in. They don't know how many *tried* and gave up halfway through
typing their username. They don't know if a new app version introduced friction that caused a 12%
drop in password completion. They don't know that iOS users abandon at the username field 3x more
than Android users.

**The root cause:** backend APIs only fire on submission. Everything that happens before the tap
of "Sign In" — the hesitation, the delete-and-retype, the 8-second pause before typing the
password — is invisible.

This project makes it visible.

---

## WHAT — What This Pipeline Does

This pipeline instruments a digital banking app's sign-in and onboarding flow end-to-end:

- **Captures** 16 interaction event types from the moment a user opens the app to logout
- **Streams** every event through Kafka in real time
- **Scores** login completion probability as the user types — updating every 500ms
- **Stores** all events in PostgreSQL with a clean dbt-modelled schema
- **Monitors** data quality and funnel health in Metabase dashboards
- **Syncs** mart tables to BigQuery for downstream ML and reporting

**The ML model answers one question in real time:**

> *Given that this user has typed 5 characters in the username field and spent 3.2 seconds
> there — what is the probability they will successfully complete sign-in?*

This score can power real-time UX interventions: showing a help prompt, pre-filling known
usernames, or triggering a support chat — before the user abandons.

---

## HOW — Architecture & Technical Decisions

### Full Pipeline Architecture

```
[Mobile App]
     │
     │  POST /telemetry/events (JSON batch, fire-and-forget)
     ▼
[FastAPI Receiver]──────────────────────────────────────────┐
     │  Validates schema (Pydantic)                         │
     │  Produces to Kafka (session_id as partition key)     │
     ▼                                                      │
[Kafka]                                                     │
     │  Topics: raw_events (3 partitions)                   │
     │          enriched_events (3 partitions)              │
     │          login_scores (1 partition)                  │
     ▼                                                      │
[Apache Flink]                                              │
     │  Enriches all events → enriched_events               │
     │  Filters login progress events                       │
     │  Loads sklearn model → scores in real time           │
     │  Writes scores → login_scores                        │
     │  Writes all events → PostgreSQL                      │
     ▼                                                      │
[Kafka: login_scores]                                       │
     │                                                      │
     ▼                                                      │
[FastAPI Score Server]◄─────────────────────────────────────┘
     │  GET /score/{session_id}
     │  Returns: { score: 0.87, char_count: 6, completion_pct: 75.0 }
     ▼
[Mobile App Frontend — renders real-time sign-in probability]

[PostgreSQL: raw schema]
     ▼
[dbt Core]
     │  raw → staging (views, type-cast, JSONB extracted)
     │  staging → marts (session features, login funnel, scores)
     │  10 data quality tests
     ▼
[Metabase v0.47.7]         [BigQuery — GCP free tier]
  Dashboards                 Data catalogue + downstream ML
     ▼
[Prefect 2.16.0]
  Orchestrates daily dbt runs + BigQuery sync
```

### Key Technical Decisions

| Decision | Choice | Why |
|---|---|---|
| Message broker | Kafka (not SQS/Pub-Sub) | Replay capability, ordering guarantees per session, open source |
| Stream processor | Apache Flink | Stateful streaming, ML inference in-stream, industry standard |
| Database | PostgreSQL | dbt-native, free, identical schema to BigQuery for easy migration |
| Transformation | dbt Core | Version-controlled SQL, built-in testing, lineage tracking |
| Orchestration | Prefect 2.16.0 | Simpler than Airflow for single-node, Python-native flows |
| ML model | Logistic Regression | Interpretable coefficients, fast inference, sufficient for this feature set |
| Dashboards | Metabase v0.47.7 | Free OSS, connects natively to Postgres, no-code dashboards |
| Cloud | GCP BigQuery free tier | 10GB/month free, native dbt adapter, data catalogue |

### Why Not Airflow?
Airflow was the initial choice for resume value but was replaced with Prefect due to
session handling bugs in Airflow 2.8.0 on Mac Intel (Flask/Fernet key initialisation failures).
In production, either works — the DAG logic is identical, only the decorator syntax differs.
`@dag/@task` → `@flow/@task`.

---

## What If — Production Scaling Path

This pipeline was built locally with Docker. Here is how each layer scales:

### Stage 1 — Current (0–100k events/day)
```
Docker Compose (local) → PostgreSQL → dbt → Metabase
```
Simple, free, analytics can iterate fast. Suitable for early-stage fintech.

### Stage 2 — Growth (100k–10M events/day)
```
Managed Kafka (Confluent Cloud or AWS MSK)
Flink on Kubernetes (or AWS Kinesis Data Analytics)
PostgreSQL → AWS RDS or Cloud SQL
dbt Cloud (managed runs, CI/CD)
Metabase → Looker or Superset
```

### Stage 3 — Scale (10M+ events/day)
```
Kafka → S3/GCS data lake (Parquet + Snappy, ~10x compression)
Flink → enriched stream + real-time feature store (Redis)
Data warehouse: Snowflake or BigQuery
dbt on warehouse (not Postgres)
ML model → SageMaker or Vertex AI endpoint
Real-time score → Redis cache (not in-memory dict)
```

### Storage Estimation at Scale

| DAU | Events/day | Raw JSON/day | Parquet/day | Cost/month (GCS) |
|---|---|---|---|---|
| 10,000 | 270,000 | 135 MB | 13 MB | < $0.01 |
| 100,000 | 2,700,000 | 1.35 GB | 135 MB | ~$0.05 |
| 1,000,000 | 27,000,000 | 13.5 GB | 1.35 GB | ~$0.50 |

Raw event storage is nearly free at any scale. Cost is in compute.

### Real Production Data Source
In production, this pipeline integrates with existing observability infrastructure:

- **If ELK stack exists:** Logstash output plugin forwards login events to Kafka
- **Recommended:** Dedicated telemetry SDK (this project's approach) — clean separation
  from ops logging, versioned schema, independently scalable

The dedicated SDK approach is recommended to avoid coupling analytics to engineering's
observability stack — a tech debt risk that typically surfaces at the worst possible time.

---

## Pipeline Results

| Metric | Value |
|---|---|
| Sessions simulated | 1,000 |
| Total events generated | ~17,000 |
| Event types | 16 |
| dbt models | 5 |
| dbt tests passing | 9 / 9 |
| ML ROC-AUC | [fill after training] |
| Kafka topics | 3 |
| Metabase dashboards | 3 |

---

## Event Schema

Every event uses this universal envelope:

```json
{
  "session_id": "uuid-v4",
  "event_type": "username_progress",
  "timestamp": "2024-01-15T10:32:01.123Z",
  "platform": "ios",
  "app_version": "2.1.0",
  "device_type": "mobile",
  "screen_name": "login",
  "properties": {
    "char_count": 5,
    "completion_pct": 62.5,
    "time_in_field_ms": 3200
  }
}
```

| Event Type | Trigger |
|---|---|
| `app_open` | App launches |
| `screen_view` | Any screen loads |
| `field_focus` | User taps input field |
| `username_progress` | Every 500ms while typing username |
| `username_blur` | User leaves username field |
| `password_progress` | Every 500ms while typing password |
| `password_blur` | User leaves password field |
| `submit_attempt` | User taps sign in |
| `submit_success` | Auth returns 200 |
| `submit_failure` | Auth returns 4xx |
| `amount_entered` | Funding amount typed |
| `funding_method_selected` | Payment method chosen |
| `funding_submitted` | Fund account tapped |
| `funding_success` | Funding API returns 200 |
| `funding_failure` | Funding API returns error |
| `logout` | User taps logout |

---

## ML Model — Login Completion Scorer

**Problem:** Predict probability of `submit_success` from real-time typing signals.

**Features:**

| Feature | Description | Signal |
|---|---|---|
| `max_username_pct` | % of username typed | Primary completion signal |
| `max_username_chars` | Characters typed | Absolute progress |
| `username_time_ms` | Time spent in username field | Engagement depth |
| `did_delete_retype` | Deleted and retyped | Hesitation / friction |
| `max_pw_chars` | Password characters typed | Commitment signal |
| `pw_time_ms` | Time in password field | Password confidence |
| `time_to_first_keystroke_ms` | Latency before first key | Intent strength |
| `platform_ios` | iOS vs Android | Platform behaviour |

**Model:** Logistic Regression with StandardScaler pipeline
**Inference:** Real-time via Flink ML operator → Kafka → FastAPI

---

## Quickstart

```bash
# Clone
git clone https://github.com/quizzito/fintech-telemetry-pipeline.git
cd fintech-telemetry-pipeline

# Environment
cp .env.example .env
python3.11 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# Infrastructure
docker compose -f infra/docker-compose.yml up -d

# Data
python dummy_data/generate_events.py
python infra/load_csv.py

# dbt
cd telemetry_dbt && dbt run && dbt test && cd ..

# ML
python ml_model/build_features.py
python ml_model/train_model.py

# Serve
uvicorn telemetry.receiver.main:app --port 8000 &
uvicorn score_server.main:app --port 8001 &

# Orchestration
prefect server start  # open http://localhost:4200
python flows/dbt_flow.py
```

---

## Stack

| Layer | Tool | Version |
|---|---|---|
| Event ingestion | FastAPI | 0.109.0 |
| Message broker | Apache Kafka | 7.4.0 |
| Stream processing | Apache Flink (PyFlink) | 1.18.0 |
| Storage | PostgreSQL | 15 |
| Transformation | dbt Core | 1.10.x |
| Orchestration | Prefect | 2.16.0 |
| ML | scikit-learn | 1.4.0 |
| Dashboards | Metabase | 0.47.7 |
| Cloud | GCP BigQuery | free tier |
| Containerisation | Docker Compose | v5.1.3 |

---

## Repository Structure

```
fintech-telemetry-pipeline/
├── infra/
│   ├── docker-compose.yml          # All services
│   └── load_csv.py                 # Bulk loader to Postgres
├── telemetry/
│   ├── receiver/main.py            # FastAPI event receiver
│   └── sdk_spec/event_schema.json  # Schema spec for engineering
├── dummy_data/
│   └── generate_events.py          # Simulates 1000 sessions
├── flink_jobs/
│   └── stream_enrichment.py        # Flink enrichment + ML scoring
├── ml_model/
│   ├── build_features.py           # Feature engineering
│   └── train_model.py              # Model training
├── score_server/
│   └── main.py                     # FastAPI score server
├── telemetry_dbt/
│   └── models/
│       ├── staging/                # stg_raw_events, stg_sessions
│       ├── marts/                  # login_funnel
│       └── tests/                  # data_quality.yml
├── flows/
│   ├── dbt_flow.py                 # Prefect dbt orchestration
│   └── bq_sync_flow.py             # Prefect BigQuery sync
├── .env.example
├── requirements.txt
└── README.md
```

---

## Author

Built by [@quizzito](https://github.com/quizzito) as a portfolio project demonstrating
end-to-end data engineering for a real-time product analytics use case.

*Architecture decisions reflect production patterns at scale — infrastructure is local
Docker for cost, patterns are production-grade by design.*
