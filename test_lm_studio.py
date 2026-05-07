#!/usr/bin/env python3
"""
Diagnostic script for testing LM Studio connection without the web UI.
Verifies:
1. Network connectivity to LM Studio
2. Available models
3. Direct chat API call
4. Backend /api/chat endpoint
"""

import requests
import json
import time
import sys
import os

# Add project root to path so backend package is importable
sys.path.insert(0, os.path.dirname(__file__))

from backend.utils.network import get_lm_studio_url

BACKEND_URL = "http://localhost:8000"
LM_STUDIO_URL = get_lm_studio_url()
LM_STUDIO_CHAT = f"{LM_STUDIO_URL}/api/v1/chat"
LM_STUDIO_MODELS = f"{LM_STUDIO_URL}/v1/models"


def discover_first_model(timeout=5):
    """Return the first available LM Studio model id, or raise a clear error."""
    response = requests.get(LM_STUDIO_MODELS, timeout=timeout)
    response.raise_for_status()
    data = response.json()

    if isinstance(data, dict):
        models = data.get("data") or data.get("models") or []
    elif isinstance(data, list):
        models = data
    else:
        models = []

    if not models:
        raise ValueError("No models are loaded in LM Studio. Load one first and try again.")

    first_model = models[0]
    model_id = first_model.get("id") or first_model.get("key")
    if not model_id:
        raise ValueError("LM Studio returned a model entry without an id/key field.")

    return model_id


def print_header(text):
    print(f"\n{'='*60}")
    print(f"  {text}")
    print(f"{'='*60}\n")


def test_connectivity():
    """Test if LM Studio is reachable by calling /v1/models"""
    print_header("1. Testing LM Studio Connectivity")
    print(f"Target: {LM_STUDIO_URL}")

    try:
        response = requests.get(LM_STUDIO_MODELS, timeout=5)
        print(f"✓ LM Studio is reachable (status: {response.status_code})")
        return True
    except requests.exceptions.ConnectionError as e:
        print(f"✗ Connection refused: {e}")
        print("  → Check that LM Studio is running and 'Allow connections from local network' is ON")
        return False
    except requests.exceptions.Timeout:
        print("✗ Timeout — LM Studio is not responding")
        return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False


def test_models():
    """List available models in LM Studio"""
    print_header("2. Testing Model Discovery")
    print(f"Endpoint: {LM_STUDIO_MODELS}")

    try:
        response = requests.get(LM_STUDIO_MODELS, timeout=5)
        response.raise_for_status()
        data = response.json()
        if isinstance(data, dict):
            models = data.get("data") or data.get("models") or []
        elif isinstance(data, list):
            models = data
        else:
            models = []

        if models:
            for m in models:
                model_id = m.get("id") or m.get("key") or "Unknown"
                print(f"  - {model_id}")
            return True
        else:
            print("✗ No models available in LM Studio")
            return False
    except Exception as e:
        print(f"✗ Error fetching models: {e}")
        return False


def test_direct_chat():
    """Test direct chat call to LM Studio using /api/v1/chat"""
    print_header("3. Testing Direct LM Studio Chat Call")
    print(f"Endpoint: {LM_STUDIO_CHAT}")

    try:
        model_id = discover_first_model()
    except Exception as e:
        print(f"✗ Model discovery failed: {e}")
        return False

    try:
        payload = {
            "model": model_id,
            "system_prompt": "You are a helpful assistant. Answer very briefly.",
            "input": "Say 'Hello from LM Studio' in one sentence."
        }

        print(f"Using model: {model_id}")
        print("Sending test message...")
        start = time.time()
        response = requests.post(
            LM_STUDIO_CHAT,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        elapsed = time.time() - start

        if response.status_code == 200:
            data = response.json()
            output_blocks = data.get("output", [])
            message = next(
                (b.get("content", "") for b in output_blocks if b.get("type") == "message"),
                output_blocks[-1].get("content", "") if output_blocks else ""
            )
            if message.strip():
                print(f"✓ Got response in {elapsed:.2f}s:")
                print(f"  {message[:200]}")
                return True
            else:
                print(f"✗ LM Studio returned empty message. Full response: {data}")
                return False
        else:
            print(f"✗ HTTP {response.status_code}: {response.text[:200]}")
            return False
    except requests.exceptions.Timeout:
        print("✗ Request timed out after 30s")
        return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False


def test_backend_health():
    """Test if backend API is running"""
    print_header("4. Testing Backend Availability")
    print(f"Backend URL: {BACKEND_URL}")

    try:
        response = requests.get(f"{BACKEND_URL}/docs", timeout=5)
        print(f"✓ Backend is running (status: {response.status_code})")
        return True
    except Exception as e:
        print(f"✗ Backend not reachable: {e}")
        print("  → Make sure './services start' was executed and backend is running")
        return False


def test_backend_chat():
    """Test backend /api/chat endpoint"""
    print_header("5. Testing Backend /api/chat Endpoint")
    print(f"Endpoint: {BACKEND_URL}/api/chat")

    try:
        payload = {
            "message": "Say 'Hello from backend' in one sentence.",
            "user_id": "test-user"
        }

        print("Sending test message...")
        start = time.time()
        response = requests.post(
            f"{BACKEND_URL}/api/chat",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=60
        )
        elapsed = time.time() - start

        print(f"Response status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            message = data.get("response", "")
            thinking_time = data.get("thinking_time", 0)
            print(f"✓ Got response in {elapsed:.2f}s (LM Studio time: {thinking_time:.2f}s):")
            print(f"  {message[:200]}")
            return True
        else:
            print(f"✗ HTTP {response.status_code}:")
            try:
                print(f"  {json.dumps(response.json(), indent=2)}")
            except Exception:
                print(f"  {response.text[:200]}")
            return False
    except requests.exceptions.Timeout:
        print("✗ Request timed out after 60s")
        return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False


def print_summary(results):
    """Print test summary"""
    print_header("Test Summary")

    tests = [
        ("Connectivity", results[0]),
        ("Model Discovery", results[1]),
        ("Direct Chat", results[2]),
        ("Backend Health", results[3]),
        ("Backend /api/chat", results[4])
    ]

    passed = sum(1 for _, result in tests if result)
    total = len(tests)

    for name, result in tests:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status:7} {name}")

    print(f"\nResult: {passed}/{total} tests passed")

    if all(results):
        print("\n✓ Everything is working! The LLM local is properly configured.")
    elif results[0]:
        print("\n⚠ LM Studio is reachable but there might be issues:")
        if not results[1]:
            print("  - No models loaded. Load a model in LM Studio UI.")
        if not results[2]:
            print("  - Direct chat failed. Check LM Studio logs.")
        if not results[4]:
            print("  - Backend endpoint failed. Check: tail -f backend.log")
    else:
        print(f"\n✗ LM Studio is not reachable at {LM_STUDIO_URL}. Verify:")
        print("  1. LM Studio is running and the server is started (Developer tab)")
        print("  2. 'Allow connections from local network' is ON in LM Studio Server Settings")
        print("  3. Port is 1234")
        print(f"  4. Try: curl {LM_STUDIO_MODELS}")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("  LM Studio Diagnostic Tool")
    print(f"  LM Studio URL: {LM_STUDIO_URL}")
    print("="*60)

    results = [
        test_connectivity(),
        test_models(),
        test_direct_chat(),
        test_backend_health(),
        test_backend_chat()
    ]

    print_summary(results)
