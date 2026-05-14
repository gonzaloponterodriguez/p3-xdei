import os
import requests
import datetime
import uuid
import pandas as pd
from sklearn.linear_model import LinearRegression
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any

from backend.ml_engine import find_affine_students, recommend_events_for_user, build_3d_social_hub
from backend.chat_service import call_lm_studio, enrich_message_with_context
from backend.utils.network import get_lm_studio_url

print(f"[Startup] LM Studio URL: {get_lm_studio_url()}")

app = FastAPI(title="SmartTourism Social Guide - API")

# Initialize the sentence-transformers model once at startup and expose to
# ml_engine
try:
    from sentence_transformers import SentenceTransformer
    # lightweight multilingual model for Spanish support
    model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
    # expose to ml_engine module so it can reuse the single model instance
    import backend.ml_engine as ml_engine_module
    ml_engine_module.model = model
    print("Embedding model loaded: paraphrase-multilingual-MiniLM-L12-v2")
except Exception as e:
    # If model fails to load (offline, missing deps), continue but ml_engine
    # will raise informative errors
    model = None
    print(f"Warning: Could not load embedding model: {e}")
# Setup CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ORION_URL = os.getenv("ORION_URL", "http://localhost:1026")
BACKEND_TIMEOUT = int(os.getenv("BACKEND_TIMEOUT", "180"))  # seconds
QUANTUMLEAP_URL = os.getenv("QUANTUMLEAP_URL", "http://localhost:8668")


class CheckinRequest(BaseModel):
    tourist_id: str
    poi_id: str


class ChatRequest(BaseModel):
    message: str
    user_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


class ChatResponse(BaseModel):
    response: str
    thinking_time: float


FIWARE_HEADERS = {
    "fiware-service": "smarttourism",
    "fiware-servicepath": "/",
    "Accept": "application/json"
}


def _serialize_timestamp(value) -> str:
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    return timestamp.isoformat().replace("+00:00", "Z")


def _fetch_occupancy_series(poi_id: str, last_n: int = 300) -> pd.DataFrame:
    try:
        response = requests.get(
            f"{QUANTUMLEAP_URL}/v2/entities/{poi_id}/attrs/occupancy",
            params={"lastN": last_n},
            headers={
                "fiware-service": "smarttourism",
                "fiware-servicepath": "/",
                "Accept": "application/json",
            },
            timeout=10,
        )
        if response.status_code == 404:
            return pd.DataFrame(columns=["timestamp", "value"])
        response.raise_for_status()
        data = response.json()
        frame = pd.DataFrame(
            {
                "timestamp": data.get("index", []),
                "value": data.get("values", []),
            }
        )
        if frame.empty:
            return frame
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce").dt.tz_convert(None)
        frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
        frame = frame.dropna(subset=["timestamp", "value"]).sort_values("timestamp")
        frame = frame.drop_duplicates(subset=["timestamp"], keep="last")
        return frame.reset_index(drop=True)
    except requests.RequestException as exc:
        raise HTTPException(status_code=503, detail=f"QuantumLeap unavailable: {str(exc)}") from exc


def _fetch_current_orion_occupancy(poi_id: str) -> int:
    try:
        response = requests.get(
            f"{ORION_URL}/v2/entities/{poi_id}",
            headers=FIWARE_HEADERS,
            timeout=10,
        )
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail=f"POI not found: {poi_id}")
        response.raise_for_status()

        entity = response.json()
        occupancy = entity.get("occupancy", {}).get("value")
        if occupancy is None:
            raise HTTPException(status_code=404, detail=f"Occupancy not available for {poi_id}")

        return int(round(float(occupancy)))
    except HTTPException:
        raise
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Invalid occupancy value for {poi_id}: {str(exc)}",
        ) from exc
    except requests.RequestException as exc:
        raise HTTPException(status_code=503, detail=f"Orion unavailable: {str(exc)}") from exc


