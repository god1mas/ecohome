# Phase 05 energy and automation contract

All values are **estimates for six virtual loads**, never electrical measurements. Rated watts and exact IDs come from [telemetry.md](telemetry.md): 12 + 750 + 12 + 500 + 10 + 45 = **1,329 W**. The backend accepts only validated ESP32 telemetry and assigns UTC receipt timestamps. The energy ledger uses those timestamps and confirmed GPIO `is_on` states, not command-publication intent.

## Accounting

Because firmware emits one message for each of three rooms per cycle, a consecutive same-room sample must advance the global sequence by **exactly three**. A detected MQTT disconnect also breaks continuity, even when the receipt gap is shorter than 15 seconds.

For consecutive samples from the same room, the backend counts an ON interval only when both endpoint states agree, sequence and uptime advance, and the receipt gap is positive and at most 15 seconds. It adds `rated_power_w × seconds / 3,600,000` kWh. State transitions, sequence resets, duplicates, missing samples, offline gaps, and the first interval after a backend restart do not accrue energy. The transition instant inside a five-second interval is unknown, so excluding that interval is conservative. Unknown device-seconds and interval counts are lifetime diagnostics since the ledger started; they are not energy. The backend splits known intervals at hour boundaries in **Asia/Jakarta (WIB)** and keeps 14 calendar days of hourly aggregates. No empty hourly bars are generated. A 750 W virtual AC active for 3,600 known seconds gives 0.75 kWh.

Current power sums devices in rooms whose latest telemetry is fresh (at most 15 seconds old) while backend MQTT is connected. `power_coverage` identifies complete, partial, or no room coverage. Historical energy and cost remain estimates when the simulator is offline. Cost uses a user-configurable **simulation tariff**, default **Rp1,500/kWh**, and is not an official PLN tariff.

`data/runtime/` is ignored by Git. `energy-hourly.csv` stores at most 14 days × 24 hours × six devices; `device-usage.csv` keeps the newest 2,000 observed state changes; `activity.json` keeps 500 events; `energy-meta.json` keeps unknown counters and last receipt stamps; `energy-settings.json` holds the tariff; `automation.json` holds rules and modes. JSON/CSV writes use a temporary file, flush, fsync, and atomic replacement. On restart, stored hourly totals and tariff return, while a possible cross-restart interval is unknown. An unreadable file marks persistence error rather than inventing data. Runtime data is not a transaction database: a crash between separate file replacements can omit the latest interval, so estimates should not be used for billing.

## Local HTTP API

All routes are under `http://localhost:8000/api`. Request and response bodies are JSON; invalid settings return HTTP 422.

| Method and path | Response / purpose |
| --- | --- |
| `GET /energy/summary` | `estimated`, `timezone`, `date`, `current_power_w` (nullable), `power_coverage`, `fresh_rooms`, `today_kwh`, `today_cost_rp`, `tariff_rp_per_kwh`, unknown interval diagnostics, restart diagnostics, persistence status. |
| `GET /energy/history?period=hourly&limit=24` | `period` (`hourly` or `daily`), `timezone`, `estimated`, `points[]` with `bucket_start`, `energy_kwh`, `cost_rp`. Only buckets with accounted energy. Limit 1–336. |
| `GET /energy/breakdown` | Exactly six `devices[]` and three `rooms[]` with current power (nullable), today's kWh/cost; devices also include rated watts, confirmed state, and counted operating seconds. |
| `GET /energy/settings` | `schema_version:1`, `tariff_rp_per_kwh`, `is_simulation_tariff:true`. |
| `PUT /energy/settings` | Body `{"tariff_rp_per_kwh":1500}`. Range 0–1,000,000. |
| `GET /automation` | `schema_version`, `enabled`, exact six-device `modes`, `rules`, `pending_devices`, persistence status. |
| `PUT /automation` | Full configuration with `schema_version:1`, `enabled`, six-device `modes`, and all `rules`. |
| `PUT /automation/devices/{device_id}` | Body `{"mode":"manual"}` or `{"mode":"automatic"}`. |
| `GET /activity?limit=30` | Newest `events[]`: `id`, `at_utc`, `kind`, `message`, nullable `device_id` and `command_id`. Limit 1–100. |

## Automation

Automation is **disabled by default**, and every device starts in manual mode. When globally enabled and a device is set to automatic, fresh telemetry can publish an existing Phase 03 command through the same TLS MQTT bridge. Default rules:

- Motion true and lux <200: lamp ON; lux >400: lamp OFF.
- Motion true and temperature ≥30°C: AC/fan ON; temperature ≤26°C: AC/fan OFF.
- No motion alone never turns a device OFF. Null sensor values cannot trigger their corresponding rule.

Hysteresis is enforced when saving settings (OFF threshold above ON for lux; cooling OFF below ON). A minimum five-second configurable cooldown, default 30 seconds, prevents repeated commands. One pending command per device is tracked for up to 15 seconds, with publication, acknowledgment, rejection, and timeout logged. HTTP 202 means published; only a matching ESP32 acknowledgment confirms execution. Manual POST `/api/commands` switches that device to manual mode. Automation suspends when MQTT is disconnected or the sample is stale. Modes and rules persist locally; in-flight commands do not survive process restart.
