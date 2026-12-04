# EcoHome persistent project requirements

- Academic AI-powered Smart Home and Energy Management System. Overall MVP planning timebox: 120 minutes.
- Windows 11 and PowerShell. Reuse existing Node.js, npm, Python, and Git. Prefer `npm.cmd` when PowerShell blocks `npm.ps1`; invoke virtual environment Python directly without activation.
- Scope remains exactly three rooms and six virtual electronic devices with IDs and powers in `docs/architecture/telemetry.md`.
- Architecture: Wokwi ESP32 <-> existing EMQX MQTT broker <-> local FastAPI <-> React. Telemetry travels toward React; commands travel back toward ESP32. React integration is later.
- Localhost only; Wokwi and the existing online MQTT broker are the only intended runtime exceptions. Dependency downloads are setup operations.
- No database, web-app authentication, Docker, cloud deployment, local LLM, global installations, or unnecessary UI packages. The existing EMQX deployment uses separate MQTT account authentication.
- Local CSV/JSON persistence and model files only. Do not commit runtime data, credentials, dependencies, virtual environments, or builds.
- Total workspace budget: at most 1,500,000,000 bytes (1.5 decimal GB), including dependencies, caches, Git, and build artifacts. Original disk planning allowance: approximately 10 GB. Measure actual free space before large additions.
- Do not modify unrelated files. Before cleanup, resolve and verify the exact target stays inside this workspace.
- Keep dependencies minimal. Preserve frontend/package-lock.json and backend/requirements-lock.txt. Prefer Python binary wheels and `--no-cache-dir` to avoid build toolchains and duplicate downloads.
- No browser testing frameworks in Phase 01.
- Bind servers to localhost only: frontend 5173, backend 8000. No wildcard CORS or network bind addresses.

## Phase boundary

Phases 01, 02, and 03 were explicitly requested. Phase 03 integration debugging also authorizes status/rooms endpoints, WebSocket telemetry updates, and one bounded latest-telemetry JSON snapshot so broker reception can be verified. Browser-based Wokwi works in Chrome Incognito in the confirmed manual run; the reason ordinary browsing failed is unknown. Historical CSV/JSON persistence, synthetic data, ML training/inference, and dashboard behavior are Phase 04 or later and require a later explicit request. Stop after Phase 03; never advance automatically.

## Structure

- `frontend/`: React, Vite, TypeScript, Tailwind CSS, Lucide React, Recharts. Backend URL uses `VITE_API_BASE_URL` with a localhost default.
- `backend/app/api/`: routes; `schemas/`: contracts; `core/`: configuration; `mqtt/`: TLS broker bridge; `services/`: bounded state, latest-telemetry snapshot and WebSocket events; `ml/`: future inference.
- `firmware/`: Wokwi DevKit V1 diagram, sketch, libraries and browser instructions; `data/runtime/`: ignored latest-telemetry snapshot; `data/synthetic/`: future data; `ml/models/`, `ml/training/`: future model artifacts and training code.
- `scripts/`: local helpers; `docs/verification/`: evidence and limitations.
- MQTT starts only when a nonempty backend password is in ignored `backend/.env.local` or `ECOHOME_MQTT_PASSWORD`. Health reports API and broker status separately. No password or secret file in Git or shared Wokwi projects. Rotate prototype MQTT passwords before use outside the academic demo and choose values distinct from public account names. TLS hostname verification and `certs/emqx-ca.crt` are required. Broker topic rules must be applied in EMQX whitelist mode or with an All Users deny fallback; local topic checks alone do not enforce broker permissions.

## Verification

For Phase 03, run `python scripts/verify-firmware.py`, `python scripts/verify-mqtt.py`, and the authenticated ACL matrix when local credentials are available; repeat frontend typecheck/build/lint and backend dependency/health/pytest checks; inspect Git and storage. Record direct observations separately from user-confirmed manual evidence in `docs/verification/phase-03.md`. Before staging, audit every eligible source file for secret files, nonblank password assignments, private keys, and tokens without printing values; public account-name references may remain. Never mark unexecuted checks PASS. Stop at the requested phase boundary.