def get_entities_by_type(entity_type: str):
    """Fetches ALL entities of a given type from Orion using pagination (limit/offset)."""
    all_entities = []
    limit = 100
    offset = 0
    try:
        while True:
            response = requests.get(
                f"{ORION_URL}/v2/entities",
                params={"type": entity_type, "limit": limit, "offset": offset},
                headers=FIWARE_HEADERS,
                timeout=10
            )
            response.raise_for_status()
            page = response.json()
            if not page:
                break
            all_entities.extend(page)
            if len(page) < limit:
                # Last page — no need for another round-trip
                break
            offset += limit
    except requests.RequestException as e:
        print(f"Error connecting to Orion: {e}")
    return all_entities


@app.get("/pois")
def get_pois():
    """Obtiene el estado actual de los POIs (Museum, Beach, PointOfInterest) desde Orion."""
    pois = []
    # Orion limits results by default, ideally we would use pagination but
    # this is a starting point
    for etype in ["PointOfInterest", "Museum", "Beach", "Plaza", "Stadium"]:
        pois.extend(get_entities_by_type(etype))
    return {"pois": pois}


@app.get("/events")
def get_events():
    """Obtiene los eventos activos desde Orion."""
    events = get_entities_by_type("Event")
    return {"events": events}


@app.get("/occupancy/history/{poi_id:path}")
def get_occupancy_history(poi_id: str, last_n: int = 48):
    """Returns the last N occupancy readings for a POI from QuantumLeap."""
    frame = _fetch_occupancy_series(poi_id, last_n=last_n)
    return {
        "poi_id": poi_id,
        "index": [
            _serialize_timestamp(timestamp) for timestamp in frame["timestamp"].tolist()
        ],
        "values": [float(value) for value in frame["value"].tolist()],
    }


@app.get("/occupancy_trend/{poi_id:path}")
def get_occupancy_trend(
    poi_id: str,
    history_hours: int = 12,
    prediction_hours: int = 4,
):
    """Return historical occupancy plus a short forecast for the given POI."""
    current_occupancy = _fetch_current_orion_occupancy(poi_id)
    frame = _fetch_occupancy_series(poi_id, last_n=300)
    now = pd.Timestamp.now(tz="UTC").tz_localize(None)
    history_start = now - pd.Timedelta(hours=history_hours)
    history_frame = frame[frame["timestamp"] >= history_start].copy()
    sync_point = pd.DataFrame(
        [{"timestamp": now, "value": current_occupancy}],
    )
    history_frame = pd.concat([history_frame, sync_point], ignore_index=True)
    history_frame["timestamp"] = pd.to_datetime(history_frame["timestamp"], utc=False, errors="coerce")
    history_frame["value"] = pd.to_numeric(history_frame["value"], errors="coerce")
    history_frame = history_frame.dropna(subset=["timestamp", "value"]).sort_values("timestamp")
    history_frame = history_frame.drop_duplicates(subset=["timestamp"], keep="last").reset_index(drop=True)

    history_records = [
        {
            "timestamp": _serialize_timestamp(row.timestamp),
            "value": int(round(float(row.value))),
        }
        for row in history_frame.itertuples(index=False)
    ]

    last_timestamp = history_frame["timestamp"].iloc[-1]
    current_value = int(round(float(history_frame["value"].iloc[-1])))
    prediction_records = [{"timestamp": _serialize_timestamp(last_timestamp), "value": current_value}]

    if len(history_frame) < 2:
        for hour_offset in range(1, prediction_hours + 1):
            prediction_records.append(
                {
                    "timestamp": _serialize_timestamp(last_timestamp + pd.Timedelta(hours=hour_offset)),
                    "value": current_value,
                }
            )
        return {"poi_id": poi_id, "history": history_records, "prediction": prediction_records}

    first_timestamp = history_frame["timestamp"].iloc[0]
    hour_offsets = (history_frame["timestamp"] - first_timestamp).dt.total_seconds() / 3600.0
    model = LinearRegression()
    model.fit(hour_offsets.to_numpy().reshape(-1, 1), history_frame["value"].to_numpy())

    for hour_offset in range(1, prediction_hours + 1):
        future_timestamp = last_timestamp + pd.Timedelta(hours=hour_offset)
        future_offset = (future_timestamp - first_timestamp).total_seconds() / 3600.0
        predicted_value = model.predict([[future_offset]])[0]
        prediction_records.append(
            {
                "timestamp": _serialize_timestamp(future_timestamp),
                "value": int(round(max(0.0, min(100.0, predicted_value)))),
            }
        )

    return {"poi_id": poi_id, "history": history_records, "prediction": prediction_records}


