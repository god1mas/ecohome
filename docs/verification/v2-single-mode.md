# EcoHome v2 single-mode refinement verification

Date: 2026-12-08. Branch: `develop/v2.0`. This record separates fixture/browser checks from live ESP32 evidence. The private Wokwi project and ignored MQTT secrets are outside Git.

## Implemented

- One normal Simulation Mode. After five MQTT subscriptions and three **new-session**, fresh v2 room samples, the backend requests ESP32 Simulation Mode if the ESP32 does not already report it. Retries are bounded (15-second ack/telemetry window, 5-second retry, 30-second backoff after three attempts). Three-room simulation telemetry determines confirmation; a requested transition also requires a matching ack. Startup/reconnect never starts the virtual clock or devices. Raw sensor values remain available; each of four fields can be independently overridden or restored.
- Manual priority defaults to 30 minutes, can be configured from 0 (persistent) through 1440 minutes, expires conservatively, and can be released per-device or globally. Release never changes a device or enables sensor automation. Schedule skips log the schedule name and specific reason. Only confirmed simulation virtual-time crossings execute schedules.
- AI actions expose their block reason. An otherwise eligible suggestion blocked only by manual/schedule priority can be taken over after explicit UI confirmation. Backend revalidates while holding the scheduling lock, publishes first, then replaces only that device's hold; failed publication leaves the original hold. HTTP 202 is not execution; a matching positive ESP32 ack is required for success. Unsafe, stale, pending, unavailable-model, and disconnected paths remain blocked.
- Header and all three room scenes expose backend virtual clock controls. Energy UI reads only the virtual ledger; old Live records stay untouched and separate. Existing scenes, confirmed-state effects, and TLS/ACL/firmware topics were preserved.

## Automated and local evidence

| Check | Result | Evidence |
| --- | --- | --- |
| Backend regression | PASS | 45 pytest cases; includes new-session mode gating, reboot renegotiation, manual duration/expiry/release, 21:00 crossing/skip reason, AI consent/failure/stale/pending checks. Fixture-based, no Wokwi implied. |
| Frontend typecheck, lint, production build | PASS | `npm.cmd run typecheck`, `npm.cmd run lint`, `npm.cmd run build`; Vite emitted only a nonfatal >500 kB chunk warning. |
| Python dependency check | PASS | `backend/.venv/Scripts/python.exe -m pip check`: no broken requirements. |
| Firmware/MQTT static checks | PASS | `scripts/verify-firmware.py` and `scripts/verify-mqtt.py`: GPIO, telemetry, JSON, topic, ACL template and TLS mapping. No firmware or ACL modification was needed. |
| Local launcher | PASS | Existing owned launcher session stopped/restarted twice; API and frontend started on localhost. No unrelated process stopped. |
| Browser layout/accessibility | PASS | Local Chrome CDP: all six pages at 360, 390, 768, 1440 px had no horizontal overflow or console errors; six room captures, keyboard Space hotspot opening, and reduced motion passed. No new testing dependency. |
| Git-eligible secret audit | PASS | 145 eligible files, zero flagged private files, private-key markers, or literal credential assignments. Public account names and the CA are not passwords. |
| Storage | PASS | 716,002,427 logical bytes; 802,529,280 cluster-rounded file bytes versus 1,500,000,000 budget. Volume free 11,183,755,264 bytes. QA Chrome profile was removed from its verified ignored workspace path. |
| Direct live API/MQTT health | PASS | Private Wokwi run: MQTT connected, 5/5 subscriptions, 3/3 fresh v2 rooms received in the current backend process, mode `simulation`, `confirmed:true`. An initial observation found ESP32 already in simulation; the later Wokwi restart exercised the automatic transition below. |
| Wokwi Stop/Start and automatic mode negotiation | PASS | User observed private Wokwi restart and Serial MQTT connection with three-room telemetry. Backend then recorded a `mode=simulation` command ID and a matching positive `sensor_ack` (`ok=true`); subsequent schema-v2 telemetry showed all three rooms in simulation with low uptime/new sequences. All six devices remained OFF and the virtual clock remained paused. This verifies this restart, not deliberate WiFi outage recovery. |
| Live sensor override and recovery | PASS | Kitchen humidity was initially `raw`; a `set` to 55 received a matching positive ESP32 sensor ack and telemetry source changed to `override`. A subsequent `clear` received a matching positive ack and telemetry returned to `raw`; 3/3 rooms stayed fresh. |
| Backend restart with live Wokwi | PASS | Stopped only the recorded EcoHome launcher PIDs and restarted it. MQTT reconnected and 3/3 new-session rooms became fresh with confirmed simulation mode within the 30-second observation window. |

## Live integration still to observe

The user previously confirmed v2 ACL permissions, Wokwi compilation/MQTT, 3/3 fresh rooms, sensor overrides, six controls, 18:00/21:00/22:00 scheduled actions, and one model recommendation with matching ESP32 ack. Those are prior-session user observations. This turn directly verified fresh telemetry, one reversible sensor override, backend restart recovery, and Wokwi restart with automatic mode command/ack and subsequent three-room simulation telemetry. It did **not** exercise manual-expiry UX or AI priority takeover against a live ESP32.

Pending direct checks: set/clear the other eleven sensor fields; per-device/global release without appliance action; accelerated 18:00 and 21:00 schedule ack; explicit AI priority takeover and matching ack/LED; virtual energy increments only for known playing intervals; deliberate WiFi outage and recovery. These paths have fixture coverage where noted above, but must not be called live PASS. No Wokwi or broker credentials may be copied into this record.

## Manual sequence

1. Start `scripts/start.ps1` and private Wokwi in Chrome Incognito. Wait for `/api/status` to show MQTT connected, 5/5 subscriptions, 3/3 fresh rooms. Check `/api/simulation/state` for `mode:simulation`, `confirmed:true`, and `negotiation.status:confirmed`; inspect `/api/monitor` for a matching sensor ack and later simulation telemetry. Never interpret HTTP 202 alone as success.
2. In Pengaturan, set and clear temperature, humidity, light, and motion separately in all rooms. Compare raw/effective values and sources after each matching ESP32 ack and fresh telemetry.
3. In Perangkat and Simulasi Rumah, send ON/OFF commands and verify six matching device ack IDs and LED states. Configure 30-minute or persistent manual priority, release one device and all devices, and verify no command or automation-mode change is caused by release.
4. Set virtual time to 17:55, choose 60x, press Putar, and observe 18:00 schedule commands/acks. Repeat for bedroom AC at 20:55/21:00. When a manual hold exists, inspect activity for a named skip reason. Seek/paused time must not replay or add unknown energy.
5. With a fresh model-generated recommendation blocked only by priority, confirm AI takeover in the UI. Verify only that device's priority is replaced, command publication returns 202, matching ESP32 ack is positive, and subsequent telemetry reflects OFF. Repeat with stale MQTT/telemetry to verify rejection. Keep sensor automation opt-in and separate.
6. Pause/Resume and Stop/Start private Wokwi. Check stale protection, virtual clock pause, renegotiation, no automatic appliance action, and fresh recovery. Do not expose the private Wokwi secret tab.

Prototype MQTT password rotation remains pending by user decision. This branch is an academic prototype, not a production release; do not merge or tag v2 without the outstanding direct observations.
