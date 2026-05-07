# LM Studio Setup Guide

## Problem Detected ❌
- Port 1234 (LM Studio): **CLOSED** ❌
- Port 8000 (Backend): **OPEN** ✓
- Port 3000 (Frontend): **OPEN** ✓

**LM Studio is not running. You need to install and start it.**

---

## Installation Steps

### 1. Download LM Studio
Visit: https://lmstudio.ai/

Download the version for your operating system:
- **macOS**: arm64 or x86_64
- **Linux**: AppImage or .deb
- **Windows**: .exe

### 2. Install LM Studio
Follow the installer for your OS.

### 3. Launch LM Studio
- Open the LM Studio application
- Wait for it to fully load (UI should appear)

### 4. Load a Model

In the LM Studio UI:

1. **Search for a model** (left sidebar):
   - Click the search icon or model browser
   - Search for: `Gemma 2B` or `Mistral 7B` (lightweight options)
    - Or search for any model you want to use (Llama, Gemma, Mistral, etc.)

2. **Download and Load**:
   - Click the download/load button
   - Wait for the model to download (can take 5-30 minutes depending on size)
   - Once downloaded, it will show as "loaded" with a checkmark

### 5. Enable the Local Server

In the LM Studio UI:

1. Go to the **"Developer"** tab (left sidebar, under the home icon)
2. Click **"Start Server"**
3. Verify the following in the settings:
   - Host: `0.0.0.0` or `127.0.0.1`
   - Port: `1234` (default, **DON'T CHANGE THIS**)
   - You should see: "Server is running at http://localhost:1234"

> **WSL2 users — required extra step:**
> In LM Studio → Developer tab → Server Settings, enable:
> **"Allow CORS" → ON**
> **"Allow connections from local network" → ON**
>
> `Allow CORS` is required when the web app or backend is accessed from a browser and the LM Studio server is serving requests across origins.
> `Allow connections from local network` makes LM Studio listen on `0.0.0.0` instead of only `127.0.0.1`.
> Without these options, the backend running inside WSL2 may not reach LM Studio running on Windows, because `127.0.0.1` resolves to the WSL2 loopback instead of the Windows loopback.
> The backend automatically detects the WSL2 environment and uses the Windows host IP (the default gateway), so no manual configuration is needed.

### 6. Test the Connection

From terminal, verify LM Studio is accessible:

```bash
curl http://127.0.0.1:1234/v1/models
```

Should return something like:
```json
{
  "object": "list",
  "data": [
    {
      "id": "llama-3.1-8b-instruct",
      "object": "model",
      "owned_by": "user"
    }
  ]
}
```

The app now discovers the first available model from this endpoint automatically.
If `data` is empty, LM Studio has no loaded model and the chat request will stop with a clear error instead of using a hardcoded fallback.

### 7. Run the Diagnostic Again

```bash
source venv/bin/activate
python test_lm_studio.py
```

Should now show:
```
✓ PASS  Connectivity
✓ PASS  Model Discovery
✓ PASS  Direct Chat
✓ PASS  Backend Health
✓ PASS  Backend /api/chat
```

---

## Troubleshooting

### "Connection refused" on port 1234
- [ ] LM Studio is running? (Check system tray or run `ps aux | grep -i lm`)
- [ ] Server is started in LM Studio UI? (Go to Developer tab and click "Start Server")
- [ ] Port is 1234? (Check LM Studio Developer tab settings)
- [ ] **WSL2 only**: "Allow connections from local network" is ON in LM Studio Server Settings?

### "No models available"
- [ ] A model is loaded in LM Studio? (Should show checkmark next to model name)
- [ ] Try loading a smaller model: Gemma 2B, Mistral 7B, or similar
- [ ] Check LM Studio logs for download errors
- [ ] If you are running from WSL2, confirm both **Allow CORS** and **Allow connections from local network** are enabled in LM Studio

### Backend returns "AI service unavailable" (503)
- [ ] Run: `python test_lm_studio.py` to verify LM Studio is reachable
- [ ] Check backend logs: `tail -f backend.log`
- [ ] Check LM Studio server is actually running

### All tests pass but web UI shows errors
- [ ] Restart the web UI: Open http://localhost:5173
- [ ] Clear browser cache (Ctrl+Shift+Del)
- [ ] Check browser console for errors (F12)
- [ ] Restart backend: `./services stop && ./services start`

---

## Quick Commands

```bash
# Verify LM Studio connectivity
curl http://127.0.0.1:1234/v1/models

# Run diagnostic
source venv/bin/activate
python test_lm_studio.py

# See port discovery
python test_lm_discovery.py

# Restart everything
./services stop
./services start

# Watch backend logs
tail -f backend.log

# Test from terminal directly
curl -X POST http://127.0.0.1:1234/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "<any loaded model id from /v1/models>",
    "messages": [{"role": "user", "content": "Hi"}],
    "max_tokens": 50
  }'
```

---

## Next Steps

Once LM Studio is running and tests pass:

1. Open the web UI: http://localhost:5173
2. Try the AI Assistant chat in the app
3. If still not working, share the output of: `python test_lm_studio.py`

