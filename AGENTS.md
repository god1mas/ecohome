# EcoHome persistent project requirements

- Academic AI-powered Smart Home and Energy Management System. Overall MVP planning timebox: 120 minutes.
- Windows 11 and PowerShell. Reuse existing Node.js, npm, Python, and Git. Prefer `npm.cmd` when PowerShell blocks `npm.ps1`; invoke virtual environment Python directly without activation.
- Scope remains exactly three rooms and six virtual electronic devices with IDs and powers in `docs/architecture/telemetry.md`.
- Architecture: Wokwi ESP32 <-> existing EMQX MQTT broker <-> local FastAPI <-> React. Telemetry travels toward React; acknowledged commands travel back toward ESP32.
- Localhost only; Wokwi and the existing online MQTT broker are the only intended runtime exceptions. Dependency downloads are setup operations.
- No database, web-app authentication, Docker, cloud deployment, local LLM, global installations, or unnecessary UI packages. The existing EMQX deployment uses separate MQTT account authentication.
- Local CSV/JSON persistence and model files only. Do not commit runtime data, credentials, dependencies, virtual environments, or builds.
- Total workspace budget: at most 1,500,000,000 bytes (1.5 decimal GB), including dependencies, caches, Git, and build artifacts. Original disk planning allowance: approximately 10 GB. Measure actual free space before large additions.
- Do not modify unrelated files. Before cleanup, resolve and verify the exact target stays inside this workspace.
- Keep dependencies minimal. Preserve frontend/package-lock.json and backend/requirements-lock.txt. Prefer Python binary wheels and `--no-cache-dir` to avoid build toolchains and duplicate downloads.
- No browser testing frameworks in Phase 01.
- Bind servers to localhost only: frontend 5173, backend 8000. No wildcard CORS or network bind addresses.

## Phase boundary

Phases 01–05 were explicitly requested. Phase 03 implemented status/rooms endpoints, WebSocket telemetry, command acknowledgments, and one bounded latest-telemetry JSON snapshot. Phase 04 implements the Indonesian React dashboard, six device controls, fresh-only metrics, and in-memory session charts. Phase 05 adds estimated energy, bounded local CSV/JSON history, a simulation tariff, and opt-in rule automation. Browser-based Wokwi works in Chrome Incognito; the reason ordinary browsing failed is unknown. Synthetic data, ML training/inference, and AI Advisor behavior remain later phases requiring explicit requests. Stop after Phase 05; never advance automatically.

## Structure

- `frontend/`: React, Vite, TypeScript, Tailwind CSS, Lucide React, Recharts. Backend URL uses `VITE_API_BASE_URL` with a localhost default. API and WebSocket data are validated; HTTP polling is a fallback. Treat a room as live only when backend and MQTT are connected and its receipt timestamp is at most 15 seconds old. Recalculate freshness each second; disable controls on stale or disconnected data. HTTP 202 is publication, not execution; show success only after a matching positive acknowledgment. Energy values are estimates from backend-confirmed state intervals, and the tariff is a simulation value rather than an official rate.
- `backend/app/api/`: routes; `schemas/`: contracts; `core/`: configuration; `mqtt/`: TLS broker bridge; `services/`: bounded state, latest-telemetry snapshot, conservative energy ledger, opt-in automation and WebSocket events; `ml/`: future inference. Automation must remain disabled by default, operate only on fresh validated telemetry while MQTT is connected, use hysteresis/cooldown/pending acknowledgments, and switch a manually commanded device to manual mode. Never count duplicate, transition, offline, or restart-gap intervals as known energy.
- `firmware/`: Wokwi DevKit V1 diagram, sketch, libraries and browser instructions; `data/runtime/`: ignored bounded CSV/JSON runtime data; `data/synthetic/`: future data; `ml/models/`, `ml/training/`: future model artifacts and training code.
- `scripts/`: local helpers; `docs/verification/`: evidence and limitations.
- MQTT starts only when a nonempty backend password is in ignored `backend/.env.local` or `ECOHOME_MQTT_PASSWORD`. Health reports API and broker status separately. No password or secret file in Git or shared Wokwi projects. Rotate prototype MQTT passwords before use outside the academic demo and choose values distinct from public account names. TLS hostname verification and `certs/emqx-ca.crt` are required. Broker topic rules must be applied in EMQX whitelist mode or with an All Users deny fallback; local topic checks alone do not enforce broker permissions.

## Verification

For Phase 05, run frontend typecheck/build/lint, backend tests and dependency check, local API health, and storage audit. Verify energy formula, all-six power, cost, duplicates, transitions, offline/restart gaps, CSV/JSON recovery, automation rules/cooldown/manual override/staleness, actual Wokwi acknowledgments and dashboard updates. Use the installed browser when possible; do not add a browser-testing framework. Record mocked tests separately from live evidence in `docs/verification/phase-05.md`. Before staging, audit every eligible source file for secret files, nonblank password assignments, private keys, and tokens without printing values; public account-name references may remain. Never mark unexecuted checks PASS. Stop after Phase 05.
