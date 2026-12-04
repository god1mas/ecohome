# Phase 04 verification — frontend dashboard

Date: **2026-12-04 (Asia/Jakarta)**. Workspace: `C:\Project\ecohome`.

**Phase 04 status: PASS.** The Indonesian dashboard consumes the existing local API and WebSocket, shows three live rooms, and controls the six defined devices through matching ESP32 acknowledgments. Energy analysis and AI Advisor remain later-phase placeholders.

## Direct checks executed in this workspace

| Check | Evidence | Result |
| --- | --- | --- |
| Frontend static/build | `npm.cmd --prefix frontend run typecheck`, `build`, `lint` all exited 0. Vite emitted a non-failing >500 kB chunk advisory for the Recharts-inclusive bundle. | **PASS** |
| Backend regression/dependencies | `backend/.venv/Scripts/python.exe -m pytest -q backend/tests`: 14 passed. `-m pip check`: no broken requirements. One existing Starlette/HTTPX deprecation warning. An earlier intermittent TestClient shutdown failure passed on isolated and full-suite reruns. | **PASS** |
| Live backend and broker | `GET /api/health`: HTTP 200, `status=ok`, `mqtt=connected`. `GET /api/status`: four confirmed subscriptions, no failures, three fresh rooms, `persistence=ok`. | **PASS** |
| Dashboard loading and live data | Installed Chrome DevTools check paused API requests and observed the loading message, then released them. Dashboard showed 3/3 fresh rooms with actual 24 °C, 40% humidity and 500 lx telemetry from the current Wokwi run; no synthetic history was injected. | **PASS** |
| WebSocket updates | Chrome captured five `snapshot` frames and 15 `telemetry` frames in the final multi-view run. Settings showed WebSocket connected. | **PASS** |
| Responsive layout | Chrome emulated 360, 768 and 1440 CSS px. `documentElement.scrollWidth` was 360, 753 and 1425 px respectively, never exceeding viewport width. Screenshots were inspected at all three widths. | **PASS** |
| Device controls and acknowledgments | Perangkat showed six enabled switches grouped by three rooms. Clicking the living-room lamp ON then OFF produced two HTTP 200 `command_ack` records with matching command IDs, `device_id=living-room-lamp`, requested `is_on`, and `ok=true`. The switch followed both confirmations and ended OFF in fresh backend telemetry. | **PASS** |
| Stale/offline/reconnect | After a deliberate 19-second browser network outage, Dashboard displayed 0/3 live rooms, `Data lama`, and API disconnected; all six controls were disabled. On network restoration, 3/3 live rooms, MQTT and WebSocket recovered. A separate blocked-backend page load showed API/MQTT disconnected and 0/3 live rooms. | **PASS** |
| HTTP fallback | A separate Chrome tab disabled its WebSocket constructor before page load while leaving HTTP, backend and MQTT running. Dashboard still showed three live rooms; Settings correctly showed WebSocket disconnected. | **PASS** |
| Browser errors | Normal live browsing produced zero console errors and no uncaught JavaScript exceptions. Deliberate command polling produced expected temporary 404 resource messages until acknowledgment; the offline test produced expected `ERR_INTERNET_DISCONNECTED` messages. | **PASS with expected test messages** |
| Source secret audit | A read-only audit scanned 70 Git-eligible files for secret-like filenames, static nonblank credential assignments, private-key markers and common token markers without printing values: zero findings. Ignored local password files were excluded. | **PASS** |
| Storage | `python scripts/measure-storage.py` after temporary Chrome-profile cleanup: 568,082,675 logical bytes and 650,264,576 cluster-rounded file bytes against 1,500,000,000. Volume free: 11,181,322,240 bytes. | **PASS** |

## User-confirmed manual observation

The user watched the private Wokwi simulation and confirmed the **living-room lamp LED visibly turned ON and OFF** when using the website switch. This visual observation is separate from the direct Chrome/API acknowledgment evidence above.

## Reproduce the live check

1. Start the backend on `localhost:8000` with ignored `backend/.env.local`, and the private Wokwi sketch in **Chrome Incognito** with ignored `firmware/secrets.h`. Wait for MQTT connection and fresh telemetry. The reason ordinary Chrome failed for Wokwi remains unknown.
2. Run `npm.cmd --prefix frontend run dev` and open `http://localhost:5173`. Dashboard should show API and MQTT connected, 3/3 fresh rooms, and actual sensor values. Settings should show four confirmed MQTT subscriptions.
3. Open Perangkat. Toggle the living-room lamp ON and OFF. Wait for the success message after each click, compare the Wokwi LED, and inspect `GET /api/commands/{command_id}` if needed. HTTP 202 alone only means published.
4. Pause Wokwi or interrupt browser networking for more than 15 seconds. Room values should become unavailable as live readings and controls should disable. Resume to confirm recovery. Recheck at 360, 768 and 1440 px if the layout changes.

The user explicitly retained the existing academic-prototype MQTT passwords despite the risk. **Rotate them to distinct non-username values before any non-demo use.** No passwords, secret files, browser profiles, runtime data, or build output are intended for Git. No database, authentication, Docker, cloud deployment, historical energy analysis, or ML features were added in Phase 04.
