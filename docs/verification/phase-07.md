# Phase 07 final verification — academic MVP

Date: **2026-12-04 (Asia/Jakarta)**. Workspace: `C:\Project\ecohome`. This record distinguishes automated/fixture checks, direct live MQTT/Wokwi observations, and LED changes reported by the user. A positive MQTT command acknowledgment is not itself visual proof. EcoHome remains an academic prototype, not a production system.

## Regression and static audit

| Check | Observed evidence | Result |
| --- | --- | --- |
| Backend tests | `backend/.venv/Scripts/python.exe -m pytest -q backend/tests`: **25 passed** in 12.54 s; one existing Starlette TestClient deprecation warning. Tests cover API contracts, telemetry, energy/offline/restart accounting, automation/manual override, and AI flows using fixtures/mocks. | **PASS (automated fixtures)** |
| Python dependencies | `backend/.venv/Scripts/python.exe -m pip check`: no broken requirements. No new dependency was installed. | **PASS** |
| Frontend | `npm.cmd --prefix frontend run typecheck`, `build`, and `lint`: exit 0. Build generated a 727.06 kB JS chunk and the existing non-failing >500 kB advisory. | **PASS** |
| Firmware circuit/contract | `python scripts/verify-firmware.py`: valid diagram, 25 unique parts, 47 valid wires, 15 unique GPIO assignments including ADC1 LDR, exact sketch pin/device/power map, strict JSON examples and LDR math. This is static validation, not Wokwi compilation in this phase. | **PASS (static)** |
| MQTT/TLS source | `python scripts/verify-mqtt.py`: exact 20 ACL documentation rows, public CA/header, TLS source and blank credential templates. Existing TLS and broker ACL behavior was preserved. | **PASS (static)** |
| Broker ACL matrix | `backend/.venv/Scripts/python.exe scripts/probe-mqtt-acl-matrix.py` authenticated both accounts over TLS with unique temporary client IDs. Each matched **15/15** cases: 10 exact-topic allows and five representative denies, including cross-account and wildcard/outside topics. The probe sends only invalid `{}` messages to allowed publish topics, so it does not change device state. No password was printed. | **PASS (live broker authorization)** |
| Local persistence format | Parsed ignored `device-usage.csv` (34 rows), `energy-hourly.csv` (1 row), and six runtime JSON files without errors. Backend reported persistence `ok` and recovered nonzero daily energy after restart. | **PASS (local/live)** |
| Model artifact | After backend restart `/api/ai/model` reported `available` with the locally trained model. Compatible metadata/checksum loading is also covered by backend tests. | **PASS (local/live)** |

## Direct live integration

| Check | Observed evidence | Result |
| --- | --- | --- |
| Clean startup and MQTT | The new `scripts/start.ps1` started backend on localhost:8000 and frontend on localhost:5173. `/api/health` returned HTTP 200 (`status=ok,mqtt=connected`); `/api/status` reported MQTT connected, **4/4** confirmed subscriptions, **3/3** fresh rooms, persistence `ok`. The launcher rejected an occupied port without starting or terminating a process. | **PASS** |
| Safe stop/restart | `scripts/stop.ps1` stopped only recorded PID identities; both ports became free (`0,0` listeners). A subsequent start succeeded, reconnected MQTT, recovered three fresh rooms, and loaded model and energy. The old manually launched Uvicorn reload child had retained port 8000 during the first attempt; its identity was verified as this workspace's process and it was stopped before the successful clean-start test. | **PASS** |
| WebSocket | A direct client received an initial `snapshot` with three rooms, then a `telemetry` event for `living-room`, with no client error. The backend broadcast path is also covered by tests. | **PASS (live)** |
| Six device commands | For `living-room-lamp`, `living-room-ac`, `bedroom-lamp`, `bedroom-ac`, `kitchen-lamp`, and `kitchen-fan`, live ON and OFF commands each received matching positive ESP32 acknowledgments and fresh matching device-state telemetry. The probe's final restoration field for one lamp was inconclusive because that final freshness read timed out; an immediate subsequent fresh `/api/rooms` response showed all six OFF. Visual confirmation for all six was not sought. | **PASS (ack + telemetry)** |
| Energy | Live current power and persisted daily totals were returned by the API; after backend restart, today's estimate remained **0.002331862917 kWh**, estimated cost **Rp3.498** at the configured simulation tariff **Rp1,500/kWh**. Device ON/OFF intervals produced records. Exact one-hour arithmetic and offline-gap behavior are fixture-tested, not timed live for an hour. | **PASS (live + fixtures)** |
| Automation | With living-room temperature **24°C**, the AC was manually turned ON and acknowledged. Enabling only that AC's automatic mode published an OFF command; matching ESP32 ack `ok=true,is_on=false` and subsequent OFF telemetry were observed. Original automation settings were restored. The user visually observed the **blue AC LED ON, then OFF**. | **PASS (live + user visual)** |
| AI apply/dismiss | At living-room light **499.6338 lux**, the lamp was turned ON with matching ack. The saved Decision Tree produced a potential-waste recommendation (uncalibrated score **1.0**, hypothetical one-hour **12 W / 0.012 kWh / Rp18**). User-initiated apply returned HTTP 202, then matching ESP32 ack `ok=true,is_on=false` and fresh OFF telemetry; dismissal returned HTTP 200, with `confirmed`/`dismissed` history. The user visually observed the **yellow lamp LED ON, then OFF**. | **PASS (live + user visual)** |
| Responsive/browser | Existing installed-Chrome DevTools probes at CSS widths **360/768/1440** recorded document widths **360/753/1425**: no horizontal overflow, zero captured browser errors. Energy, six switches/modes, automation/settings, AI model/history/synthetic disclaimer rendered. During this probe all devices were OFF, so zero active AI recommendations was expected. | **PASS (browser)** |
| Deliberate Wokwi pause/recovery | The user paused the private simulation. `/api/status` showed MQTT still connected and **0/3** fresh rooms; `/api/rooms` ages were **52.4–52.5 seconds** at first inspection. `/api/energy/summary` reported `current_power_w=null`, `power_coverage=none`; all six AI assessments were skipped as `Telemetri tidak segar`. Installed Chrome showed **6/6 device switches disabled**. After the user resumed, MQTT retained **4/4** subscriptions, **3/3** rooms were fresh at about **0.9–1.0 seconds** old with newer sequences **1045–1047**, and energy coverage returned to `complete`. | **PASS (live pause + recovery)** |
| Wokwi Stop/Start recovery | The user stopped and restarted the private simulation and observed Serial MQTT connected plus new JSON telemetry for all three rooms, with sequence **1–9**, increasing uptime, and `wifi_connected=true`. The backend initially remained at **0/3** fresh rooms with pre-restart sequences **1210–1212** and about 2,030,000 ms uptime. Several minutes later, a temporary TLS subscriber counted **2 new messages per room in 18 seconds**, and the backend accepted **3/3** fresh rooms with reset sequences **106–108** and about **187,000 ms** uptime, proving a new ESP32 boot. A later check again showed **3/3** fresh rooms, 4/4 subscriptions, persistence `ok`, and sequences **25–27** at about **52,000 ms** uptime, indicating a further uptime reset whose cause was not independently established; the ignored local JSON snapshot held subsequent sequences **31–33**. A WebSocket client received a three-room snapshot and new living-room event. The unusually long initial recovery interval is observed, but its precise cause is unknown. | **PASS (live reboot + recovery)** |
| Induced WiFi outage/recovery | Firmware reconnect behavior and stale protections are covered by static checks and fixtures. A distinct ESP32 WiFi outage was not induced; the Wokwi pause above verifies sensor-data loss and recovery while the backend MQTT client stays connected. | **PENDING MANUAL VERIFICATION (live WiFi outage)** |

