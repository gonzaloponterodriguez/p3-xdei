"""Warm-up check for ml_engine using TouristProfile entities from Orion."""

import os
import sys
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.ml_engine import find_affine_students

ORION_URL = os.getenv("ORION_URL", "http://localhost:1026")
FIWARE_HEADERS = {
    "fiware-service": "smarttourism",
    "fiware-servicepath": "/",
    "Accept": "application/json",
}


def get_tourist_profiles() -> list[dict]:
    profiles = []
    limit = 200
    offset = 0

    while True:
        response = requests.get(
            f"{ORION_URL}/v2/entities",
            params={"type": "TouristProfile", "limit": limit, "offset": offset},
            headers=FIWARE_HEADERS,
            timeout=10,
        )
        response.raise_for_status()
        page = response.json()
        if not page:
            break

        profiles.extend(page)
        if len(page) < limit:
            break

        offset += limit

    return profiles


def main() -> None:
    try:
        requests.get(f"{ORION_URL}/version", timeout=5).raise_for_status()
        profiles = get_tourist_profiles()
    except requests.RequestException as e:
        print(f"ML warm-up failed: cannot reach Orion ({e})")
        sys.exit(1)

    if len(profiles) < 2:
        print("ML warm-up failed: not enough TouristProfile entities (need at least 2).")
        sys.exit(1)

    user_id = profiles[0].get("id")
    if not user_id:
        print("ML warm-up failed: first TouristProfile has no id.")
        sys.exit(1)

    try:
        result = find_affine_students(user_id=user_id, profiles=profiles, limit=3)
    except ValueError as e:
        print(f"ML warm-up failed: {e}")
        sys.exit(1)

    print(
        "ML warm-up OK:",
        f"user={result['user_id']}",
        f"hostCity={result['hostCity']}",
        f"matches={len(result['matches'])}",
    )


if __name__ == "__main__":
    main()
