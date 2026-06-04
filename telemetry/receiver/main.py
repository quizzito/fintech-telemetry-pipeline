from fastapi import FastAPI
from pydantic import BaseModel, Field
from typing import Dict, Any
from confluent_kafka import Producer
from datetime import datetime
import json
import uuid
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Telemetry Receiver", version="1.0.0")

producer = Producer({
    "bootstrap.servers": os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
    "client.id": "telemetry-receiver"
})

class TelemetryEvent(BaseModel):
    session_id: str = Field(..., description="Anonymous UUID per app session")
    event_type: str = Field(..., description="e.g. username_progress")
    timestamp: str = Field(..., description="ISO 8601 UTC")
    platform: str = Field(..., description="ios | android | web")
    app_version: str
    device_type: str = Field(default="mobile")
    screen_name: str
    properties: Dict[str, Any] = Field(default_factory=dict)

@app.post("/telemetry/events")
async def receive_event(event: TelemetryEvent):
    enriched = event.dict()
    enriched["received_at"] = datetime.utcnow().isoformat()
    enriched["event_id"] = str(uuid.uuid4())
    producer.produce(
        topic=os.getenv("KAFKA_TOPIC_RAW", "raw_events"),
        key=event.session_id.encode("utf-8"),
        value=json.dumps(enriched).encode("utf-8")
    )
    producer.flush()
    return {"status": "accepted", "event_id": enriched["event_id"]}

@app.post("/telemetry/events/batch")
async def receive_batch(events: list[TelemetryEvent]):
    event_ids = []
    for event in events:
        enriched = event.dict()
        enriched["received_at"] = datetime.utcnow().isoformat()
        enriched["event_id"] = str(uuid.uuid4())
        producer.produce(
            topic=os.getenv("KAFKA_TOPIC_RAW", "raw_events"),
            key=event.session_id.encode("utf-8"),
            value=json.dumps(enriched).encode("utf-8")
        )
        event_ids.append(enriched["event_id"])
    producer.flush()
    return {"status": "accepted", "count": len(events), "event_ids": event_ids}

@app.get("/health")
async def health():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}
