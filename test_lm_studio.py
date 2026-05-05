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

# Add backend to path
sys.path.insert(0, os.path.dirname(__file__))

BACKEND_URL = "http://localhost:8000"
LM_STUDIO_URL = os.getenv("LM_STUDIO_URL", "http://127.0.0.1:1234")
LM_STUDIO_CHAT = f"{LM_STUDIO_URL}/v1/chat/completions"
LM_STUDIO_MODELS = f"{LM_STUDIO_URL}/v1/models"

def print_header(text):
    print(f"\n{'='*60}")
    print(f"  {text}")
    print(f"{'='*60}\n")

def test_connectivity():
    """Test if LM Studio is reachable"""
    print_header("1. Testing LM Studio Connectivity")
    print(f"Target: {LM_STUDIO_URL}")
    
    try:
        response = requests.get(f"{LM_STUDIO_URL}/health", timeout=5)
        print(f"✓ LM Studio is reachable (status: {response.status_code})")
        return True
    except requests.exceptions.ConnectionError as e:
        print(f"✗ Connection refused: {e}")
        print(f"  → Check if LM Studio is running on {LM_STUDIO_URL}")
        return False
    except requests.exceptions.Timeout as e:
        print(f"✗ Timeout: {e}")
        print(f"  → LM Studio is not responding")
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
        models = data.get("data", [])
        
        if models:
            print(f"✓ Found {len(models)} model(s):")
            for model in models:
                print(f"  - {model.get('id', 'Unknown')}")
            return True
        else:
            print(f"✗ No models available in LM Studio")
            return False
    except Exception as e:
        print(f"✗ Error fetching models: {e}")
        return False

def test_direct_chat():
    """Test direct chat call to LM Studio"""
    print_header("3. Testing Direct LM Studio Chat Call")
    print(f"Endpoint: {LM_STUDIO_CHAT}")
    
    try:
        payload = {
            "model": "local-model",
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "Say 'Hello from LM Studio' in one sentence."}
            ],
            "temperature": 0.7,
            "max_tokens": 100,
            "stream": False
        }
        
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
            if data.get("choices"):
                message = data["choices"][0].get("message", {}).get("content", "")
                print(f"✓ Got response in {elapsed:.2f}s:")
                print(f"  {message}")
                return True
            else:
                print(f"✗ LM Studio returned empty response: {data}")
                return False
        else:
            print(f"✗ HTTP {response.status_code}: {response.text[:200]}")
            return False
    except requests.exceptions.Timeout:
        print(f"✗ Request timed out after 30s")
        print(f"  → LM Studio is slow to respond or not working")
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
        print(f"  → Make sure './services start' was executed and backend is running")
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
            print(f"  {message}")
            return True
        else:
            print(f"✗ HTTP {response.status_code}:")
            try:
                error_data = response.json()
                print(f"  {json.dumps(error_data, indent=2)}")
            except:
                print(f"  {response.text[:200]}")
            return False
    except requests.exceptions.Timeout:
        print(f"✗ Request timed out after 60s")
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
    elif results[0]:  # Connectivity OK but something else failed
        print("\n⚠ LM Studio is reachable but there might be issues:")
        if not results[1]:
            print("  - No models loaded in LM Studio. Load a model in LM Studio UI.")
        if not results[2]:
            print("  - Direct chat failed. Check LM Studio logs.")
        if not results[4]:
            print("  - Backend endpoint failed. Check backend logs with: tail -f backend.log")
    else:
        print("\n✗ LM Studio is not reachable. Verify:")
        print(f"  1. LM Studio is running at {LM_STUDIO_URL}")
        print(f"  2. Firewall allows connection to port 1234")
        print(f"  3. Try: curl {LM_STUDIO_URL}/v1/models")

if __name__ == "__main__":
    print("\n" + "="*60)
    print("  LM Studio Diagnostic Tool")
    print("="*60)
    
    results = [
        test_connectivity(),
        test_models(),
        test_direct_chat(),
        test_backend_health(),
        test_backend_chat()
    ]
    
    print_summary(results)