@app.post("/tourist/checkin")
def tourist_checkin(request: CheckinRequest):
    """
    Simula que un turista escanea un QR en un POI.
    Debe crear/actualizar un ConsumptionBehavior y un TouristTrip en Orion.
    """
    timestamp = datetime.datetime.utcnow().isoformat() + "Z"

    # 1. Create ConsumptionBehavior
    consumption_id = f"urn:ngsi-ld:ConsumptionBehavior:{uuid.uuid4()}"
    consumption_payload = {
        "id": consumption_id,
        "type": "ConsumptionBehavior",
        "refTouristProfile": {
            "type": "Relationship",
            "value": request.tourist_id
        },
        "refPointOfInterest": {
            "type": "Relationship",
            "value": request.poi_id
        },
        "timestamp": {
            "type": "DateTime",
            "value": timestamp
        }
    }

    # 2. Create TouristTrip
    trip_id = f"urn:ngsi-ld:TouristTrip:{uuid.uuid4()}"
    trip_payload = {
        "id": trip_id,
        "type": "TouristTrip",
        "refTouristProfile": {
            "type": "Relationship",
            "value": request.tourist_id
        },
        "visitedPOI": {
            "type": "Relationship",
            "value": request.poi_id
        },
        "timestamp": {
            "type": "DateTime",
            "value": timestamp
        }
    }

    # Send to Orion using batch update to append the entities
    batch_payload = {
        "actionType": "append",
        "entities": [consumption_payload, trip_payload]
    }

    try:
        post_headers = FIWARE_HEADERS.copy()
        post_headers["Content-Type"] = "application/json"

        response = requests.post(
            f"{ORION_URL}/v2/op/update",
            json=batch_payload,
            headers=post_headers
        )
        response.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to communicate with Orion: {
                str(e)}")

    return {
        "message": "Check-in successful",
        "consumption_id": consumption_id,
        "trip_id": trip_id}


@app.get("/match/{user_id}")
def get_student_matches(user_id: str, limit: int = 5):
    """Find similar TouristProfile students in the same host city using cosine similarity."""
    if limit < 1:
        raise HTTPException(status_code=400, detail="limit must be >= 1")

    profiles = get_entities_by_type("TouristProfile")
    try:
        return find_affine_students(
            user_id=user_id, profiles=profiles, limit=limit)
    except ValueError as e:
        detail = str(e)
        if "not found" in detail.lower():
            raise HTTPException(status_code=404, detail=detail) from e
        raise HTTPException(status_code=400, detail=detail) from e


@app.get("/recommend_events/{user_id}")
def get_recommended_events(user_id: str, limit: int = 10):
    """Recommend active events in the user's host city using interest similarity."""
    if limit < 1:
        raise HTTPException(status_code=400, detail="limit must be >= 1")

    profiles = get_entities_by_type("TouristProfile")
    events = get_entities_by_type("Event")
    pois = []
    for etype in ["PointOfInterest", "Museum", "Beach", "Plaza", "Stadium"]:
        pois.extend(get_entities_by_type(etype))

    try:
        return recommend_events_for_user(
            user_id=user_id,
            profiles=profiles,
            events=events,
            pois=pois,
            limit=limit)
    except ValueError as e:
        detail = str(e)
        if "not found" in detail.lower():
            raise HTTPException(status_code=404, detail=detail) from e
        raise HTTPException(status_code=400, detail=detail) from e


@app.get("/3d-social-hub/{user_id}")
def get_3d_social_hub(user_id: str):
    """Build the 3D Social Hub: top 4 events with building types, occupancy and best companion."""
    profiles = get_entities_by_type("TouristProfile")
    events = get_entities_by_type("Event")
    pois = []
    for etype in ["PointOfInterest", "Museum", "Beach", "Plaza", "Stadium"]:
        pois.extend(get_entities_by_type(etype))

    try:
        return build_3d_social_hub(
            user_id=user_id,
            profiles=profiles,
            events=events,
            pois=pois)
    except ValueError as e:
        detail = str(e)
        if "not found" in detail.lower():
            raise HTTPException(status_code=404, detail=detail) from e
        raise HTTPException(status_code=400, detail=detail) from e


