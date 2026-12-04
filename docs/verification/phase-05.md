# Phase 05 verification — energy management and automation

Date: **2026-12-04 (Asia/Jakarta)**. Workspace: `C:\Project\ecohome`. Phase 05 implementation is complete within the requested scope; no ML or Phase 06 behavior was added.

## Automated checks

| Check | Evidence | Result |
| --- | --- | --- |
| Frontend | `npm.cmd --prefix frontend run typecheck`, `build`, `lint` exited 0. Vite emitted its existing non-failing >500 kB chunk advisory. | **PASS** |
| Backend/dependencies | `backend/.venv/Scripts/python.exe -m pytest -q backend/tests`: **22 passed**, one existing Starlette TestClient deprecation warning. `-m pip check`: no broken requirements. | **PASS** |
| Accounting tests | Six ON loads = **1,329 W** (rooms 762/512/55 W); a 750 W load for 3,600 known seconds = **0.75 kWh**, **Rp1,125** at the default simulation tariff; hourly/daily totals, duplicate samples, transitions, missing sequence, 40-second offline gap, short MQTT disconnect, and restart gap checked with validated sample fixtures and controlled receipt times. | **PASS (simulated fixtures)** |
| Persistence tests | Temp-directory CSV/JSON restoration, tariff recovery, unknown restart interval, usage/activity files, and API schema validation tested. Actual ignored runtime CSV/JSON files parsed after live run. | **PASS** |
| Automation tests | Disabled default; threshold rules; no-motion-alone protection; pending/cooldown suppression; manual mode override; disconnected/stale suspension; superseded and matching acknowledgments. | **PASS (simulated fixtures)** |
| Firmware/MQTT static checks | `python scripts/verify-firmware.py` and `python scripts/verify-mqtt.py` exited 0. No firmware, TLS transport, broker topics, or ACL rules were changed. | **PASS** |
| Source safety | `data/runtime/audit-phase04.py` scanned **80 Git-eligible files**, zero secret findings. `git check-ignore` confirmed both local password files, runtime CSV/JSON, and frontend build output are ignored. `git diff --check` exited 0. | **PASS** |
| Storage | `python scripts/measure-storage.py`: **568,539,450 logical bytes**, **650,850,304 cluster-rounded file bytes** versus 1,500,000,000-byte limit; **10,771,992,576 bytes** free on the volume. Measurement excludes directory/MFT metadata. | **PASS** |

The tests use local mocks/fixtures for long-duration, duplicate, restart, and offline scenarios. They are not evidence that Wokwi ran for an hour or that all six virtual appliances were simultaneously ON.

## Direct live integration evidence

| Check | Observed result | Result |
| --- | --- | --- |
| Broker and telemetry | Live `/api/status`: MQTT connected, four confirmed subscriptions, three fresh rooms. OpenAPI lists all seven Phase 05 paths; live summary, hourly/daily history, breakdown, automation, and activity returned HTTP 200. | **PASS** |
| Automation command and acknowledgment | With private Wokwi running, room temperature was **24°C**. The living-room AC manual ON command received a matching positive ESP32 ack. Enabling automation only for that AC published an OFF command, ID `131d7446-0bbc-4a3b-99bb-840d8ee05e93`; `GET /api/commands/{id}` returned matching `ok=true`, `is_on=false`. Original automation settings were restored afterward. | **PASS** |
| Actual energy increment | A second live AC ON command and later OFF command both received matching positive acks. At least two distinct ON telemetry samples were observed. Accounted AC duration rose **11.193 seconds**; the ledger reported **0.002331862917 kWh** and **Rp3.498** for that AC. Its LED was left OFF. | **PASS** |
| Tariff | Live `PUT /api/energy/settings` accepted Rp1,600 and then restored **Rp1,500**; both HTTP 200 responses declared a simulation tariff and included the exact configured localhost CORS origin. | **PASS** |
| Browser UI | Installed Chrome DevTools, no added test package. Energy page showed actual 0.002332 kWh, Rp3.5, and a real hourly bar. Device page showed six controls and six manual mode selectors; Settings showed automation configuration/activity. At 360, 768, 1440 CSS px, document widths were 360, 753, 1425 px respectively, with no horizontal overflow or normal-run console errors. Before the live ON interval, the chart correctly displayed an insufficient-history state. | **PASS** |

Physical visibility of the AC LED during the Phase 05 automation test was **not directly observed** by this browser probe; matching ESP32 acks and later telemetry state were observed. Phase 04 separately recorded a user-confirmed living-room lamp LED ON/OFF check. Ordinary Chrome Wokwi WiFi failure still has an unknown root cause; **Chrome Incognito** is the working workaround.

## Reproduce manually

1. Start the backend on `localhost:8000` using ignored `backend/.env.local`, start the private Wokwi simulation in **Chrome Incognito**, and start Vite on `localhost:5173`. Wait for `/api/status` to show MQTT connected, four subscriptions, and three fresh rooms.
2. Open **Energi**. Its current power should reflect only fresh rooms; historical kWh/cost remain visible as estimates if Wokwi pauses. Turn one device ON in **Perangkat** for at least two stable five-second telemetry intervals, then OFF. Require matching positive acknowledgments; refresh Energi and confirm duration, kWh, cost, and a real hourly bar increased.
3. In **Pengaturan**, enable automation, and in **Perangkat** set one device to automatic. For the cooling OFF rule, set that device ON while its room temperature is at most 26°C. Check the activity log for `automation_published` and `command_confirmed`, compare the command ID with `/api/commands/{command_id}`, and visually inspect the corresponding Wokwi LED. Restore automation to disabled/manual afterward.
4. Pause Wokwi for more than 15 seconds. Confirm fresh-room power becomes unavailable, controls disable, and no new energy accrues across the gap; resume and verify recovery. Browser network interruption may also test disconnected UI. These deliberate pause and visual LED checks remain **PENDING MANUAL VERIFICATION** for Phase 05.

The user elected to retain academic-prototype MQTT passwords despite the risk. **Credential rotation remains a pending security task before any non-demo use**; no credentials are included in source or this report. No database, authentication, Docker, cloud deployment, or ML work was added.
