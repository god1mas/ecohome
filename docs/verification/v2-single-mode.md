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

## Additional live evidence supplied by the user (2026-12-08)

These observations were supplied by the user for final QA. They are recorded as **user-observed live evidence**, not as commands or screenshots reproduced in this QA run. The earlier direct checks above remain separate.

| Test | Result | User-provided evidence and limit |
| --- | --- | --- |
| A — AI priority takeover | PASS (user-observed) | The website's explicit takeover for `living-room-lamp` succeeded without PowerShell priority release. Command `4018a5a7-b1c4-4a9f-b6ac-d8bd1a284b60` reached `confirmed`; ESP32 confirmed OFF at `2026-12-08T16:33:41.489650Z`. This establishes the acknowledged action, not a new visual LED observation. |
| B — priority release | PASS for API state (user-observed) | Individual release removed `living-room-lamp` while preserving other holds. Global release returned empty `manual_holds`, `schedule_holds`, and `pending`. Absence of unintended appliance actions remains PENDING for complete live evidence; fixture tests show release itself does not publish. |
| C — all sensor overrides and restoration | PASS for source/restoration (user-observed) | All 12 fields across three rooms reported `override`, with raw values retained. Kitchen light reported 299 lux for planned input 300 lux; exact input accuracy is unverified. All 12 then returned to `raw`; effective values matched raw readings. Mode remained simulation, 3/3 rooms fresh, and device states were unchanged between the two snapshots. |
| D — smart scheduling | PASS for six acknowledged commands (user-observed) | At virtual 18:00 all three lamps turned ON; at 21:00 bedroom AC turned ON; at 22:00 living-room and kitchen lamps turned OFF. Six matching ESP32 acknowledgments are listed below. This does not alone prove midnight/dedup/restart behavior. |
| E — virtual energy | PASS for observed accumulation, pause, and ledger separation (user-observed) | Bedroom AC 500 W, virtual clock 60x. From `2026-12-11 12:00:00 WIB` to `13:01:15.570936 WIB`, energy rose from `0.147427329167` to `0.618009665` kWh: increment `0.470582335833` kWh. Continuous theoretical energy for 3,675.570936 virtual seconds is about `0.510496` kWh, so observed accounting is about 7.82% lower. Pausing for 20 real seconds added zero energy. The legacy Live ledger SHA256 was unchanged. The exact cause of the difference was **not** directly verified. |
| F — Wokwi Pause/Resume | PASS for telemetry-loss protection and recovery (user-observed) | Pause yielded 0/3 fresh rooms, mode `unknown`, `confirmed:false`, while backend MQTT remained connected with 5/5 subscriptions. Resume restored 3/3 fresh rooms and confirmed simulation. Clock recovered `ready:true`, `playing:false`, at the unchanged virtual timestamp `2026-12-11T13:01:15.570936+07:00`. This is not a deliberate ESP32 WiFi-outage test. |

Scheduled command correlation supplied by the user:

| Virtual time | Device and action | Command ID |
| --- | --- | --- |
| 18:00 | living-room-lamp ON | `68ea3225-6dda-4f2b-a275-28c9996358fe` |
| 18:00 | bedroom-lamp ON | `f446fa4c-fa54-40b5-8d9f-28d596d20098` |
| 18:00 | kitchen-lamp ON | `e037184d-6aeb-406f-8a63-b13d3557b881` |
| 21:00 | bedroom-ac ON | `c0db6350-8cd9-4540-800b-124cdd8917e6` |
| 22:00 | living-room-lamp OFF | `037d19be-dbbe-4203-b1df-9af598dc3c02` |
| 22:00 | kitchen-lamp OFF | `4319da63-ec5f-4b03-8792-8bb0d225f2a8` |

The virtual ledger counts only consecutive validated, same-state ON samples in the same clock epoch and speed, with expected ESP32 sequence progression and a bounded receipt gap. Transitions, pauses, jumps, duplicates, offline gaps, and restart gaps are omitted rather than extrapolated. This behavior can make the estimate lower than uninterrupted rated-power arithmetic. The observed 7.82% difference has not been traced to particular omitted intervals.

## Remaining direct checks

Deliberate ESP32 WiFi outage and recovery is **PENDING**: the user could not perform that separate test during final QA. Full live proof that priority release emits no unintended appliance command is also PENDING. Schedule deduplication, midnight handling and restart, plus energy exclusion across jumps and connection gaps, have fixture coverage but not a separate full live run. These limits do not invalidate the acknowledged actions above. No Wokwi or broker credentials may be copied into this record.

## Manual sequence

1. Start `scripts/start.ps1` and private Wokwi in Chrome Incognito. Wait for `/api/status` to show MQTT connected, 5/5 subscriptions, 3/3 fresh rooms. Check `/api/simulation/state` for `mode:simulation`, `confirmed:true`, and `negotiation.status:confirmed`; inspect `/api/monitor` for a matching sensor ack and later simulation telemetry. Never interpret HTTP 202 alone as success.
2. In Pengaturan, set and clear temperature, humidity, light, and motion separately in all rooms. Compare raw/effective values and sources after each matching ESP32 ack and fresh telemetry.
3. In Perangkat and Simulasi Rumah, send ON/OFF commands and verify six matching device ack IDs and LED states. Configure 30-minute or persistent manual priority, release one device and all devices, and verify no command or automation-mode change is caused by release.
4. Set virtual time to 17:55, choose 60x, press Putar, and observe 18:00 schedule commands/acks. Repeat for bedroom AC at 20:55/21:00. When a manual hold exists, inspect activity for a named skip reason. Seek/paused time must not replay or add unknown energy.
5. With a fresh model-generated recommendation blocked only by priority, confirm AI takeover in the UI. Verify only that device's priority is replaced, command publication returns 202, matching ESP32 ack is positive, and subsequent telemetry reflects OFF. Repeat with stale MQTT/telemetry to verify rejection. Keep sensor automation opt-in and separate.
6. Pause/Resume and Stop/Start private Wokwi. Check stale protection, virtual clock pause, renegotiation, no automatic appliance action, and fresh recovery. Do not expose the private Wokwi secret tab.

Prototype MQTT password rotation remains pending by user decision. This branch is an academic prototype, not a production release; do not merge or tag v2 without the outstanding direct observations.
