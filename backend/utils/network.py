import os
import subprocess


def get_lm_studio_url() -> str:
    """
    Returns the correct LM Studio base URL depending on the environment.
    - If LM_STUDIO_URL env var is set, use it directly.
    - If running inside WSL2, resolve the Windows host IP dynamically.
    - Otherwise fall back to 127.0.0.1:1234.
    """
    # 1. Explicit override always wins
    explicit = os.getenv("LM_STUDIO_URL")
    if explicit:
        return explicit.rstrip("/")

    # 2. Detect WSL2 environment
    try:
        with open("/proc/version", "r") as f:
            if "microsoft" in f.read().lower():
                # WSL2: get Windows host IP from default gateway
                result = subprocess.run(
                    ["ip", "route", "show", "default"],
                    capture_output=True, text=True, timeout=3
                )
                # Output: "default via 172.x.x.x dev eth0 ..."
                parts = result.stdout.strip().split()
                if "via" in parts:
                    windows_host_ip = parts[parts.index("via") + 1]
                    url = f"http://{windows_host_ip}:1234"
                    print(f"[LM Studio] WSL2 detected. Using Windows host IP: {url}")
                    return url
    except Exception as e:
        print(f"[LM Studio] Could not detect WSL2 host IP: {e}")

    # 3. Default fallback
    return "http://127.0.0.1:1234"
