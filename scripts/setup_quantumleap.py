"""
setup_quantumleap.py
Registers the Orion → QuantumLeap subscription so that occupancy
changes from the IoT Simulator are automatically stored as time series in CrateDB.

Run: python scripts/setup_quantumleap.py
Also called automatically by ./services start after data provisioning.
"""

import requests
import sys
import time

ORION_URL = "http://localhost:1026"
QL_NOTIFY_URL = "http://quantumleap:8668/v2/notify"

HEADERS = {
    "fiware-service": "smarttourism",
    "fiware-servicepath": "/",
    "Content-Type": "application/json",
    "Accept": "application/json",
}


def wait_for_service(url: str, name: str, timeout: int = 30) -> bool:
    print(f"  Checking {name} at {url}...")
    for _ in range(timeout):
        try:
            r = requests.get(url, timeout=3)
            if r.status_code < 500:
                print(f"  ✓ {name} is ready.")
                return True
        except requests.RequestException:
            pass
        time.sleep(1)
    print(f"  ✗ {name} did not respond in {timeout}s.")
    return False


def delete_existing_ql_subscriptions():
    """Remove any subscriptions that already notify QuantumLeap to avoid duplicates."""
    try:
        r = requests.get(
            f"{ORION_URL}/v2/subscriptions",
            params={"limit": 100},
            headers=HEADERS,
            timeout=10,
        )
        r.raise_for_status()
        for sub in r.json():
            notify_url = sub.get("notification", {}).get("http", {}).get("url", "")
            if "quantumleap" in notify_url or "8668" in notify_url:
                sub_id = sub["id"]
                del_r = requests.delete(
                    f"{ORION_URL}/v2/subscriptions/{sub_id}",
                    headers=HEADERS,
                    timeout=10,
                )
                if del_r.status_code == 204:
                    print(f"  Deleted old QL subscription: {sub_id}")
    except requests.RequestException as e:
        print(f"  Warning: could not clean old subscriptions: {e}")


def create_occupancy_subscription():
    """Create the Orion subscription that forwards occupancy changes to QuantumLeap."""
    payload = {
        "description": "QuantumLeap occupancy time series — SmartTourism",
        "subject": {
            "entities": [
                {"idPattern": ".*", "type": "Museum"},
                {"idPattern": ".*", "type": "Beach"},
                {"idPattern": ".*", "type": "PointOfInterest"},
            ],
            "condition": {"attrs": ["occupancy"]},
        },
        "notification": {
            "http": {"url": QL_NOTIFY_URL},
            "attrs": ["occupancy"],
            "metadata": ["dateModified", "TimeInstant"],
        },
        "throttling": 5,
    }

    r = requests.post(
        f"{ORION_URL}/v2/subscriptions",
        json=payload,
        headers=HEADERS,
        timeout=10,
    )
    if r.status_code == 201:
        sub_id = r.headers.get("Location", "").split("/")[-1]
        print(f"  ✓ QuantumLeap subscription created: {sub_id}")
    else:
        print(f"  ✗ Failed: {r.status_code} — {r.text[:200]}")
        sys.exit(1)


def main():
    print("=" * 60)
    print("  SmartTourism — QuantumLeap Subscription Setup")
    print("=" * 60)

    if not wait_for_service(f"{ORION_URL}/version", "Orion CB"):
        sys.exit(1)

    # QuantumLeap check runs from the host machine, so use localhost
    wait_for_service("http://localhost:8668/v2/version", "QuantumLeap")

    print("\nCleaning up old QuantumLeap subscriptions...")
    delete_existing_ql_subscriptions()

    print("Creating occupancy subscription...")
    create_occupancy_subscription()

    print("\nDone. QuantumLeap will now record occupancy updates from the IoT Simulator.\n")


if __name__ == "__main__":
    main()
