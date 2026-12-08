# EcoHome v2 local installation and start

EcoHome is an academic localhost application for Windows 11 PowerShell. It needs the existing private Wokwi ESP32 simulation and EMQX TLS broker for live data. No Docker, database, cloud deployment, browser-testing package, or global install is required. The normal application mode is **Simulation Mode**; the backend negotiates it after five MQTT subscriptions and fresh v2 telemetry for all three rooms.

1. From `C:\Project\ecohome`, reuse installed `frontend/node_modules` and `backend/.venv` if present. On a fresh checkout, follow the version and locked-dependency commands in [README.md](../README.md#windows-setup). Keep downloads and builds within the 1.5 GB workspace budget.
2. Keep the backend MQTT password only in ignored `backend/.env.local` and the ESP32 password only in ignored `firmware/secrets.h` and the **private** Wokwi project. Apply exact [MQTT ACL rows](architecture/mqtt-acl.csv) in EMQX with whitelist or deny fallback. Do not copy either secret into Git or a shared Wokwi project. Prototype password rotation remains pending before any use beyond the academic demo.
3. Use the private Wokwi project in Chrome Incognito; this is the observed working browser workaround. Start its simulation. From the project root, run:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
   ```

4. Open `http://localhost:5173`. Check `http://localhost:8000/api/status` for MQTT connected, 5/5 confirmed subscriptions and 3/3 fresh rooms. Check `http://localhost:8000/api/simulation/state` for `mode:simulation` and `confirmed:true`. A fresh clone must generate/train its local model using the commands in [README.md](../README.md) before AI advice is available. HTTP 202 only confirms publication; wait for a matching positive ESP32 ack.
5. When finished, stop only the launcher-owned processes:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop.ps1
   ```

The launcher refuses occupied ports 8000/5173 and binds both services to localhost. It does not adopt or stop unrelated processes. The [five-minute demo](demo-guide.md), [troubleshooting guide](troubleshooting.md), and [final QA](verification/v2-final-qa.md) record how to demonstrate and what remains unverified. Virtual energy is a conservative rated-power estimate; excluded intervals are not measured, and the tariff is a simulation setting rather than an official electricity rate.
