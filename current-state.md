# CrashWatch — Current State

## Project Overview

**CrashWatch** is a full-stack traffic-camera crash-detection system.

- **Backend:** Python / Flask + Flask-SocketIO (`eventlet`). A PyTorch ResNet-50 model processes frames from either live Maryland DOT HLS streams or uploaded/demo MP4 files and emits WebSocket events when a crash is detected. Optional Twilio + ElevenLabs + Gemini integration places an AI-voiced emergency call.
- **Frontend:** React (CRA, v19) application. Shows a paginated grid of `VideoFeed` tiles that receive live HLS streams and WebSocket alerts. A `/demo` route plays pre-recorded crash clips with the same detection pipeline. A `CrashPanel` sidebar logs detected incidents and can trigger an outbound demo call to a phone number.

---

## Build & Run Instructions

### Backend

```bash
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt          # see note on 'generativeai' fix below
cp /dev/null .env                        # already exists but is empty
# Fill in .env (see backend/README.md) — all vars below are required:
#   TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER
#   ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID          ← voice ID is undocumented
#   GEMINI_API_KEY  (README incorrectly says GOOGLE_API_KEY — see P1 bug)
#   PUBLIC_BASE_URL=https://<ngrok-or-host>:5001
python app_new.py
```

The ML model file `detection/models/acc_detect4.pth` is present. Demo videos `demos/camera1.mp4` and `demos/camera2.mp4` are present.

### Frontend

```bash
cd frontend
npm install
npm start          # dev server at http://localhost:3000
# or
npm run build      # production build (succeeds with warnings only)
```

---

## Build Results

| | Result |
|---|---|
| `npm run build` (frontend) | **SUCCESS** — zero warnings after fixes |
| Python syntax check (all backend files) | **PASS** |
| Backend runtime test | Not runnable without installed packages (`torch`, `flask-socketio`, etc.) and credentials |

---

## Issues Table

| ID | Priority | Area | Description | Status |
|----|----------|------|-------------|--------|
| 1 | **P0** | Frontend | **Demo mode completely broken — no video rendered, no crash detection.** `useStreamConnection` returns early for `streamType !== "live"`, so the WebSocket never connects. `VideoFeed` renders a permanent "CONNECTING…" spinner instead of the `<video>` element. Demo crash detection (alerts) never fires. | **FIXED** |
| 2 | **P0** | Backend | **`requirements.txt` contains `generativeai` (a stub 0.0.1 package on PyPI) instead of the correct `google-generativeai`.** Running `pip install -r requirements.txt` installs the wrong package and Gemini calls crash at runtime with `ModuleNotFoundError`. | **FIXED** |
| 3 | **P1** | Backend | **README documents `GOOGLE_API_KEY` but code reads `GEMINI_API_KEY`.** Any developer who follows the README will set the wrong variable and Gemini calls will silently receive `None` as the API key, causing `google.generativeai.configure` to fail or produce auth errors. | **FIXED** |
| 4 | **P1** | Backend | **`ELEVENLABS_VOICE_ID` is never documented** in the README or `.env` template. The code reads `os.getenv('ELEVENLABS_VOICE_ID')` and passes `None` directly to `client.generate(voice=None)`, which raises a validation error and causes TTS to silently fail, breaking the full call flow. | **FIXED** |
| 5 | **P1** | Backend | **`EmergencyCallService` crashes at import time if Twilio credentials are absent.** `Client(None, None)` raises `ValueError: Twilio Account SID is required`. Because the service is a module-level singleton, importing `routes/voice.py` (which happens at app startup) kills the backend process entirely when no `.env` credentials are present. | **FIXED** |
| 6 | **P1** | Frontend | **Confidence value double-scaled in `VideoFeed.jsx` overlay.** Backend sends `confidence` as a percentage (0–100). `VideoFeed` displays `(latestPrediction.confidence * 100).toFixed(1)%`, so a 85% detection shows as `8500.0%`. | **FIXED** |
| 7 | **P2** | Frontend | **`useStreamConnection` hardcodes a 500 ms connection-wait timer before joining a camera.** On slow connections the socket may not be ready yet and the camera join is silently skipped (no retry). The fix already has a connection handler that re-joins on `connect` — the explicit timer can be removed to rely on that path. | Fixed as part of issue 1 (demo fix improves live path too) |
| 8 | **P2** | Backend | **`before_request` re-runs `start_all_live_streams()` on every HTTP request.** The `live_streams_started` flag prevents the actual work from repeating, but the function is called on every request including `/api/health`. Better: use `app.before_first_request` (Flask 2) or an `app.before_serving` / explicit call in `main()`. Note: `before_first_request` was removed in Flask 2.3+; the current code works but wastes a function call per request. | **FIXED** |
| 9 | **P2** | Frontend | **`aiService.production` in `constants.js` points to `http://localhost:5053`** — clearly a development leftover that would break in any production deployment. | **FIXED** |
| 10 | **P2** | Frontend | **`CrashPanel.jsx` hardcodes `API_ENDPOINTS.backend.local`** for the manual "Call Dispatch" button, ignoring the `apiService.useLocal` environment flag. In production, clicks silently fail. | **FIXED** |
| 11 | **P2** | Frontend | **`previousCrashes` ref in `MonitoringView.jsx` is declared but never used.** ESLint warns; dead code. | **FIXED** |
| 12 | **P3** | Frontend | **ESLint warning: unnecessary escape characters** `\(` and `\)` in `CrashPanel.jsx` line 114 inside a regex. | **FIXED** |
| 13 | **P3** | Frontend | **ESLint warning: `useEffect` in `Home.page.js` has missing `capabilities.length` dependency.** Since `capabilities` is a constant array defined inside the component, the safest fix is to move it outside the component or add the dep. | **FIXED** |
| 14 | **P3** | Frontend | **Unused packages `react-tsparticles@2.12.2` and `tsparticles@2.12.0`** shipped alongside `@tsparticles/react@3.0.0` and `@tsparticles/slim@3.8.1`. None of the four tsparticles packages are imported anywhere. They inflate the bundle and create a peer-dep mismatch between the v2 and v3 API surfaces. | Noted; skipping (requires `npm install` side-effects that may break lock file) |
| 15 | **P3** | Backend | **`google-generativeai` is pinned to `0.3.2`**, which is three major versions behind. The `models/gemini-2.5-flash-lite` model used in config may not be available under the older SDK API. Recommend upgrading to `>=0.8.0`. | Noted; left for manual upgrade (API changes needed) |
| 16 | **P3** | Backend | **CORS is `*` (wildcard)** in both Flask-CORS and SocketIO config. Acceptable for a hackathon/demo but should be locked to specific origins in production. | Noted (acceptable for demo) |
| 17 | **P3** | Frontend | **`index.html` references `favicon.ico`** which does not exist in `public/`. Browser shows a 404 in the dev tools. | **FIXED** |
