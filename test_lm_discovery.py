#!/usr/bin/env python3
"""
Advanced LM Studio diagnostic - checks common ports and network issues
"""

import socket
import requests
import subprocess
import platform


LM_STUDIO_MODELS_ENDPOINT = "/v1/models"

def check_port(host, port, timeout=2):
    """Check if a port is open"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except:
        return False

def probe_lm_studio_endpoints(host, port):
    """Probe common LM Studio endpoints"""
    base_url = f"http://{host}:{port}"
    endpoints = [
        "/health",
        LM_STUDIO_MODELS_ENDPOINT,
        "/v1/chat/completions",
        "/api/models"
    ]
    
    print(f"\n  Probing {base_url}:")
    for endpoint in endpoints:
        try:
            response = requests.get(f"{base_url}{endpoint}", timeout=2)
            print(f"    {endpoint:30} → HTTP {response.status_code}")
            if endpoint == LM_STUDIO_MODELS_ENDPOINT:
                try:
                    data = response.json()
                    models = data.get("data") or data.get("models") or []
                    if models:
                        first_model = models[0]
                        model_name = first_model.get("id") or first_model.get("key")
                        if model_name:
                            print(f"      first model: {model_name}")
                    else:
                        print("      no models loaded")
                except Exception:
                    print("      unable to parse model list")
            return True
        except:
            pass
    return False

print("\n" + "="*70)
print("  LM Studio Port Discovery Tool")
print("="*70)

host = "127.0.0.1"
common_ports = [1234, 8000, 8001, 5000, 5001, 5002, 8080, 8081, 3000, 11434]

print(f"\nChecking common ports on {host}:")
print("-" * 70)

open_ports = []
for port in common_ports:
    status = "OPEN" if check_port(host, port) else "closed"
    marker = "✓" if status == "OPEN" else "✗"
    print(f"{marker} {port:5d} {status}")
    if status == "OPEN":
        open_ports.append(port)

if open_ports:
    print(f"\n✓ Found {len(open_ports)} open port(s): {open_ports}")
    print("\nAttempting to detect LM Studio...")
    for port in open_ports:
        if probe_lm_studio_endpoints(host, port):
            print(f"  → LM Studio might be running on port {port}")
else:
    print("\n✗ No open ports found on 127.0.0.1")

# Check for processes
print("\n" + "="*70)
print("  Checking running processes...")
print("="*70)

system = platform.system()
if system == "Linux":
    try:
        result = subprocess.run(["ps", "aux"], capture_output=True, text=True)
        lm_processes = [line for line in result.stdout.split("\n") if "lm" in line.lower() or "studio" in line.lower()]
        if lm_processes:
            print("\n✓ Found LM-related processes:")
            for proc in lm_processes[:5]:
                print(f"  {proc}")
        else:
            print("\n✗ No LM Studio processes found")
            print("  → LM Studio might not be running")
    except:
        pass
elif system == "Darwin":  # macOS
    try:
        result = subprocess.run(["ps", "aux"], capture_output=True, text=True)
        lm_processes = [line for line in result.stdout.split("\n") if "lm" in line.lower() or "studio" in line.lower()]
        if lm_processes:
            print("\n✓ Found LM-related processes:")
            for proc in lm_processes[:5]:
                print(f"  {proc}")
        else:
            print("\n✗ No LM Studio processes found")
    except:
        pass

print("\n" + "="*70)
print("  Quick Fix Checklist")
print("="*70)
print("""
1. LM Studio must be installed and running:
   → Download from: https://lmstudio.ai/
   → Run: ./LM Studio (or equivalent for your OS)

2. Load a model in LM Studio:
   → Open LM Studio UI
   → Search for a model (e.g., "Gemma 2B")
   → Click "Load" to download and load it

3. Enable the server in LM Studio:
   → Go to "Developer" tab
   → Click "Start Server"
   → Verify port is 1234 (default)

4. Test the connection:
    → Run: curl http://127.0.0.1:1234/v1/models
    → Should see a JSON list with at least one model under "data" or "models"

5. Then run the main diagnostic:
   → python test_lm_studio.py

6. Environment variable (if needed):
   → export LM_STUDIO_URL=http://127.0.0.1:1234
   → Then restart backend: ./services stop && ./services start
""")
