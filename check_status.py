#!/usr/bin/env python3
"""
Simple diagnostic tool - calls the /api/diagnostic endpoint
Shows LM Studio connectivity status in a clear format
"""

import requests
import json
import sys
import os

BACKEND_URL = "http://localhost:8000"
LM_STUDIO_URL = os.getenv("LM_STUDIO_URL", "http://127.0.0.1:1234")

print("\n" + "="*70)
print("  Backend Diagnostic Check")
print("="*70)

try:
    print(f"\nConnecting to backend at {BACKEND_URL}...")
    response = requests.get(f"{BACKEND_URL}/api/diagnostic", timeout=10)
    
    if response.status_code == 200:
        data = response.json()
        
        # Backend status
        print("\n✓ Backend is running")
        backend = data.get("backend", {})
        print(f"  Python: {backend.get('python_version')}")
        
        # LM Studio status
        lm = data.get("lm_studio", {})
        print(f"\nLM Studio Status:")
        print(f"  Configured URL: {lm.get('configured_url')}")
        
        connectivity = lm.get("connectivity", "unknown")
        if connectivity == "ok":
            print(f"  Connectivity: ✓ Connected")
            model = lm.get("model_name")
            if model:
                print(f"  Model loaded: ✓ {model}")
            else:
                print(f"  Model loaded: ✗ No models available")
                print(f"  Error: {lm.get('error')}")
        elif connectivity == "refused":
            print(f"  Connectivity: ✗ Connection Refused")
            print(f"  Error: {lm.get('error')}")
        elif connectivity == "timeout":
            print(f"  Connectivity: ✗ Timeout")
            print(f"  Error: {lm.get('error')}")
        else:
            print(f"  Connectivity: ✗ {connectivity}")
            if lm.get('error'):
                print(f"  Error: {lm.get('error')}")
        
        # Summary
        print("\n" + "-"*70)
        if connectivity == "ok" and lm.get("model_available") == "yes":
            print("✓ Everything looks good! LM Studio is ready to use.")
            print("  Try the AI Assistant in the web app: http://localhost:5173")
        else:
            print("✗ LM Studio is not working. See above for details.")
            print("\n  Next steps:")
            print("  1. Install and launch LM Studio from: https://lmstudio.ai/")
            print("  2. Load a model (e.g., Gemma 2B, Mistral 7B)")
            print("  3. Go to 'Developer' tab and click 'Start Server'")
            print("  4. Verify port is 1234")
            print("  5. Run this diagnostic again")
            print("\n  Read the full guide: LM_STUDIO_SETUP.md")
    else:
        print(f"✗ Backend returned status {response.status_code}")
        print(f"  {response.text}")
        
except requests.exceptions.ConnectionError:
    print(f"✗ Cannot connect to backend at {BACKEND_URL}")
    print(f"  → Make sure './services start' was executed")
except requests.exceptions.Timeout:
    print(f"✗ Backend timeout at {BACKEND_URL}")
except Exception as e:
    print(f"✗ Error: {e}")

print("\n" + "="*70 + "\n")
