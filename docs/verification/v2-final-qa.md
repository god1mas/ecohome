# EcoHome v2 final QA and release preparation

Date: 2026-12-09 WIB. Branch: `develop/v2.0`. This is an academic prototype review, not a production certification or stable v2 release. Detailed user-provided live observations from 2026-12-08 and their limits are in [v2-single-mode.md](v2-single-mode.md).

## Evidence classes

- **User-observed live, December 8:** Explicit website AI takeover with matching ESP32 OFF confirmation; per-device and global priority API state; all 12 sensor override/restoration sources; six acknowledged scheduled actions at 18:00/21:00/22:00; bedroom AC virtual energy increment and zero addition while paused; Wokwi Pause/Resume with stale protection and paused virtual time. The energy discrepancy was observed, but its precise cause was not traced. Command IDs and values are retained in the linked record.
- **Direct local integration in this QA:** After restarting the EcoHome-owned backend and frontend, MQTT reported connected, 5/5 subscriptions, 3/3 fresh rooms, and confirmed simulation mode. `GET /api/energy/virtual` returned `null` for unmeasured excluded-interval fields. This does not reproduce the December 8 device actions.
- **Fixture/static:** Pytest uses validated samples and stubs, not a live Wokwi. Browser checks use an isolated local headless Chrome against localhost. Firmware/MQTT scripts inspect source, contracts and ACL template; they do not prove current broker authorization.

## Regression

| Check | Result | Evidence |
| --- | --- | --- |
| Backend | PASS | 49/49 pytest cases after focused stale-command, restored-snapshot, v2 mode-gate, and connection-gap energy checks. One pre-existing Starlette/httpx deprecation warning. |
| Frontend | PASS | `npm.cmd run typecheck`, `npm.cmd run lint`, `npm.cmd run build`. Build emitted a nonfatal bundle-size warning. |
| Python dependencies | PASS | `backend/.venv/Scripts/python.exe -m pip check`: no broken requirements. |
| Firmware and MQTT static | PASS | `scripts/verify-firmware.py` and `scripts/verify-mqtt.py`: diagram/GPIO, telemetry and exact topic/ACL source contracts. |
| Responsive/accessibility smoke | PASS | Six page captures and all six pages at 360, 390, 768, and 1440 px (24 page-width checks): zero horizontal overflow or console errors; keyboard hotspot focus/Space activation and reduced-motion checks passed. Existing Chrome only; no new package. |
| Launcher restart | PASS | `stop.ps1` stopped only verified EcoHome PIDs; `start.ps1` relaunched localhost services; direct API status recovered as noted above. |
| Secret audit | PASS before staging | 147 Git-eligible files scanned, zero secret-pattern/private-path findings. `backend/.env.local` and `firmware/secrets.h` are ignored. Repeat on staged files before commit. |
| Storage | PASS before commit | 716,738,283 logical bytes; 803,434,496 cluster-rounded file bytes against 1,500,000,000 budget; volume free 11,155,156,992 bytes. Recheck after commit. |

## Release gates and corrective changes

| Gate | Status | Basis and limit |
| --- | --- | --- |
| Deliberate ESP32 WiFi outage/recovery | PENDING | User could not run this separate test. Wokwi Pause/Resume proves telemetry-loss protection, not WiFi reconnection. |
| Offline device/sensor/AI rejection | PASS fixture; PENDING deliberate live outage | A new fixture verifies stale or disconnected requests do not publish. Direct device API now requires connected MQTT, fresh target-room telemetry from the current backend session, and confirmed Simulation Mode for v2. Sensor and AI paths reject stale/disconnected states; AI also requires current-session samples and confirmed v2 mode. No deliberate live WiFi outage was performed. |
| Priority release without appliance action | PASS fixture; PENDING complete live proof | Existing fixture shows release does not publish and does not enable sensor automation. User observed correct individual/global API state. A complete live command/LED before-after trace was not supplied. Releasing priority does not cancel a previously published pending command. |
| Schedule deduplication, midnight and restart | PASS fixture; PENDING separate live run | `test_schedule.py` covers same-day dedup, midnight crossing, discontinuity and restart without replay. User observed six normal scheduled acknowledgments; no live midnight/restart schedule run was reported. |
| Energy jumps and connection gaps | PASS fixture; PARTIAL user-observed live | `test_virtual_energy.py` covers duplicate, transition, pause, explicit connection interruption, epoch jump, and restart exclusion. User observed zero added energy during 20 real seconds paused and unchanged legacy Live ledger. The 7.82% gap from uninterrupted theoretical power is not attributed to specific skipped intervals. Direct live gap accounting remains pending. |

The virtual API previously reported zero unknown intervals even though it did not measure excluded intervals. Final QA changed these fields to `null` and the UI to **Tidak diukur**. This corrects a misleading accounting claim without inventing interval totals. Simulated rated-power energy and tariff are estimates, not electrical measurements or an official PLN rate.

## Release decision

The source branch is suitable for review and academic demonstration with a live-session precheck. Stable v2 release remains **BLOCKED** by the deliberate WiFi outage/recovery test and incomplete live evidence for side-effect-free priority release and connection-gap accounting. Prototype MQTT password rotation remains pending by the user's decision. Preserve `main`, `v1.0.0`, and `v1.0.0-mvp`; do not create `v2.0.0` or merge this branch as part of final QA.
