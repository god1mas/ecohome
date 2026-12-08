# EcoHome five-minute academic demonstration

## V2 single-mode demonstration

Before presenting, use the current `firmware/sketch.ino` in the **private** Wokwi project in Chrome Incognito; keep its secret tab private. Keep the four exact v2 ACL rules from `docs/architecture/mqtt-acl.csv` in EMQX without changing TLS or deny policy. Start EcoHome and check `/api/status` for **5/5** subscriptions and **3/3** fresh rooms, then `/api/simulation/state` for `mode:simulation` and `confirmed:true`. The backend negotiates simulation automatically. If these checks fail, present only fixture/static results and say live integration is pending.

| Time | Action | Evidence |
| --- | --- | --- |
| 0:00–0:45 | Open Monitor and Simulasi Rumah; show all three illustrated rooms and Wokwi circuit. | Broker, ESP32 freshness, sequence, raw sensor sources; no simulated connection. |
| 0:45–1:30 | Show automatic Mode Simulasi confirmation and use a room sensor hotspot to set and clear one value. | Matching sensor ack, raw value retained, effective value/source changed then restored in ESP32 telemetry. |
| 1:30–2:15 | Operate one lamp and one cooling device from illustrated hotspots. | HTTP publication, matching device ack, telemetry state, and LED response; no optimistic UI. |
| 2:15–3:00 | Select Sore 17:55 preset, enable the daily schedule, press Putar on bedroom clock at 60×. | 18:00 crossing yields three distinct lamp command IDs/acks; no replay after manual seek. |
| 3:00–4:00 | Open Analitik Energi Simulasi; use Potensi Boros preset and inspect contextual AI. Release one device priority or explicitly confirm AI takeover. | Virtual-time kWh, model-generated advisory, explicit approval and matching ack. |
| 4:00–5:00 | Show MQTT denial matrix, synthetic model caveat, and offline Pause instructions; restore modes and turn all devices OFF. | Source-of-truth and limitations are visible; no private credentials shown. |

The exact steps above require a live Wokwi/EMQX session each time. On 2026-12-08 the user observed explicit AI priority takeover with an ESP32 OFF acknowledgment, all 12 sensor overrides/restorations, six scheduled acknowledgments, virtual energy accumulation, and Wokwi Pause/Resume. A separate direct check after Wokwi restart recorded automatic mode command/ack and later three-room simulation telemetry. These past checks do not prove the current demo session is connected. Use `/api/monitor` and matching command IDs during the presentation; never describe a published HTTP 202 as executed. A deliberate ESP32 WiFi-outage/recovery run and complete proof that releasing priority never causes an appliance action remain pending. Keep the Phase 07 v1 demonstration below as the stable baseline.

## V1 stable demonstration

Prepare the demo before the timer: use the private Wokwi project in **Chrome Incognito** with its unshared secret, verify the existing EMQX ACL/TLS setup, generate/train the local model if this is a fresh clone, and start both services with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1` from `C:\Project\ecohome`. Check `http://localhost:8000/api/status` for MQTT connected, four confirmed subscriptions, and three fresh rooms. Open `http://localhost:5173`. Keep automation disabled and all six devices OFF initially. Do not show passwords or private Wokwi secrets on screen.

| Time | Demonstration | Evidence to point out |
| --- | --- | --- |
| 0:00–0:45 | Show the Wokwi circuit and three grouped rooms, then the Dashboard. | Nine sensors, six LED outputs, three fresh room cards, distinct API/MQTT/IoT indicators and live WebSocket readings. |
| 0:45–1:30 | Change one Wokwi room sensor and observe the Dashboard; open **Perangkat** and turn the living-room lamp ON then OFF. | Fresh reading changes; HTTP publication is followed by a matching ack and physical LED state. |
| 1:30–2:15 | Open **Energi**. Keep a device ON across at least two stable five-second telemetry samples if time permits, then OFF. | Rated power, accounted duration, real hourly kWh/cost, and simulation tariff. Explain `W × seconds / 3,600,000` and unknown/offline intervals. |
| 2:15–3:10 | With living-room temperature ≤26°C, manually turn its AC ON; enable automation for that AC in **Pengaturan/Perangkat**. | Automation publishes OFF; compare activity command ID with matching ESP32 ack and blue LED. Restore automation to disabled/manual. |
| 3:10–4:20 | With living-room light about 500 lux, turn its lamp ON; open **AI Advisor** and apply the OFF suggestion. | Actual sensor observation, Decision Tree score marked uncalibrated, hypothetical one-hour savings, ack, yellow LED OFF and decision history. Repeat ON and dismiss if time allows. |
| 4:20–5:00 | Show model evaluation and limitations, then stop services with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop.ps1` if the demo is ending. | 10,000 **synthetic** rows, grouped split, accuracy 0.9965 and class-1 F1 0.992072; explain that these do not establish real-world validity or measured savings. |

Wokwi and network latency may lengthen a command beyond the suggested segment. Wait for fresh telemetry and matching positive acknowledgment rather than claiming an action succeeded on HTTP 202 alone. If a room becomes stale, show that its controls/AI actions pause, then resume when it is fresh. Always leave devices OFF and automation settings restored after testing. The Phase 07 evidence and pending checks are in [phase-07.md](verification/phase-07.md).