@app.post("/api/chat")
def chat_with_assistant(request: ChatRequest):
    """
    Chat endpoint that connects to LM Studio running locally via OpenAI-compatible API.

    Request body:
    - message: str, the user's query/message
    - user_id: Optional[str], if provided, can be used for personalization
    - context: Optional[dict], real app data {user_profile, pois, events, matches}

    Returns:
    - response: str, the assistant's reply
    - thinking_time: float, seconds taken to generate response
    """
    # Validate input
    if not request.message or not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    if len(request.message) > 5000:
        raise HTTPException(
            status_code=400,
            detail="Message is too long (max 5000 characters)")

    # Build conversation with context
    messages = [
        {"role": "user", "content": request.message}
    ]

    try:
        result = call_lm_studio(messages, context=request.context)
        return ChatResponse(
            response=result["response"],
            thinking_time=result["thinking_time"]
        )
    except TimeoutError:
        raise HTTPException(
            status_code=504,
            detail="LM Studio tardó demasiado en responder. Intenta con un mensaje más corto."
        ) from None
    except ValueError as e:
        error_msg = str(e)
        if "Could not connect" in error_msg:
            raise HTTPException(
                status_code=503,
                detail="AI service unavailable"
            ) from e
        if "No models are loaded" in error_msg or "Could not discover a model" in error_msg:
            raise HTTPException(
                status_code=503,
                detail=error_msg
            ) from e
        raise HTTPException(
            status_code=502,
            detail="AI service error"
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Unexpected error"
        ) from e


@app.get("/api/diagnostic")
def diagnostic():
    """
    Diagnostic endpoint to check LM Studio connectivity and system status.
    Returns JSON with status information.
    """
    import sys
    from backend.chat_service import LM_STUDIO_URL, LM_STUDIO_CHAT_ENDPOINT, LM_STUDIO_MODELS_ENDPOINT
    
    diagnostic_info = {
        "backend": {
            "status": "running",
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        },
        "lm_studio": {
            "configured_url": LM_STUDIO_URL,
            "chat_endpoint": LM_STUDIO_CHAT_ENDPOINT,
            "models_endpoint": LM_STUDIO_MODELS_ENDPOINT,
            "connectivity": "unknown",
            "model_available": "unknown",
            "model_name": None,
            "error": None
        }
    }
    
    # Test LM Studio connectivity
    try:
        response = requests.get(LM_STUDIO_MODELS_ENDPOINT, timeout=5)
        if response.status_code == 200:
            diagnostic_info["lm_studio"]["connectivity"] = "ok"
            data = response.json()
            models = data.get("models", [])
            loaded = [m for m in models if m.get("loaded_instances")]
            active = loaded[0] if loaded else (models[0] if models else None)
            if active:
                diagnostic_info["lm_studio"]["model_available"] = "yes"
                diagnostic_info["lm_studio"]["model_name"] = active.get("key")
            else:
                diagnostic_info["lm_studio"]["model_available"] = "no"
                diagnostic_info["lm_studio"]["error"] = "No models loaded in LM Studio"
        else:
            diagnostic_info["lm_studio"]["connectivity"] = "error"
            diagnostic_info["lm_studio"]["error"] = f"HTTP {response.status_code}"
    except requests.exceptions.ConnectionError as e:
        diagnostic_info["lm_studio"]["connectivity"] = "refused"
        diagnostic_info["lm_studio"]["error"] = f"Connection refused. Is LM Studio running on {LM_STUDIO_URL}?"
    except requests.exceptions.Timeout:
        diagnostic_info["lm_studio"]["connectivity"] = "timeout"
        diagnostic_info["lm_studio"]["error"] = "Timeout - LM Studio is not responding"
    except Exception as e:
        diagnostic_info["lm_studio"]["connectivity"] = "error"
        diagnostic_info["lm_studio"]["error"] = str(e)
    
    return diagnostic_info


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
