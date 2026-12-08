# EcoHome

An academic AI-powered Smart Home and Energy Management System combining Wokwi ESP32 simulation, bidirectional MQTT, a local web app, and classical machine learning for energy waste detection and decision support across **three rooms and six virtual electronic devices**.

**Current development: EcoHome v2 on `develop/v2.0`; v1.0 remains the stable baseline.** The Indonesian React interface monitors three rooms, controls six Wokwi devices through acknowledged commands, shows simulated energy estimates and opt-in rule automation, and offers advisory Decision Tree recommendations based on fresh telemetry. V2 adds ESP32 sensor overrides, a backend virtual clock, daily schedules, illustrated room controls, separate virtual energy history, and an IoT monitor. User-observed December 8 live checks cover explicit AI takeover, 12 sensor overrides/restorations, six scheduled acknowledgments, energy accumulation, and Wokwi Pause/Resume; each new session still needs fresh verification. The model was trained on synthetic scenarios; its metrics do not establish real-world accuracy. See [single-mode QA](docs/verification/v2-single-mode.md), [final QA](docs/verification/v2-final-qa.md), [v1 verification](docs/verification/phase-07.md), [demo guide](docs/demo-guide.md), and [troubleshooting](docs/troubleshooting.md). This prototype is not production-ready.

## Stack and architecture

| Layer | Technology |
| --- | --- |
| UI | React, Vite, TypeScript, Tailwind CSS; Lucide React and Recharts installed |
| API | Python, FastAPI, Uvicorn |
| Messaging | Wokwi ESP32, EMQX TLS MQTT, Paho MQTT and PubSubClient |
| ML/data | NumPy, Pandas, Scikit-learn Decision Tree, Joblib |
| Verification | TypeScript, ESLint, Pytest, HTTPX |
| Persistence | Local CSV/JSON and model artifacts; no database |

```mermaid
flowchart LR
  W[Wokwi ESP32] <-->|telemetry / commands| M[Online MQTT broker]
  M <-->|Paho MQTT| B[FastAPI localhost:8000]
  B <-->|HTTP + WebSocket| F[React localhost:5173]
  B <--> D[Bounded local CSV/JSON energy ledger]
  B --> I[Local advisory inference]
  T[Synthetic data + training] --> A[Local model artifact]
  A --> I
```

Phase 03 implements the Wokwi–MQTT–FastAPI path; Phase 04 connects React to HTTP and WebSocket. Phase 05 adds conservative estimated energy accounting, bounded CSV/JSON history, configurable simulation tariff, and disabled-by-default automation. Phase 06 adds reproducible synthetic training and fresh-only local AI advice. The browser keeps at most 90 recent telemetry samples for sensor charts. The v2 energy chart uses persisted virtual-time aggregates only. AI recommendations are advisory and require user action.

`data/runtime/` contains ignored latest telemetry, bounded energy/usage CSV, small JSON settings/activity files, and bounded recommendation decisions. `data/synthetic/` holds generated synthetic CSV; `ml/training/` contains reproducible scripts; `ml/models/` holds the ignored local model, metadata and tree exports. Generated data and artifacts are recreated locally and never committed.

## EcoHome v2 development

The v2 path remains Wokwi ESP32 ↔ EMQX TLS MQTT ↔ local FastAPI ↔ React. **Simulation Mode is the only normal application mode and still requires a running Wokwi ESP32.** Firmware v2 may boot with raw sensor readings; the backend requests Simulation Mode automatically after five MQTT subscriptions and three fresh compatible room samples. The transition is confirmed only by a matching sensor ack and subsequent simulation telemetry; controls remain disabled while it is pending. Raw readings remain available, and temperature, humidity, light, and motion can be overridden and restored independently. Device state always comes from validated ESP32 telemetry or a matching positive acknowledgment. See the [telemetry](docs/architecture/telemetry.md) and [MQTT/ACL](docs/architecture/mqtt.md) contracts.

The backend virtual clock is the sole application clock (1×, 10×, 60×, 120×; play, pause, seek, reset). Controls are available in the header, each room, and Pengaturan. Automatic mode negotiation never starts the clock or appliances. Five daily schedules follow virtual time only. Manual priority lasts 30 minutes by default, or a configured duration including an explicit persistent option; manual > schedule > sensor automation. Users can release one or all priorities without enabling automation or changing device state. AI takeover requires explicit consent and a fresh safety check. Missed schedule times after a jump, outage, or restart are not replayed. See [schedules](docs/architecture/schedules.md).

The **Simulasi Rumah** page contains the original responsive SVG scenes for Ruang Tamu, Kamar Tidur, and Dapur. Wall switches, remote controls, sensor objects, and a clock hotspot in each room open backend controls. The Perangkat page remains an alternative. Lamp lighting, AC airflow, and fan motion use confirmed states; reduced-motion preferences suppress animation. The **Energi** page shows one simulated virtual-time ledger. Legacy Live records remain stored separately without appearing in normal UI. Excluded virtual intervals are not measured or backfilled: the API reports their duration/count as `null`, and the UI says “Tidak diukur”, rather than claiming zero loss. See [virtual energy](docs/architecture/virtual-energy.md). Contextual AI suggestions still need user action and disclose synthetic-model limits.

