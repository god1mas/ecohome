# EcoHome v2 Phase 2.02 — sensor override foundation

Date: 2026-12-08 (Asia/Jakarta). Branch: `develop/v2.0`. This phase extends the original six appliance controls without changing GPIOs, TLS verification, or the v1 device command topics.

## Implemented

ESP32 firmware now boots in Live Mode, carries bounded per-room overrides for temperature, humidity, lux and motion, handles exact `ecohome/v2/sensor-control` requests, checks UUID/range/room/mode, replays the last 12 duplicate command acknowledgments without reapplying, and emits v2 telemetry with both raw and effective readings plus per-field sources. Returning to Live Mode clears all overrides; reboot also clears them. The backend validates v2 metadata, correlates ESP32 sensor acks with locally published UUIDs, exposes `/api/simulation/state` and `/api/simulation/commands`, and refuses override publication without fresh v2 telemetry, MQTT connection and a confirmed sensor-ack subscription. The React telemetry validator accepts v1 and v2 safely. Exactly four new ACL rows are documented, not applied to EMQX by this repository.

## Verification

| Check | Evidence | Result |
| --- | --- | --- |
| Backend regression and fixtures | `backend/.venv/Scripts/python.exe -m pytest -q backend/tests`: **31 passed**, one existing TestClient deprecation warning. Six new cases cover v2 metadata, range/shape validation, readiness guards, publish payload and ack correlation. | **PASS (fixtures)** |
| Frontend | `npm.cmd --prefix frontend run typecheck`, `lint`, `build`: exit 0. Existing non-failing large-chunk advisory remains. | **PASS** |
| Firmware/circuit static | `python scripts/verify-firmware.py`: exact circuit and GPIO map, library/power contract, v2 source markers; no local Arduino toolchain installed. | **PASS (static)** |
| MQTT/TLS static | `python scripts/verify-mqtt.py`: 24 exact ACL rows and unchanged CA/TLS source checks. | **PASS (static)** |
| Dependencies | `backend/.venv/Scripts/python.exe -m pip check`: no broken requirements. No new dependency installed. | **PASS** |
| Wokwi compilation and real override acks | Requires replacing `sketch.ino` in the private Wokwi project. Static validation does not prove Arduino compilation or sensor interaction. | **PENDING MANUAL VERIFICATION** |
| Broker authorization | Requires adding four new rows in EMQX and rerunning the authenticated ACL matrix. CSV changes alone do not change broker policy. | **PENDING MANUAL VERIFICATION** |
| Live backend v2 telemetry | Requires firmware upload, broker ACL and three fresh v2 rooms. Existing v1 telemetry cannot confirm v2 mode. | **PENDING MANUAL VERIFICATION** |

Exact private Wokwi and ACL steps are in [firmware instructions](../../firmware/README.md) and [MQTT contract](../architecture/mqtt.md). Do not put `firmware/secrets.h` or backend password files in Git or a public Wokwi project. The browser project URL was reachable, but that does not establish compilation or edit access. Phase 2.03 can be developed against fixture-verified interfaces while these external steps remain pending; no live outcome is claimed.
