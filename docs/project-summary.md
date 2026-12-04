# EcoHome academic MVP — project summary

EcoHome demonstrates how a simulated three-room home can combine sensor telemetry, acknowledged appliance control, conservative energy estimates, rule automation, and local machine-learning advice. Its objective is educational decision support, not measured household billing, safety-critical control, or production deployment.

## System and scope

The browser-based Wokwi ESP32 DevKit V1 circuit has three DHT22 temperature/humidity sensors, three PIR motion sensors, three photoresistor modules, and six LED outputs. The outputs represent living-room lamp (12 W) and AC (750 W), bedroom lamp (12 W) and AC (500 W), and kitchen lamp (10 W) and fan (45 W). GPIO mapping, component wiring, and sensor limits are in [firmware/README.md](../firmware/README.md) and [telemetry.md](architecture/telemetry.md). These watts are virtual device ratings, not LED electrical measurements.

```mermaid
flowchart LR
  W[Wokwi ESP32<br/>3 rooms · 9 sensors · 6 outputs] <-->|TLS MQTT telemetry, commands, ack| M[EMQX broker]
  M <-->|Paho MQTT| B[FastAPI on localhost:8000]
  B <-->|HTTP + WebSocket| F[React/Vite on localhost:5173]
  B <--> D[Ignored local CSV/JSON]
  S[Deterministic synthetic CSV] --> T[Local Decision Tree training]
  T --> A[Ignored local Joblib model]
  A --> B
```

Firmware publishes three versioned room samples every five seconds, with no fabricated device timestamp. FastAPI validates them, assigns UTC receipt times, keeps one bounded latest-sample snapshot, and forwards updates over WebSocket. Commands travel back through MQTT and are considered executed only after a matching positive ESP32 acknowledgment. EMQX uses separate backend/ESP32 accounts, TLS hostname verification, a public CA, and topic-specific broker ACL rules described in [mqtt.md](architecture/mqtt.md). The app remains local except Wokwi and that existing broker.

The Indonesian dashboard distinguishes API, MQTT, and fresh IoT data; rooms older than 15 seconds are stale. Six controls, energy summaries, automation settings, AI recommendations, and activity history are available without a database. Persistence uses bounded, ignored CSV/JSON under `data/runtime/`; generated synthetic CSV and model files are ignored too. No web-app authentication, Docker, cloud deployment, LLM, or external AI API is used.

## Energy and automation

For each known confirmed-ON interval, `energy_kWh = rated_power_W × duration_seconds / 3,600,000`. Summaries aggregate by device, room, hour, and day using backend receipt times. Duplicate samples, state-transition uncertainty, offline intervals, and restart gaps are not counted as known consumption. Cost is energy multiplied by the configurable **simulation** tariff, initially Rp1,500/kWh; it is not an official PLN rate. All values are estimates. See [energy.md](architecture/energy.md).

Rule automation is disabled by default and can be enabled per device. With fresh telemetry and MQTT connected, motion plus light below 200 lux can turn a lamp ON; light above 400 lux can turn it OFF. Motion plus temperature ≥30°C can turn cooling ON; temperature ≤26°C can turn it OFF. No-motion PIR alone never turns a device OFF. Hysteresis, cooldown, pending-command tracking, and manual override prevent repeated or conflicting actions. Positive matching ESP32 acknowledgments are required to call an outcome confirmed.

## Local ML evaluation and advice

The deterministic generator produces **10,000 explicitly synthetic device observations** from 2,500 related scenarios; classes are 7,873 normal and 2,127 potential waste. A grouped 80/20 scenario split yields 8,000 training and 2,000 held-out test rows. The depth-6 Decision Tree achieved test accuracy **0.9965**, class-1 precision **0.993197**, recall **0.990950**, F1 **0.992072**, and confusion matrix `[[1555,3],[4,438]]` (true rows, predicted columns). Majority-class accuracy was **0.779** and class-1 F1 **0**; the rule that generated the labels scores **1.0 by construction**. These metrics measure recovery of synthetic assumptions, **not real-world predictive validity**. PIR absence is not treated as proof of vacancy. The model score is not calibrated confidence.

Live advice uses only the compatible local model, validated fresh sensors, MQTT connection, and confirmed device state. It skips missing/stale readings and never substitutes rule output when the model is absent. Recommendations show hypothetical watts, kWh, and cost if a device stays OFF for one hour; they are not achieved savings. Apply is user-initiated, revalidates eligibility and automation conflict, publishes an MQTT OFF command, then awaits the matching ack. Dismissals and outcomes are stored in bounded local history. Full data assumptions and evaluation are in [machine-learning.md](architecture/machine-learning.md).

## Evidence and limits

[Phase 07 verification](verification/phase-07.md) separates automated fixtures, direct Wokwi/MQTT observations, and user-observed LED changes. The prototype requires a private Wokwi project and local ignored MQTT secrets. Chrome Incognito is the verified Wokwi WiFi workaround; the ordinary-session failure cause is unknown. The user chose to retain prototype MQTT passwords for this academic demo; rotation to distinct strong values is **pending before any non-demo use**. Generated model artifacts are not committed and must be reproduced locally after cloning. This MVP is not production-ready.