The **Pengaturan** monitor shows API, broker, confirmed subscriptions, room freshness, sequence, raw/override source, command IDs, acknowledgments, and activity. Demo presets are gated on three fresh v2 rooms and wait for real ESP32 acknowledgments. The offline scenario instructs a manual Wokwi Pause; it never fabricates a disconnection.

After updating the **private** Wokwi project's `sketch.ino` from `firmware/sketch.ino` and applying the four exact v2 rows of `docs/architecture/mqtt-acl.csv` in EMQX, check:

```powershell
Invoke-RestMethod http://localhost:8000/api/status
Invoke-RestMethod http://localhost:8000/api/simulation/state
Invoke-RestMethod http://localhost:8000/api/clock
Invoke-RestMethod http://localhost:8000/api/schedules
Invoke-RestMethod http://localhost:8000/api/energy/virtual
Invoke-RestMethod http://localhost:8000/api/monitor
```

The required live-ready state is **5/5 confirmed backend subscriptions**, **3/3 fresh v2 rooms**, and confirmed `mode:simulation`. HTTP 202 for overrides or devices is only publication; poll the matching ack endpoint and inspect subsequent telemetry. The backend rejects direct device commands without fresh telemetry from the target room in the current session, and rejects v2 commands until Simulation Mode is confirmed. The user confirmed the v2 broker ACL, private Wokwi compilation, overrides, six controls, schedules, and an AI takeover on 2026-12-08; the current session must still be checked. Existing v1 routes remain available. See [firmware/README.md](firmware/README.md) for browser steps. Never put `secrets.h` in a shared Wokwi project or Git.

## Layout

```text
frontend/                 React + Vite dashboard, typed API, WebSocket, device controls
backend/
  app/main.py             Application assembly
  app/api/                Health, messaging, energy, automation and AI routes
  app/core/               Configuration
  app/schemas/            Response contracts
  app/mqtt/               TLS MQTT bridge
  app/services/           Bounded state, energy ledger, automation, AI advice and WebSocket fan-out
  app/ml/                 Shared training/inference feature contract
  tests/                  Health, MQTT, persistence, automation, AI and WebSocket checks
  requirements.txt        Direct dependencies
  requirements-lock.txt   Full tested environment
firmware/                 Browser Wokwi circuit, TLS MQTT sketch, libraries, instructions
certs/emqx-ca.crt         Public root CA used for broker TLS verification
data/runtime/             Bounded CSV/JSON runtime data (ignored)
data/synthetic/           Generated training data (ignored)
ml/models/                Generated model, metadata and tree exports (ignored)
ml/training/              Deterministic generator and grouped trainer
docs/architecture/        Telemetry, MQTT contract and proposed broker ACL
docs/verification/        Verification evidence
scripts/                  Launch and storage helpers
```

## Windows setup

For the concise v2 startup sequence and live-session prechecks, see the [installation guide](docs/installation.md).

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

From the project root, start both services with the verified launcher. It uses the installed virtual environment and `npm.cmd`, binds to localhost only, and refuses occupied ports without stopping another process:

