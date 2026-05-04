import re

import pandas as pd
import numpy as np
import os
import pickle
import hashlib
from typing import Optional

# The actual SentenceTransformer instance will be attached by `backend/main.py` at startup.
# Example: import backend.ml_engine as ml; ml.model = SentenceTransformer(...)
model: Optional[object] = None

# Default cache file for event embeddings (file-based cache)
DEFAULT_EVENT_EMBEDDINGS_CACHE = os.path.join(os.path.dirname(__file__), "event_embeddings_cache.pkl")


def _ensure_model_loaded() -> None:
    """Lazy-load the embedding model if not already initialized.
    Called automatically by functions that need the model.
    If backend.main.py has already set ml_engine.model, this is a no-op.
    """
    global model
    if model is not None:
        return

    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        print("✓ Lazy-loaded embedding model: paraphrase-multilingual-MiniLM-L12-v2")
    except Exception as e:
        raise RuntimeError(f"Failed to lazy-load embedding model: {e}") from e


def _hash_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _load_cache(path: str) -> dict:
    try:
        with open(path, "rb") as fh:
            return pickle.load(fh)
    except Exception:
        return {}


def _save_cache(path: str, cache: dict) -> None:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            pickle.dump(cache, fh, protocol=4)
    except Exception:
        # Best-effort: if saving cache fails, don't break the recommendation flow
        pass


