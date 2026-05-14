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

# Headers for GET/DELETE requests (Orion rejects Content-Type for these)
HEADERS_NO_CONTENT = {
    "fiware-service": "smarttourism",
    "fiware-servicepath": "/",
    "Accept": "application/json",
}

# Headers for POST/PUT requests (Content-Type required)
HEADERS_WITH_CONTENT = {
    "fiware-service": "smarttourism",
    "fiware-servicepath": "/",
    "Content-Type": "application/json",
    "Accept": "application/json",
}


def wait_for_service(url: str, name: str, timeout: int = 30, require_200: bool = True) -> bool:
    """
    Wait for a service to be ready.
    
    Args:
        url: Service endpoint to check
        name: Service name for display
        timeout: Seconds to wait
        require_200: If True, only HTTP 200 is accepted. If False, any response < 500 is OK.
    """
    print(f"  Checking {name} at {url}...")
    for attempt in range(timeout):
        try:
            # Use headers without Content-Type for Orion (to avoid 400 errors)
            headers = HEADERS_NO_CONTENT if "1026" in url else None
            r = requests.get(url, headers=headers, timeout=3)
            
            if require_200:
                # Strict mode: only HTTP 200 is acceptable
                if r.status_code == 200:
                    print(f"  ✓ {name} is ready (HTTP {r.status_code}).")
                    return True
                elif attempt < timeout - 1:
                    pass  # Silent retry
                else:
                    print(f"  ✗ {name} returned HTTP {r.status_code} (expected 200).")
                    return False
            else:
                # Lenient mode: HTTP < 500 is acceptable
                if r.status_code < 500:
                    print(f"  ✓ {name} is ready (HTTP {r.status_code}).")
                    return True
                elif attempt < timeout - 1:
                    pass  # Silent retry
                else:
                    print(f"  ✗ {name} returned HTTP {r.status_code}.")
                    return False
                    
        except requests.RequestException as e:
            if attempt == timeout - 1:
                print(f"  ✗ {name} connection failed: {str(e)[:100]}")
            pass
        
        if attempt < timeout - 1:
            time.sleep(1)
    
    return False


def delete_existing_ql_subscriptions():
    """Remove any subscriptions that already notify QuantumLeap to avoid duplicates."""
    try:
        print("  Fetching existing subscriptions from Orion...")
        r = requests.get(
            f"{ORION_URL}/v2/subscriptions",
            params={"limit": 100},
            headers=HEADERS_NO_CONTENT,  # No Content-Type for GET
            timeout=10,
        )
        
        # Check for 400 errors (incorrect headers)
        if r.status_code == 400:
            print(f"  ⚠️  HTTP 400 Bad Request when fetching subscriptions.")
            print(f"     Response: {r.text[:300]}")
            print(f"     Headers sent: {HEADERS_NO_CONTENT}")
            return
        
        r.raise_for_status()
        subscriptions = r.json()
        print(f"  Found {len(subscriptions)} existing subscription(s).")
        
        for sub in subscriptions:
            notify_url = sub.get("notification", {}).get("http", {}).get("url", "")
            if "quantumleap" in notify_url or "8668" in notify_url:
                sub_id = sub["id"]
                print(f"  Deleting old QL subscription: {sub_id}...")
                del_r = requests.delete(
                    f"{ORION_URL}/v2/subscriptions/{sub_id}",
                    headers=HEADERS_NO_CONTENT,  # No Content-Type for DELETE
                    timeout=10,
                )
                if del_r.status_code == 204:
                    print(f"    ✓ Deleted: {sub_id}")
                elif del_r.status_code == 400:
                    print(f"    ⚠️  Delete failed (HTTP 400): {del_r.text[:200]}")
                else:
                    print(f"    ⚠️  Delete failed ({del_r.status_code}): {del_r.text[:200]}")
                    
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

    print("  Creating QuantumLeap subscription...")
    r = requests.post(
        f"{ORION_URL}/v2/subscriptions",
        json=payload,
        headers=HEADERS_WITH_CONTENT,  # Include Content-Type for POST
        timeout=10,
    )
    
    if r.status_code == 201:
        sub_id = r.headers.get("Location", "").split("/")[-1]
        print(f"  ✓ QuantumLeap subscription created: {sub_id}")
    elif r.status_code == 400:
        print(f"  ✗ HTTP 400 Bad Request.")
        print(f"     Response: {r.text[:300]}")
        print(f"     Headers sent: {HEADERS_WITH_CONTENT}")
        print(f"     Payload: {payload}")
        sys.exit(1)
    else:
        print(f"  ✗ Failed ({r.status_code}): {r.text[:200]}")
        sys.exit(1)


def main():
    print("=" * 60)
    print("  SmartTourism — QuantumLeap Subscription Setup")
    print("=" * 60)

    # Orion must be ready (strict: HTTP 200 required)
    if not wait_for_service(f"{ORION_URL}/version", "Orion CB", require_200=True):
        print("  Aborting: Orion CB is not ready.")
        sys.exit(1)

    # QuantumLeap check (more lenient: just needs to respond)
    # Note: QuantumLeap endpoint verified independently
    wait_for_service("http://localhost:8668/v2/version", "QuantumLeap", require_200=False)

    print("\nCleaning up old QuantumLeap subscriptions...")
    delete_existing_ql_subscriptions()

    print("Creating occupancy subscription...")
    create_occupancy_subscription()

    print("\nDone. QuantumLeap will now record occupancy updates from the IoT Simulator.\n")


if __name__ == "__main__":
    main()