```powershell
Set-Location C:\Project\ecohome
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

Open `http://localhost:5173`. To stop **only** processes recorded by that launcher:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop.ps1
```

The process-level execution-policy option does not change system policy. `data/runtime/launcher-session.json` and launcher logs are ignored. If a port is occupied by an existing manual EcoHome instance, stop its own terminal with Ctrl+C before starting the launcher. The launcher does not adopt or terminate it. If a previous launcher session remains, run `stop.ps1` first. The launcher does not use Uvicorn auto-reload; restart it after backend source changes.

For separate development terminals, the existing commands remain available:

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

The Dashboard distinguishes API availability, MQTT connection, and fresh ESP32 telemetry. A room is live only when its backend receipt timestamp is at most 15 seconds old and the API/MQTT path is connected. The interface updates this age every second, uses WebSocket events with an eight-second HTTP fallback, and reconnects WebSocket after interruption. Sensor averages use only valid fresh values; active power is an estimate from rated watts and confirmed device states, not a meter reading. AI Advisor shows current local model predictions only for fresh, valid rooms; it polls every five seconds and hides stale recommendations.

In **Perangkat**, six switches are grouped by room with manual/automatic mode selectors. A switch is disabled if its room is stale, MQTT is disconnected, or its previous command is pending. HTTP 202 means the MQTT message was published; the UI waits up to 15 seconds for a matching ESP32 acknowledgment before showing success. A missing acknowledgment shows a timeout. A manual switch command sets that device to manual mode. **Energi** shows estimated current power, daily kWh/cost, actual accounted hourly buckets, device/room breakdown, operating duration and the configurable simulation tariff. **Pengaturan** displays system status, opt-in automation rules, recent activity, and the Chrome Incognito Wokwi workaround without exposing credentials.

Energy estimates exclude unknown/offline intervals and never claim measured consumption or an official PLN rate. Automation starts disabled, requires an automatic device mode, and uses only fresh telemetry while MQTT is connected. Its hysteresis, cooldown, pending acknowledgments, and local storage are documented in [energy.md](docs/architecture/energy.md).

Generate and train the local Phase 06 model from the project root, then restart the backend. This uses the existing Python environment and writes only ignored local files:

```powershell
.\backend\.venv\Scripts\python.exe ml/training/generate.py
.\backend\.venv\Scripts\python.exe ml/training/train.py
```

The generator creates exactly 10,000 **synthetic** device observations in `data/synthetic/device-scenarios.csv`; training groups by scenario with 8,000 train and 2,000 held-out test rows. The model, SHA256 metadata, and readable tree exports appear under `ml/models/`. A fresh clone shows the model as unavailable until these commands run. The resulting model has no calibrated confidence score, cannot prove human absence from PIR data, and is not a validated household energy-saving policy. Details and actual metrics are in [machine-learning.md](docs/architecture/machine-learning.md).

With Wokwi running, open **AI Advisor** to see predictions, supporting sensor readings, potential one-hour savings, and decision history. `Terapkan: matikan` sends an OFF command and waits for a matching positive ESP32 acknowledgment; HTTP 202 alone means only publication. The service rechecks freshness, device ON state, MQTT connection, pending commands and automation conflict. `Tutup saran` suppresses the current suggestion until that device goes OFF or its prediction becomes normal. A missing model yields no substitute rule prediction. Both actions are user initiated; AI never sends autonomous commands.

Phase 06 API examples:

```powershell
Invoke-RestMethod http://localhost:8000/api/ai/model
Invoke-RestMethod http://localhost:8000/api/ai/recommendations
Invoke-RestMethod http://localhost:8000/api/ai/history
# Only while a current actionable recommendation exists:
# Invoke-RestMethod -Method Post http://localhost:8000/api/ai/recommendations/living-room-lamp/apply
# Invoke-RestMethod -Method Post http://localhost:8000/api/ai/recommendations/living-room-lamp/dismiss
```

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

Phase 05 API examples:

```powershell
Invoke-RestMethod http://localhost:8000/api/energy/summary
Invoke-RestMethod 'http://localhost:8000/api/energy/history?period=hourly&limit=24'
Invoke-RestMethod http://localhost:8000/api/energy/breakdown
Invoke-RestMethod http://localhost:8000/api/automation
Invoke-RestMethod http://localhost:8000/api/activity
```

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

The original 120-minute v1 MVP target was a planning timebox, not a completion claim. This historical roadmap is retained for the stable v1 baseline. EcoHome v2 phases 2.02–2.10 were requested separately and are documented above.

| Phase | Focus and exit goal | Minutes |
| --- | --- | ---: |
| 01 | Setup, architecture, placeholder, healthy API, verified tools/storage | 20 |
| 02 | Three rooms, six devices, message contracts, Wokwi simulation | 10 |
| 03 | Bidirectional MQTT telemetry/commands and connection lifecycle | 15 |
| 04 | Indonesian React monitoring/control dashboard, live charts, and browser verification | 20 |
| 05 | Estimated energy, bounded history, simulation tariff, rule automation | 15 |
| 06 | Synthetic data, baseline ML training, inference and waste detection | 20 |
| 07 | Final integration, launcher, regression, academic docs and demo | 10 |
| 08 | Reserved follow-up beyond the requested academic MVP; not implemented | 10 |

Firmware and private Wokwi steps: [firmware/README.md](firmware/README.md). Contracts: [telemetry](docs/architecture/telemetry.md), [MQTT](docs/architecture/mqtt.md), [energy](docs/architecture/energy.md), [virtual energy](docs/architecture/virtual-energy.md), [schedules](docs/architecture/schedules.md), and [machine learning](docs/architecture/machine-learning.md). Static checks: `python scripts/verify-firmware.py` and `python scripts/verify-mqtt.py`; authenticated ACL checks: `.\backend\.venv\Scripts\python.exe scripts/probe-mqtt-acl-matrix.py`. V1 verification: [phase-07.md](docs/verification/phase-07.md); v2 verification: [v2-phase-2.09.md](docs/verification/v2-phase-2.09.md) and [single-mode refinement](docs/verification/v2-single-mode.md). [AGENTS.md](AGENTS.md) contains persistent requirements.

## References

- [Vite setup and compatibility](https://vite.dev/guide/)
- [Tailwind CSS Vite integration](https://tailwindcss.com/docs/installation/using-vite)
- [Scikit-learn installation](https://scikit-learn.org/stable/install.html)