The Phase 04/05/06 records contain the earlier direct dashboard, energy, automation, and AI browser action evidence. Phase 07 repeated direct integration on the same working application; it did not modify the underlying firmware, MQTT bridge, ledger, or model behavior. Wokwi compilation was previously confirmed; it was not recompiled here.

## Machine-learning evaluation

The deterministic generated dataset has **10,000 synthetic observations** across 2,500 scenarios, with labels **7,873 normal / 2,127 potential waste**. A grouped scenario split gives 8,000 training and 2,000 held-out rows with no scenario or exact feature-tuple overlap. The depth-6, 17-leaf Decision Tree's actual synthetic held-out results are:

| Metric | Value |
| --- | ---: |
| Accuracy | **0.9965** |
| Class-1 precision | **0.993197** |
| Class-1 recall | **0.990950** |
| Class-1 F1 | **0.992072** |
| Confusion matrix (true rows, predicted columns) | **`[[1555,3],[4,438]]`** |

These results evaluate recovery of rules used to label synthetic scenarios; they **do not measure real household accuracy, calibrated risk, savings, or generalization**. The synthetic-label rule itself scores 1.0 by construction, so the tree cannot claim superiority to that rule. See [ML architecture](../architecture/machine-learning.md) and [Phase 06](phase-06.md).

## Security and storage

The read-only secret scanner inspected **99 Git-eligible files** and found **zero** credential/token/private-key findings without printing values. `git check-ignore` confirmed backend and firmware local secret files, runtime session/data, generated synthetic CSV/model, and frontend build output are excluded. TLS and ACL were not weakened; the live broker-side ACL matrix passed as described above. The user chose to keep current prototype MQTT passwords; **rotation to distinct strong values remains PENDING before any use beyond the academic demo**.

The post-build/browser `python scripts/measure-storage.py` audit measured **714,142,803 logical bytes** and **799,875,072 conservative cluster-rounded file bytes**, including dependencies, caches, Git, browser probe profiles, and build output, versus the **1,500,000,000-byte** budget. Volume free space was **10,139,398,144 bytes** at that audit. This estimate excludes NTFS directory/MFT metadata but leaves substantial budget headroom. Earlier in the phase, before the final browser probe, it measured 654,264,119 logical / 738,664,448 cluster-rounded bytes.

## Remaining manual checks

| Check | Exact reproduction | Result |
| --- | --- | --- |
| Induced ESP32 WiFi outage and recovery | In the private simulation, temporarily make its WiFi unavailable without changing shared source or exposing secrets. Confirm ESP32 serial reconnect behavior, MQTT session loss/recovery, three fresh rooms after reconnect, and no false energy over the gap. Restore the original private configuration. | **PENDING MANUAL VERIFICATION** |
| Visual other-device LEDs | If visual proof of all outputs is required, repeat each device's ON/OFF command and inspect its corresponding LED. Phase 07 verified acknowledgments and fresh telemetry for all six, with user visual confirmation specifically for living-room AC and lamp. | **PENDING (other four visual outputs)** |

Chrome Incognito is the working Wokwi WiFi workaround; the ordinary-session failure's root cause remains unknown. A fresh clone must regenerate the ignored dataset/model and configure private MQTT secrets before the full live demonstration. No database, authentication, Docker, external AI, or cloud deployment was introduced.
