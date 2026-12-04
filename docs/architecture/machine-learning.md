# Phase 06 local machine learning contract

EcoHome uses one local Scikit-learn `DecisionTreeClassifier` to flag **potential** energy waste for the six existing virtual devices. It does not forecast consumption or make autonomous decisions. Predictions depend on a compatible locally generated model, validated latest telemetry, MQTT connectivity, and the existing 15-second room freshness limit. No external AI service or household data is used for training.

## Synthetic scenario generator

Run from `C:\Project\ecohome` with the existing virtual environment:

```powershell
.\backend\.venv\Scripts\python.exe ml/training/generate.py
.\backend\.venv\Scripts\python.exe ml/training/train.py
```

`generate.py` uses Python `random.Random(606)` to produce **2,500 scenarios × 2 adjacent steps × 2 devices = 10,000 device observations**, all marked `source=synthetic`. Each scenario belongs to one of the three real room IDs; its two steps share nearby temperature, humidity, light and motion conditions. Devices use the six real IDs and types lamp, AC, fan. Confirmed ON/OFF is simulated. Every tenth scenario samples additional values near decision boundaries. Output is ignored `data/synthetic/device-scenarios.csv`; regenerating with the same source and seed gives identical CSV bytes.

Columns are `source`, `scenario_id`, `step`, `room_id`, `device_id`, `device_kind`, `is_on`, `temperature_c`, `humidity_pct`, `light_lux`, `motion_detected`, `label`. Only six columns enter the model, in the same order at training and inference: `device_kind`, `is_on`, `temperature_c`, `humidity_pct`, `light_lux`, `motion_detected`. All are obtainable from validated runtime telemetry and the fixed device catalog. Scenario identifiers, room IDs, timestamps, rated power, target labels and cost are **not** model features. Temperature is °C, humidity is %, light is approximate lux, and the boolean state/motion values are encoded as 0/1. Inference skips a device when any required sensor is null.

Target `0` means **normal under the synthetic assumption**; `1` means **potential energy waste under the synthetic assumption**. The deterministic label is 1 only when the device is ON and: a lamp has light ≥450 lux; an AC has temperature ≤23°C; or a fan has temperature ≤24°C **and** humidity ≤65%. Otherwise it is 0. PIR absence alone never creates a waste label and is not proof that a room is empty. Synthetic class distribution in the generated run: **7,873 normal; 2,127 potential waste**. These thresholds are teaching assumptions, not validated home-occupancy, comfort, or tariff policy.

## Training and evaluation

`train.py` requires the exact generated CSV schema. A seeded `GroupShuffleSplit(test_size=0.2, random_state=606)` keeps entire scenarios together: **2,000 scenarios / 8,000 rows for training; 500 scenarios / 2,000 rows for held-out testing**. It rejects overlapping scenario IDs and identical model-feature tuples across splits. A fixed `OneHotEncoder` handles device type; the other five fields pass through unchanged. The tree has fixed `max_depth=6`, `min_samples_leaf=30`, and seed 606. These choices were set before reading the held-out scores; no test-set tuning is performed.

Observed held-out results from the generated dataset:

| Measure | Value |
| --- | ---: |
| Accuracy | 0.9965 |
| Class-1 precision | 0.993197 |
| Class-1 recall | 0.990950 |
| Class-1 F1 | 0.992072 |
| Support (class 0 / 1) | 1,558 / 442 |
| Confusion matrix, true rows 0/1 and predicted columns 0/1 | `[[1555, 3], [4, 438]]` |
| Majority-class baseline accuracy / class-1 F1 | 0.779 / 0 |
| Generating-label-rule baseline accuracy / class-1 F1 | 1.0 / 1.0 |

The label-rule baseline is perfect **by construction** because it is the source of the labels, not an independent model or real-world validation. The tree approximately learns that rule; its high held-out score says nothing about genuine household waste, occupancy, energy savings, or performance on different sensors. `predict_proba` is a leaf-frequency score and is **not calibrated real-world confidence**. No real-device measured outcomes were used for evaluation.

The trainer writes ignored `ml/models/decision-tree.joblib`, `metadata.json`, `decision-tree.dot` (Graphviz-compatible tree visualization), and `decision-tree.txt` (readable tree). Metadata includes source, schema, package version, feature order, row counts, support, baselines, confusion matrix, feature importances, tree depth/leaves and artifact SHA256. The model has depth **6** and **17 leaves**. Top importance values in this run are lamp type 0.3343, ON state 0.2238, light 0.2051 and temperature 0.1788; motion importance is 0. These importances describe this trained tree on the generated distribution, not causality. Joblib can execute code when loading, so only locally generated trusted artifacts should be placed in `ml/models/`; the backend checks version, schema and checksum before loading once at startup. A fresh checkout needs local generation/training and backend restart; otherwise AI status is `unavailable` and there is no rule-based fallback.

## Inference and user decision flow

`GET /api/ai/model` reports availability and actual metadata; `GET /api/ai/recommendations` returns one assessment for each of six devices, with an explicit `skipped` reason when unavailable, disconnected, stale or sensor-invalid. A predicted class-1 device is recommended only if its confirmed telemetry state is ON. The response includes its uncalibrated score, current observations, Indonesian explanation, proposed OFF state, and any automation/pending-command action block. No recommendation is issued from old or invalid samples. `GET /api/ai/history?limit=30` returns bounded local outcomes and persistence status.

Potential savings are hypothetical **if the device remains OFF for one hour**: rated W, W/1000 kWh, and `(W/1000) × configured simulation tariff`. They are neither meter readings nor already-achieved savings. The default tariff is Rp1,500/kWh, not an official PLN tariff.

`POST /api/ai/recommendations/{device_id}/apply` re-runs the assessment, requires a current actionable recommendation, switches that device to manual mode, and publishes the existing MQTT OFF command. HTTP 202 means **published**, not executed. The UI polls `GET /api/commands/{command_id}` and reports success only for a matching positive ESP32 acknowledgment for that device and OFF state. The backend also records matching `confirmed`/`rejected` outcomes, a 15-second `timeout`, or `unknown_after_restart` for outstanding publications. It blocks duplicate pending advice and refuses to act while that device's automation is enabled in automatic mode. `POST /api/ai/recommendations/{device_id}/dismiss` records a dismissal until that device becomes OFF or its next prediction is normal. Decisions and dismissals are atomically stored in ignored `data/runtime/recommendation-history.json`, capped at 500 decisions. Actions never modify firmware, TLS, MQTT topics, ACL, or the energy ledger's accounting rules.

The AI Advisor page polls these APIs every five seconds, combines them with the existing live-room connectivity/freshness state, and hides recommendations when the API/MQTT path is offline. It shows actual model metrics and explicit synthetic-data, uncalibrated-score, and hypothetical-savings notices.
