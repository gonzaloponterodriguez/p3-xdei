"""Generate SICUE tourist profiles and send them to Orion Context Broker."""

import argparse
import math
import random
import sys

import requests
from faker import Faker

# --- Orion config ---
ORION_URL = "http://localhost:1026"
BATCH_ENDPOINT = f"{ORION_URL}/v2/op/update"
BATCH_SIZE = 100
PROFILES_PER_CITY = 50

HEADERS = {
    "fiware-service": "smarttourism",
    "fiware-servicepath": "/",
    "Content-Type": "application/json",
    "Accept": "application/json",
}

# --- National city catalog (host destinations) ---
CITIES = [
    "Madrid",
    "Barcelona",
    "Valencia",
    "Bilbao",
    "Salamanca",
    "Sevilla",
    "Zaragoza",
    "Malaga",
    "Oviedo",
    "Granada",
    "Alicante",
    "La Coruna",
    "Santiago de Compostela",
    "Palma de Mallorca",
]

DEGREES = [
    "Medicina",
    "Derecho",
    "Ingenieria de IA",
    "Psicologia",
    "Arquitectura",
    "Biotecnologia",
    "ADE",
    "Periodismo",
    "Historia",
    "Informatica",
]

INTEREST_POOL = [
    "deporte",
    "fiesta",
    "lectura",
    "gastronomia",
    "tecnologia",
    "cine",
    "musica",
    "voluntariado",
    "viajes",
    "arte",
]


def build_profile_entity(profile_id: str, faker: Faker, host_city: str) -> dict:
    """Build a single TouristProfile entity with mandatory SICUE attributes."""
    home_candidates = [city for city in CITIES if city != host_city]
    home_city = random.choice(home_candidates)
    degree = random.choice(DEGREES)
    interests = random.sample(INTEREST_POOL, k=random.randint(2, 4))

    return {
        "id": profile_id,
        "type": "TouristProfile",
        "name": {"type": "Text", "value": faker.name()},
        "homeCity": {"type": "Text", "value": home_city},
        "hostCity": {"type": "Text", "value": host_city},
        "degree": {"type": "Text", "value": degree},
        "interests": {"type": "Array", "value": interests},
    }


def generate_profiles(cities_to_process: list[str], faker: Faker, profiles_per_city: int) -> list[dict]:
    """Generate the requested number of SICUE profiles per host city."""
    entities = []
    counter = 1

    for host_city in cities_to_process:
        for _ in range(profiles_per_city):
            profile_id = f"urn:ngsi-ld:TouristProfile:SICUE{counter:05d}"
            entities.append(build_profile_entity(profile_id, faker, host_city))
            counter += 1

    return entities


def validate_profiles(entities: list[dict], profiles_per_city: int) -> dict:
    """Run sanity checks for required SICUE fields and city distribution."""
    by_host_city = {}

    for entity in entities:
        home_city = entity["homeCity"]["value"]
        host_city = entity["hostCity"]["value"]
        degree = entity["degree"]["value"]
        interests = entity["interests"]["value"]

        if home_city == host_city:
            raise ValueError(f"Invalid profile {entity['id']}: homeCity equals hostCity")
        if not degree:
            raise ValueError(f"Invalid profile {entity['id']}: degree is empty")
        if not interests:
            raise ValueError(f"Invalid profile {entity['id']}: interests is empty")

        by_host_city[host_city] = by_host_city.get(host_city, 0) + 1

    for host_city, count in by_host_city.items():
        if count != profiles_per_city:
            raise ValueError(
                f"Invalid city count for {host_city}: expected {profiles_per_city}, got {count}"
            )

    return by_host_city


def send_batches_to_orion(entities: list[dict]) -> None:
    """Send entities to Orion using /v2/op/update in append mode."""
    total = len(entities)
    n_batches = math.ceil(total / BATCH_SIZE)

    for i in range(0, total, BATCH_SIZE):
        batch = entities[i : i + BATCH_SIZE]
        resp = requests.post(
            BATCH_ENDPOINT,
            headers=HEADERS,
            json={"actionType": "append", "entities": batch},
            timeout=15,
        )
        batch_num = (i // BATCH_SIZE) + 1
        if resp.status_code == 204:
            print(f"OK batch {batch_num}/{n_batches} ({len(batch)} entities)")
        else:
            print(f"ERROR batch {batch_num}/{n_batches}: {resp.status_code} - {resp.text[:120]}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate SICUE TouristProfile entities.")
    parser.add_argument("--dry-run", action="store_true", help="Generate entities without sending to Orion.")
    parser.add_argument("--preview", type=int, metavar="N", help="Print the first N generated entities.")
    parser.add_argument("--city", type=str, metavar="CITY", help="Generate for one host city only.")
    parser.add_argument(
        "--profiles-per-city",
        type=int,
        default=PROFILES_PER_CITY,
        help=f"Profiles per host city (default: {PROFILES_PER_CITY}).",
    )
    parser.add_argument("--seed", type=int, help="Optional random seed for reproducibility.")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    faker = Faker("es_ES")
    if args.seed is not None:
        faker.seed_instance(args.seed)

    cities_to_process = CITIES
    if args.city:
        match = [city for city in CITIES if city.lower() == args.city.lower()]
        if not match:
            print(f"City not found: {args.city}")
            sys.exit(1)
        cities_to_process = match

    entities = generate_profiles(cities_to_process, faker, args.profiles_per_city)
    stats = validate_profiles(entities, args.profiles_per_city)

    print("SICUE profile generation summary")
    print("=" * 40)
    for city_name in sorted(stats.keys()):
        print(f"{city_name:25} {stats[city_name]:3d}")
    print("=" * 40)
    print(f"Total profiles: {len(entities)}")

    if args.preview and args.preview > 0:
        print("\nPreview")
        for entity in entities[: args.preview]:
            print(
                f"- {entity['id']} | {entity['name']['value']} | "
                f"{entity['homeCity']['value']} -> {entity['hostCity']['value']} | "
                f"{entity['degree']['value']} | {entity['interests']['value']}"
            )

    if args.dry_run:
        print("\nDry run enabled: no data sent to Orion.")
        return

    try:
        requests.get(f"{ORION_URL}/version", timeout=5)
    except Exception:
        print("Orion CB not available. Start containers first.")
        sys.exit(1)

    send_batches_to_orion(entities)
    print("\nDone publishing SICUE profiles to Orion.")


if __name__ == "__main__":
    main()