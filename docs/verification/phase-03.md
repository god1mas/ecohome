# Phase 03 verification — final integration

Date: **2026-12-04 (Asia/Jakarta)**. Workspace: `C:\Project\ecohome`.

**Core integration: PASS.** This report distinguishes the user's Wokwi/EMQX browser observations from checks executed in this workspace. Phase 04 work is outside scope.

## User-confirmed manual observations

- Current Wokwi sketch compiled and ran. Wokwi WiFi worked in **Chrome Incognito**; why it failed in the ordinary Chrome session remains unknown.
- EMQX showed two simultaneous connected clients. Backend reported 4/4 confirmed subscriptions and 3/3 fresh rooms; sensor age was approximately four seconds.
- `POST /api/commands` returned HTTP 202. The living-room lamp LED visibly turned ON and OFF. `GET /api/commands/{command_id}` returned HTTP 200 with `message_type=command_ack`, `ok=true`, and `is_on=false`.
- The private Wokwi simulation was subsequently restarted, and Serial again showed MQTT connected.

## Direct checks executed here

| Check | Evidence | Result |
| --- | --- | --- |
| Live API and memory | `/api/status` reported MQTT connected, four exact SUBACK-confirmed topics, zero failures, and three fresh rooms. `/api/rooms` returned three real telemetry records; after Wokwi restart sequences reset to 1, 2, 3 and each sample was fresh. | **PASS** |
| Local persistence | Ignored `data/runtime/latest-telemetry.json` exists with exactly three room records; `persistence=ok`. The backend regression test proves restore and stale-after-restore behavior. | **PASS** |
| Live WebSocket updates | A loopback client with the configured frontend Origin received a three-room snapshot followed by living-room, bedroom, and kitchen telemetry updates with advancing sequences 124–126 and backend UTC receipt times. | **PASS** |
| Live command and ack | Living-room lamp OFF returned 202 and a matching `command_ack` with the same UUID/device/state and `ok=true`. The user's Wokwi observation confirms the physical LED response for ON and OFF. | **PASS** |
| Backend reconnect | Local Uvicorn reload changed the backend client ID; MQTT reconnected, reconfirmed all four subscriptions, and returned to three fresh rooms. | **PASS** |
| ESP32 restart recovery | After the user's Wokwi restart and Serial connection observation, backend telemetry sequences restarted at 1–3 with all rooms fresh. A separate WiFi outage/automatic reconnect was not induced. | **PASS restart; outage case untested** |
| Live broker ACL | `backend/.venv/Scripts/python.exe scripts/probe-mqtt-acl-matrix.py` used authenticated TLS and MQTT v5 PUBACK/SUBACK. All 20 exact allow rules and ten representative forbidden publish/subscribe attempts matched expected authorization. Invalid probe payloads could not actuate devices. | **PASS tested matrix** |
| Static contract and TLS mapping | `python scripts/verify-firmware.py` and `python scripts/verify-mqtt.py`: 25 parts, 47 wires, 15 unique GPIOs, two strict JSON examples, exact topics, public CA/header equality, and blank tracked secret templates. | **PASS** |
| Backend dependency and tests | `backend/.venv/Scripts/python.exe -m pip check`; `-m pytest -q backend/tests` | **PASS**, no broken requirements; 14 tests. One existing Starlette/HTTPX deprecation warning. |
| Frontend regression | `npm.cmd --prefix frontend run typecheck`, `build`, and `lint` | **PASS**, all exit 0. |
| Git remote | `origin` is `https://github.com/god1mas/ecohome.git`; remote had no branch heads at inspection. | **PASS configuration** |
| Storage | `python scripts/measure-storage.py`: approximately 644 MB cluster-rounded file bytes against 1,500 MB; approximately 11.8 GB free on C: before Git staging. | **PASS budget** |

The ACL test validates the exact allowed operations and representative denied operations through broker acknowledgements. It does not prove that every possible topic outside those probes is denied or reveal the broker's console rule ordering; keep whitelist mode or the documented All Users deny fallback. The backend's 15-second freshness window may briefly show stale rooms when Wokwi simulation pauses; message sequences and receipt times are the stronger delivery evidence. WebSocket and MQTT account passwords are never sent to the frontend.

## Credential audit and security task

The pre-staging source audit checked all 66 Git-eligible files for secret files, nonblank password assignments, private-key markers, and common access-token formats without printing values: **zero findings**. The ignored `backend/.env.local`, `firmware/secrets.h`, and runtime snapshot are excluded. Public account names appear in source and the ACL documentation. The user explicitly chose to retain the prototype MQTT credentials and accepted the associated risk; **credential rotation before any non-demo use remains a pending security task**. No secret file or password assignment may be committed.

## Remaining limitations

- Chrome Incognito is the verified Wokwi WiFi workaround; its underlying browser-session cause is unknown.
- An ESP32 WiFi outage with continuing Serial telemetry and automatic reconnect was not directly exercised. Backend reconnect and Wokwi restart recovery were observed separately.
- Phase 04 dashboard, historical data, and ML behavior were not implemented.
