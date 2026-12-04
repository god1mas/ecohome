# EcoHome

An academic AI-powered Smart Home and Energy Management System combining Wokwi ESP32 simulation, bidirectional MQTT, a local web app, and classical machine learning for energy waste detection and decision support across **three rooms and six virtual electronic devices**.

**Current scope: Phase 04 dashboard.** The Indonesian React interface monitors three rooms, shows live-only sensor metrics and estimated active device power, charts real samples held in browser memory, and controls six Wokwi devices through acknowledged commands. FastAPI exposes broker/subscription status, room freshness, latest telemetry, commands/acks, and a telemetry WebSocket. Accepted samples also write one bounded local JSON snapshot. See the [Phase 04 report](docs/verification/phase-04.md) for direct browser and live integration evidence. Historical energy analysis and ML behavior remain future work.

## Stack and architecture

| Layer | Technology |
| --- | --- |
| UI | React, Vite, TypeScript, Tailwind CSS; Lucide React and Recharts installed |
| API | Python, FastAPI, Uvicorn |
| Messaging | Wokwi ESP32, EMQX TLS MQTT, Paho MQTT and PubSubClient |
| Future ML/data | NumPy, Pandas, Scikit-learn, Joblib |
| Verification | TypeScript, ESLint, Pytest, HTTPX |
| Persistence | Local CSV/JSON and model artifacts; no database |

```mermaid
flowchart LR
  W[Wokwi ESP32] <-->|telemetry / commands| M[Online MQTT broker]
  M <-->|Paho MQTT| B[FastAPI localhost:8000]
  B <-->|HTTP + WebSocket| F[React localhost:5173]
  B <--> D[Latest telemetry JSON snapshot]
  B -. later .-> I[Local ML inference]
  T[Synthetic data + training] -. later .-> A[Local model artifacts]
  A -. later .-> I
```

Phase 03 implements the Wokwi ↔ MQTT ↔ FastAPI path; Phase 04 connects React to those HTTP and WebSocket contracts. FastAPI validates broker messages and keeps latest samples/acks in memory; it atomically saves only the three latest room samples to local JSON. The browser keeps at most 90 recent telemetry samples for charts, with no fabricated or persisted history. Historical energy persistence and inference are later phases.

`data/runtime/latest-telemetry.json` is an ignored, bounded snapshot of at most three accepted room samples. `data/synthetic/` will hold training CSV; `ml/training/` will hold scripts; `ml/models/` will hold serialized models. No historical CSV, database, or ML persistence exists yet.

## Layout

```text
frontend/                 React + Vite dashboard, typed API, WebSocket, device controls
backend/
  app/main.py             Application assembly
  app/api/                Health, status, rooms and messaging routes
  app/core/               Configuration
  app/schemas/            Response contracts
  app/mqtt/               TLS MQTT bridge
  app/services/           Bounded state, JSON snapshot and WebSocket fan-out
  app/ml/                 Reserved for inference
  tests/                  Health, MQTT, persistence and WebSocket checks
  requirements.txt        Direct dependencies
  requirements-lock.txt   Full tested environment
firmware/                 Browser Wokwi circuit, TLS MQTT sketch, libraries, instructions
certs/emqx-ca.crt         Public root CA used for broker TLS verification
data/runtime/             Latest telemetry JSON snapshot (ignored)
data/synthetic/           Generated training data (ignored)
ml/models/                Generated models (ignored)
ml/training/              Reserved for training scripts
docs/architecture/        Telemetry, MQTT contract and proposed broker ACL
docs/verification/        Verification evidence
scripts/                  Launch and storage helpers
```

## Windows setup

Tested: Node 24.19.0, npm 11.17.0, Python 3.14.5 x64. Vite requires Node 20.19+ on the 20.x line or 22.12+; prefer the tested Node 24 version. The Python lock is tested with Python 3.14 on Windows x64. See [verification](docs/verification/phase-01.md) for results.

From the root, install only if dependencies are absent or changed:

```powershell
Set-Location C:\Project\ecohome
npm.cmd --prefix frontend ci --cache frontend/.npm-cache
python -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install --no-cache-dir --only-binary=:all: -r backend/requirements-lock.txt
```

Do not recreate a working virtual environment unnecessarily. No global package or execution-policy changes are needed. Use direct commands below when `.ps1` scripts are blocked.

Optional frontend configuration:

```powershell
Copy-Item .env.example frontend/.env.local
```

Edit `VITE_API_BASE_URL` there and restart Vite. Default: `http://localhost:8000`. `VITE_` values are public and embedded in builds. Backend CORS defaults to `http://localhost:5173`; optionally set `$env:ECOHOME_FRONTEND_ORIGIN = 'http://localhost:5173'` in its terminal. Only HTTP loopback origins on port 5173 are accepted.

For MQTT, enter the **backend** account password locally in ignored `backend/.env.local` as `ECOHOME_MQTT_PASSWORD=...`. Leave it empty to run the API without broker access. The ignored firmware `firmware/secrets.h` holds the **ESP32** account password as `#define ECOHOME_MQTT_PASSWORD "..."`; only add that file to a private, unshared Wokwi project. Rotate prototype MQTT passwords before any use outside the academic demo and choose values distinct from public account names. Tracked `.example` files contain no password. `certs/emqx-ca.crt` is the public verified CA. Apply the exact [EMQX ACL rules](docs/architecture/mqtt.md) in the deployment console before treating the accounts as restricted. **Chrome Incognito worked for Wokwi WiFi in the verified run; the reason the ordinary Chrome session failed is unknown.**

## Run locally

Terminal 1:

```powershell
Set-Location C:\Project\ecohome\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host localhost --port 8000 --reload
```

Terminal 2:

```powershell
Set-Location C:\Project\ecohome\frontend
npm.cmd run dev
```

Open **http://localhost:5173**. API docs: http://localhost:8000/docs. Both servers bind to loopback. Vite fails on port conflicts instead of silently changing ports. Ctrl+C stops each server. Optional `scripts/run-backend.ps1` and `scripts/run-frontend.ps1` wrap these commands where script execution is permitted.

The Dashboard distinguishes API availability, MQTT connection, and fresh ESP32 telemetry. A room is live only when its backend receipt timestamp is at most 15 seconds old and the API/MQTT path is connected. The interface updates this age every second, uses WebSocket events with an eight-second HTTP fallback, and reconnects WebSocket after interruption. Sensor averages use only valid fresh values; active power is an estimate from rated watts and confirmed device states, not a meter reading. Energy and AI Advisor remain placeholders for later phases.

In **Perangkat**, six switches are grouped by room. A switch is disabled if its room is stale, MQTT is disconnected, or its previous command is pending. HTTP 202 means the MQTT message was published; the UI waits up to 15 seconds for a matching ESP32 acknowledgment before showing success. A missing acknowledgment shows a timeout. **Pengaturan** displays system status and the Chrome Incognito Wokwi workaround without exposing credentials.

```powershell
Invoke-RestMethod http://localhost:8000/api/health
```

Expected HTTP 200 JSON:

```json
{"status":"ok","service":"ecohome-api","version":"0.1.0","mqtt":"unconfigured"}
```

With both clients connected, inspect telemetry and send one command:

```powershell
Invoke-RestMethod http://localhost:8000/api/status
Invoke-RestMethod http://localhost:8000/api/rooms
Invoke-RestMethod http://localhost:8000/api/telemetry/latest
$body = @{ device_id = 'kitchen-fan'; is_on = $true } | ConvertTo-Json
$sent = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/commands -ContentType application/json -Body $body
Invoke-RestMethod "http://localhost:8000/api/commands/$($sent.command_id)"
```

The last request returns 404 until the ESP32 acknowledgement arrives. `GET /api/status` distinguishes a connected backend from confirmed subscriptions and fresh Wokwi telemetry; `fresh_rooms` should be 3 during a running simulation. WebSocket updates are at `ws://localhost:8000/ws/telemetry` for the local frontend origin. With no backend password, health says `mqtt: unconfigured`, telemetry is empty, and commands return 503. `published` means Paho queued the MQTT command; it does not prove that the LED changed. See [MQTT contract and ACL](docs/architecture/mqtt.md).

## Verification and storage

```powershell
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run lint
.\backend\.venv\Scripts\python.exe -m pip check
Push-Location backend
.\.venv\Scripts\python.exe -m pytest
Pop-Location
git status --short --branch
python scripts/measure-storage.py
```

The storage script includes dependencies, `.git`, caches, and builds. It reports actual file bytes and a conservative Windows cluster-rounded storage estimate, and fails if the larger exceeds **1,500,000,000 bytes (1.5 decimal GB)**. Directory/MFT metadata is excluded. Actual disk free space is also reported. The original planning estimate was approximately 10 GB free; use measurements instead. Pip downloads are not cached. npm's workspace cache is ignored and counted if present; it was removed after Phase 01 installation to save space. Avoid duplicate environments, Docker, native build toolchains, browser testing frameworks, and large datasets/models. Cap future runtime logs and synthetic datasets.

If Git reports dubious ownership because this workspace was initialized by the sandbox account, scope the trust override to this checkout and command: `git -c safe.directory=C:/Project/ecohome status --short --branch`. No global Git settings were changed during setup.

No database, app authentication, Docker, cloud deployment, or local LLM is configured. Wokwi and the existing EMQX broker are the only non-local runtime components. Setup downloads require internet access.

## Eight-phase roadmap

The 120-minute MVP target is a planning timebox, not a completion claim. Reassess if setup/integration troubleshooting takes longer. Later phases require explicit authorization.

| Phase | Focus and exit goal | Minutes |
| --- | --- | ---: |
| 01 | Setup, architecture, placeholder, healthy API, verified tools/storage | 20 |
| 02 | Three rooms, six devices, message contracts, Wokwi simulation | 10 |
| 03 | Bidirectional MQTT telemetry/commands and connection lifecycle | 15 |
| 04 | Indonesian React monitoring/control dashboard, live charts, and browser verification | 20 |
| 05 | Energy analysis and bounded local historical persistence | 15 |
| 06 | Synthetic data, baseline ML training, inference and waste detection | 20 |
| 07 | Decision support integration and end-to-end scenarios | 10 |
| 08 | Final verification, storage review, academic docs and demo | 10 |

Firmware and private Wokwi steps: [firmware/README.md](firmware/README.md). Contracts: [telemetry](docs/architecture/telemetry.md) and [MQTT](docs/architecture/mqtt.md). Static checks: `python scripts/verify-firmware.py` and `python scripts/verify-mqtt.py`; authenticated ACL checks: `.\backend\.venv\Scripts\python.exe scripts/probe-mqtt-acl-matrix.py`. Verification: [docs/verification/phase-04.md](docs/verification/phase-04.md). Stop after Phase 04. [AGENTS.md](AGENTS.md) contains persistent requirements.

## References

- [Vite setup and compatibility](https://vite.dev/guide/)
- [Tailwind CSS Vite integration](https://tailwindcss.com/docs/installation/using-vite)
- [Scikit-learn installation](https://scikit-learn.org/stable/install.html)
