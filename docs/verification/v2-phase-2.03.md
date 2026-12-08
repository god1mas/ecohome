# EcoHome v2 Phase 2.03 — virtual clock and sensor controls

Date: 2026-12-08 (Asia/Jakarta). The backend now owns the Jakarta virtual clock and persists it in ignored JSON; the Indonesian Settings page exposes mode, speed, play/pause/reset, date/time seek, and independent per-room sensor controls. The shared header displays the same clock. Mode and effective sensor values are never changed optimistically: UI controls use MQTT command IDs and matching ESP32 sensor acks, while confirmed mode and values come from later fresh telemetry. Old v1 firmware leaves v2 controls unavailable.

| Check | Evidence | Result |
| --- | --- | --- |
| Clock arithmetic/restart fixture | Three deterministic tests cover 60× midnight rollover, pause, speed, seek, >2.5 s unknown gap, backend restart loading paused, and API refusal without fresh ESP32-confirmed Simulation Mode. | **PASS (fixtures)** |
| Backend regression | `backend/.venv/Scripts/python.exe -m pytest -q backend/tests`: **34 passed**, one existing TestClient deprecation warning. | **PASS (fixtures)** |
| Frontend | `npm.cmd --prefix frontend run typecheck`, `lint`, and `build` exited 0 after adding shared clock and per-room controls. A lint issue in the first draft was fixed and lint rerun successfully. Existing non-failing large-chunk build advisory remains. | **PASS** |
| Live Wokwi mode/override | Private firmware upload and four broker ACL entries are not yet confirmed; no real v2 command or visual sensor change is claimed. | **PENDING MANUAL VERIFICATION** |
| Browser responsive/interaction | Not yet run for the new Settings controls. | **PENDING** |

See [clock contract](../architecture/clock.md) and [sensor/MQTT contract](../architecture/mqtt.md). Accelerated time, time jumps, and mode changes must not become fictitious energy; separate virtual accounting is part of Phase 2.07 and is not yet implemented.