def _get_event_embeddings_from_cache(event_rows: list[dict], cache_path: str = None, batch_size: int = 64) -> np.ndarray:
    """Return stacked normalized embeddings for event_rows in the same order.
    Uses a simple file-based cache keyed by event id and text hash. If an event's
    text changed or is not cached, encodes it in batches and updates the cache.
    """
    if cache_path is None:
        cache_path = DEFAULT_EVENT_EMBEDDINGS_CACHE

    _ensure_model_loaded()

    cache = _load_cache(cache_path)

    to_encode_idx = []
    to_encode_texts = []
    embeddings = [None] * len(event_rows)

    for i, row in enumerate(event_rows):
        eid = row.get("id")
        text = row.get("text") or ""
        text_hash = _hash_text(text)
        cached = cache.get(eid)
        if cached and cached.get("text_hash") == text_hash and cached.get("embedding") is not None:
            embeddings[i] = np.array(cached["embedding"])
        else:
            to_encode_idx.append(i)
            to_encode_texts.append(text)

    # Encode missing embeddings in batches
    if to_encode_texts:
        for start in range(0, len(to_encode_texts), batch_size):
            batch_texts = to_encode_texts[start : start + batch_size]
            try:
                batch_emb = model.encode(batch_texts, convert_to_numpy=True, show_progress_bar=False)
            except Exception as e:
                raise ValueError(f"Failed to encode event texts: {e}") from e

            # normalize
            norms = np.linalg.norm(batch_emb, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            batch_emb = batch_emb / norms

            for j, emb in enumerate(batch_emb):
                idx = to_encode_idx[start + j]
                embeddings[idx] = emb
                eid = event_rows[idx].get("id")
                cache[eid] = {"text_hash": _hash_text(event_rows[idx].get("text") or ""), "embedding": emb}

        # Persist cache (best-effort)
        _save_cache(cache_path, cache)

    # Finalize embeddings array
    try:
        stacked = np.stack(embeddings)
    except Exception as e:
        raise ValueError(f"Failed to build embeddings array: {e}") from e

    # Ensure normalized
    norms = np.linalg.norm(stacked, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    stacked = stacked / norms
    return stacked


def _normalize_token(value: str) -> str:
    clean = re.sub(r"\s+", "_", str(value).strip().lower())
    return re.sub(r"[^a-z0-9_áéíóúüñ]", "", clean)


def _get_attr(entity: dict, key: str, default: str = "") -> str:
    attr = entity.get(key)
    if isinstance(attr, dict):
        return str(attr.get("value", default) or default)
    if isinstance(attr, str):
        return attr
    return default


def _get_interests(entity: dict) -> list[str]:
    interests = entity.get("interests") or entity.get("preferences")
    if isinstance(interests, dict):
        value = interests.get("value", [])
    else:
        value = interests if interests is not None else []

    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value]
    return []


def _get_relationship_value(entity: dict, key: str, default: str = "") -> str:
    attr = entity.get(key)
    if isinstance(attr, dict):
        return str(attr.get("value", default) or default)
    return default


def _profiles_to_df(profiles: list[dict]) -> pd.DataFrame:
    rows = []
    for profile in profiles:
        profile_id = profile.get("id")
        if not profile_id:
            continue
        rows.append(
            {
                "id": profile_id,
                "name": _get_attr(profile, "name", "Unknown"),
                "homeCity": _get_attr(profile, "homeCity", "Unknown"),
                "hostCity": _get_attr(profile, "hostCity", _get_attr(profile, "city", "Unknown")),
                "degree": _get_attr(profile, "degree", "Unknown"),
                "interests": _get_interests(profile),
            }
        )
    return pd.DataFrame(rows)


def _build_feature_text(row: pd.Series) -> str:
    degree = _normalize_token(row["degree"]) or "unknown"
    home_city = _normalize_token(row["homeCity"]) or "unknown"
    host_city = _normalize_token(row["hostCity"]) or "unknown"
    interests = [f"interest_{_normalize_token(i)}" for i in row["interests"] if _normalize_token(i)]

    # Repetition gives more weight to degree and interests in cosine similarity.
    tokens = [
        f"degree_{degree}",
        f"degree_{degree}",
        f"home_{home_city}",
        f"host_{host_city}",
    ]
    tokens.extend(interests)
    tokens.extend(interests)
    return " ".join(tokens)


def find_affine_students(user_id: str, profiles: list[dict], limit: int = 5) -> dict:
    """Return students with highest cosine affinity in the same host city."""
    df = _profiles_to_df(profiles)
    if df.empty:
        raise ValueError("No TouristProfile entities found")

    if user_id not in set(df["id"]):
        raise ValueError(f"TouristProfile not found: {user_id}")

    target_row = df[df["id"] == user_id].iloc[0]
    same_city_df = df[df["hostCity"] == target_row["hostCity"]].copy()

    if len(same_city_df) <= 1:
        return {
            "user_id": user_id,
            "hostCity": target_row["hostCity"],
            "matches": [],
        }

    same_city_df["feature_text"] = same_city_df.apply(_build_feature_text, axis=1)

    # Ensure embedding model is available (lazy-load if needed)
    _ensure_model_loaded()

    same_city_df = same_city_df.reset_index(drop=True)
    texts = same_city_df["feature_text"].tolist()
    try:
        emb = model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
    except Exception as e:
        raise ValueError(f"Failed to encode texts: {e}") from e

    # Normalize to unit vectors to allow dot product = cosine similarity
    norms = np.linalg.norm(emb, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    emb = emb / norms

    target_pos = int(same_city_df.index[same_city_df["id"] == user_id][0])
    similarities = (emb @ emb[target_pos]).flatten()

    candidates = []
    target_interests = set(str(i).lower() for i in target_row["interests"])

    for idx, score in enumerate(similarities):
        if idx == target_pos:
            continue
        candidate = same_city_df.iloc[idx]
        candidate_interests = set(str(i).lower() for i in candidate["interests"])
        shared_interests = sorted(target_interests.intersection(candidate_interests))

        candidates.append(
            {
                "user_id": candidate["id"],
                "name": candidate["name"],
                "hostCity": candidate["hostCity"],
                "homeCity": candidate["homeCity"],
                "degree": candidate["degree"],
                "interests": candidate["interests"],
                "shared_interests": shared_interests,
                "same_degree": candidate["degree"] == target_row["degree"],
                "same_home_city": candidate["homeCity"] == target_row["homeCity"],
                # keep affinity as 0-1 float for frontend compatibility
                "affinity": round(float(score), 4),
            }
        )

    candidates.sort(key=lambda x: x["affinity"], reverse=True)

    return {
        "user_id": user_id,
        "hostCity": target_row["hostCity"],
        "matches": candidates[: max(1, limit)],
    }


def _event_text(event: dict, poi: dict | None = None) -> str:
    parts = [
        _get_attr(event, "name", ""),
        _get_attr(event, "description", ""),
        _get_attr(event, "city", ""),
    ]
    if poi:
        parts.extend([
            _get_attr(poi, "name", ""),
            _get_attr(poi, "description", ""),
            _get_attr(poi, "category", ""),
        ])
    return " ".join(part for part in parts if part).strip()


def recommend_events_for_user(
    user_id: str,
    profiles: list[dict],
    events: list[dict],
    pois: list[dict],
    limit: int = 10,
) -> dict:
    """Recommend events by comparing user interests with event text in the same host city."""
    profiles_df = _profiles_to_df(profiles)
    if profiles_df.empty:
        raise ValueError("No TouristProfile entities found")

    if user_id not in set(profiles_df["id"]):
        raise ValueError(f"TouristProfile not found: {user_id}")

    target_row = profiles_df[profiles_df["id"] == user_id].iloc[0]
    target_host_city = str(target_row["hostCity"])
    target_interests = [str(interest).strip() for interest in target_row["interests"] if str(interest).strip()]

    poi_by_id = {poi.get("id"): poi for poi in pois if poi.get("id")}

    event_rows = []
    for event in events:
        event_id = event.get("id")
        if not event_id:
            continue

        status = _get_attr(event, "status", "active").strip().lower()
        if status and status not in {"active", "activo", "published", "open"}:
            continue

        poi = poi_by_id.get(_get_relationship_value(event, "atLocation"))
        event_city = _get_attr(event, "city", "") or _get_attr(poi or {}, "city", "")
        if target_host_city and event_city and event_city != target_host_city:
            continue

        event_rows.append(
            {
                "id": event_id,
                "name": _get_attr(event, "name", "Untitled event"),
                "description": _get_attr(event, "description", ""),
                "city": event_city or target_host_city,
                "address": _get_attr(event, "address", ""),
                "location": event.get("location"),
                "atLocation": _get_relationship_value(event, "atLocation"),
                "poi": poi,
                "text": _event_text(event, poi),
            }
        )

    if not event_rows:
        return {
            "user_id": user_id,
            "hostCity": target_host_city,
            "events": [],
        }

    # Build a user-readable text for encoding
    target_text = "Me interesa: " + ", ".join(target_interests) if target_interests else (target_host_city or "user interests")

    # Build event texts with explicit labels to help semantic model
    for row in event_rows:
        cat = ""
        if row.get("poi") and isinstance(row.get("poi").get("category", []), list):
            cat = ", ".join(str(c) for c in row.get("poi").get("category", []))
        text_parts = []
        if row.get("name"):
            text_parts.append(f"Evento: {row.get('name')}")
        if row.get("description"):
            text_parts.append(row.get("description"))
        if cat:
            text_parts.append(f"Categoría: {cat}")
        row["text"] = ". ".join(text_parts).strip()

    # Ensure embedding model is available (lazy-load if needed)
    _ensure_model_loaded()

    try:
        # Encode user separately
        user_emb = model.encode([target_text], convert_to_numpy=True, show_progress_bar=False)[0]
    except Exception as e:
        raise ValueError(f"Failed to encode user text: {e}") from e

    # Normalize user embedding
    user_norm = np.linalg.norm(user_emb)
    if user_norm == 0:
        user_norm = 1.0
    user_emb = user_emb / user_norm

    # Get (and cache) event embeddings
    event_embs = _get_event_embeddings_from_cache(event_rows)

    # similarities: events vs user
    similarities = (event_embs @ user_emb).flatten()

    recommendations = []
    for row, similarity in zip(event_rows, similarities):
        match_score = max(0, min(100, int(round(float(similarity) * 100))))
        poi = row["poi"]
        poi_payload = None
        if poi:
            poi_payload = {
                "id": poi.get("id"),
                "type": poi.get("type"),
                "name": _get_attr(poi, "name", ""),
                "description": _get_attr(poi, "description", ""),
                "city": _get_attr(poi, "city", ""),
                "address": _get_attr(poi, "address", ""),
                "category": poi.get("category", {}).get("value", []),
                "occupancy": poi.get("occupancy", {}).get("value"),
                "capacity": poi.get("capacity", {}).get("value"),
                "location": poi.get("location"),
            }

        recommendations.append(
            {
                "id": row["id"],
                "name": row["name"],
                "description": row["description"],
                "city": row["city"],
                "address": row["address"],
                "location": row["location"],
                "atLocation": row["atLocation"],
                "poi": poi_payload,
                "match_score": match_score,
            }
        )

    recommendations.sort(key=lambda item: item["match_score"], reverse=True)

    return {
        "user_id": user_id,
        "hostCity": target_host_city,
        "events": recommendations[: max(1, limit)],
    }


def _category_to_building_type(category_list: list) -> str:
    """Map POI category list to a 3D building type identifier."""
    if not category_list:
        return "landmark"
    cats = {str(c).lower() for c in category_list}
    if cats & {"stadium"}:
        return "stadium"
    if cats & {"museum"}:
        return "museum"
    if cats & {"bar", "nightlife"}:
        return "bar"
    if cats & {"plaza"}:
        return "plaza"
    if cats & {"beach"}:
        return "beach"
    if cats & {"library"}:
        return "library"
    if cats & {"university"}:
        return "university"
    return "landmark"


def _find_best_companion_for_event(
    event_text: str,
    matches: list[dict],
) -> dict | None:
    """Find the match whose interests are most similar to a specific event."""
    if not matches or not event_text.strip():
        return None

    match_texts = []
    valid_matches = []
    for m in matches:
        interests = m.get("interests", [])
        if not interests:
            continue
        text = " ".join(str(i) for i in interests)
        if text.strip():
            match_texts.append(text)
            valid_matches.append(m)

    if not valid_matches:
        return None

    if not match_texts:
        return None

    _ensure_model_loaded()

    try:
        docs = [event_text] + match_texts
        embeddings = model.encode(docs, convert_to_numpy=True, show_progress_bar=False)
    except Exception:
        return None

    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    embeddings = embeddings / norms

    sims = (embeddings[1:] @ embeddings[0]).flatten()
    best_idx = int(sims.argmax())
    best_match = valid_matches[best_idx]

    return {
        "name": best_match.get("name", "Unknown"),
        "user_id": best_match.get("user_id", ""),
        "match_pct": max(0, min(100, int(round(float(sims[best_idx]) * 100)))),
        "shared_interests": best_match.get("shared_interests", []),
    }


def build_3d_social_hub(
    user_id: str,
    profiles: list[dict],
    events: list[dict],
    pois: list[dict],
) -> dict:
    """Build the 3D Social Hub payload: top 4 events + POI occupancy + best companion per event."""

    # 1. Get top 4 recommended events (reuses existing logic)
    rec_result = recommend_events_for_user(
        user_id=user_id,
        profiles=profiles,
        events=events,
        pois=pois,
        limit=4,
    )

    top_events = rec_result.get("events", [])
    host_city = rec_result.get("hostCity", "")

    # 2. Get social matches for the user (reuses existing logic)
    try:
        match_result = find_affine_students(
            user_id=user_id,
            profiles=profiles,
            limit=20,
        )
        social_matches = match_result.get("matches", [])
    except ValueError:
        social_matches = []

    # 3. Build hub events with building type, occupancy and best companion
    poi_by_id = {poi.get("id"): poi for poi in pois if poi.get("id")}
    hub_events = []

    for ev in top_events:
        poi_data = ev.get("poi") or {}
        poi_id = poi_data.get("id") or ev.get("atLocation", "")

        # Resolve fresh POI if needed
        if poi_id and not poi_data:
            raw_poi = poi_by_id.get(poi_id, {})
            poi_data = {
                "id": raw_poi.get("id"),
                "name": _get_attr(raw_poi, "name", ""),
                "category": raw_poi.get("category", {}).get("value", []),
                "occupancy": raw_poi.get("occupancy", {}).get("value"),
                "capacity": raw_poi.get("capacity", {}).get("value"),
            }

        category = poi_data.get("category", [])
        occupancy = poi_data.get("occupancy")
        capacity = poi_data.get("capacity")

        # Calculate occupancy percentage
        if occupancy is not None and capacity and capacity > 0:
            occupancy_pct = max(0, min(100, round(occupancy / capacity * 100)))
        elif occupancy is not None:
            occupancy_pct = max(0, min(100, int(occupancy)))
        else:
            occupancy_pct = 0

        # Build event text for companion matching
        event_text = " ".join(filter(None, [
            ev.get("name", ""),
            ev.get("description", ""),
            poi_data.get("name", ""),
            " ".join(str(c) for c in category) if category else "",
        ]))

        # Find best companion for this specific event
        best_companion = _find_best_companion_for_event(event_text, social_matches)

        hub_events.append({
            "event_id": ev.get("id", ""),
            "event_name": ev.get("name", "Evento"),
            "event_description": ev.get("description", ""),
            "event_match_score": ev.get("match_score", 0),
            "building_type": _category_to_building_type(category),
            "occupancy_pct": occupancy_pct,
            "capacity": capacity or 0,
            "poi_name": poi_data.get("name", "POI"),
            "poi_id": poi_id,
            "best_companion": best_companion,
        })

    return {
        "user_id": user_id,
        "hostCity": host_city,
        "hub_events": hub_events,
    }