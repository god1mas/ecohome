# Phase 06 verification — local ML and AI Advisor

Date: **2026-12-04 (Asia/Jakarta)**. Workspace: `C:\Project\ecohome`. Phase 06 implements local, advisory Decision Tree inference on the existing six devices. No Phase 07 work, external AI service, database, or autonomous AI command was added.

## Automated and local checks

| Check | Observed evidence | Result |
| --- | --- | --- |
| Dataset | `generate.py` created exactly **10,000** `source=synthetic` rows in 2,500 scenarios, with class distribution **7,873 / 2,127** for labels 0 / 1. Re-running it gave an identical CSV SHA256. Test independently checks deterministic rows and label schema. | **PASS** |
| Split and trained model | `train.py` used 2,000 training scenarios / 8,000 rows and 500 held-out scenarios / 2,000 rows. Its checks found no scenario ID or exact feature-tuple overlap. Tree depth **6**, leaves **17**. Local Joblib artifact checksum matches metadata; text and DOT tree exports exist. | **PASS (synthetic data)** |
| Held-out metrics | Accuracy **0.9965**; class-1 precision **0.993197**, recall **0.990950**, F1 **0.992072**; support 0/1 **1,558 / 442**; confusion matrix `[[1555,3],[4,438]]`. Majority baseline accuracy **0.779**, class-1 F1 **0**. Generating-label-rule baseline accuracy/F1 **1.0/1.0 by construction**. These are **not real-world predictive metrics**. | **PASS (computed synthetic evaluation)** |
| Direct model probes | The actual saved model predicted `[1,0,1,1,0]` for known lamp ON-bright, lamp OFF-bright, AC ON-cold, fan ON-cool/dry, and AC ON-hot cases. No rule fallback was used. | **PASS (local scenarios)** |
| Service/API fixtures | Tests cover checksum/schema incompatibility, unavailable model, six assessments, one-hour savings (12 W → 0.012 kWh → Rp18 at Rp1,500/kWh), automation conflict, duplicate pending apply, matching ack, dismissal/history recovery, invalid sensor, stale room and MQTT disconnect. Test-only stub is explicit; production model is never replaced by it. | **PASS (fixtures/mocks)** |
| Backend regression | `backend/.venv/Scripts/python.exe -m pytest -q backend/tests`: **25 passed**, one existing Starlette TestClient deprecation warning. An intermittent WebSocket TestClient close cancellation appeared twice during development; the app now handles normal cancellation and the affected test passed in five successive runs. `-m pip check`: no broken requirements. | **PASS** |
| Frontend | `npm.cmd --prefix frontend run typecheck`, `build`, `lint` all exited 0. Vite retains a non-failing >500 kB chunk advisory. | **PASS** |
| Existing IoT paths | `python scripts/verify-firmware.py` and `python scripts/verify-mqtt.py` exited 0. MQTT/TLS/ACL/firmware source was not changed. Live `/api/health` returned 200 with `mqtt=connected`; OpenAPI listed all five AI paths. | **PASS** |
| Browser layout | Installed Chrome DevTools, no added package. At 360 / 768 / 1440 CSS px, document widths were **360 / 753 / 1425 px**, with no horizontal overflow. The AI page showed model metrics, history, disclaimers and correct feature-importance bars; normal-run browser probe captured **zero console errors**. | **PASS** |
| Source safety | Secret scanner inspected **93 Git-eligible files** and found **zero** credential findings. `git check-ignore` confirmed local MQTT password files, generated CSV/model, runtime history, and build output are ignored. `git diff --check` exited 0. | **PASS** |
| Storage | `python scripts/measure-storage.py`: **652,193,792** conservative cluster-rounded file bytes versus **1,500,000,000** budget; **10,508,390,400** bytes disk free at the recorded audit. This excludes directory/MFT metadata. | **PASS** |

## Direct live Wokwi and browser evidence

| Check | Observed result | Result |
| --- | --- | --- |
| Connected path | During the live run, MQTT was connected, all four backend subscriptions were confirmed, and `/api/status` showed three fresh rooms. Wokwi continued publishing validated room telemetry. Fresh-room count sometimes fell below three later, and the UI showed its stale-room state rather than treating old samples as live. | **PASS** |
| Actual model recommendation | With actual living-room light at about **499.6 lux**, the lamp was manually turned ON and positively acknowledged. Fresh ON telemetry led the saved Decision Tree to mark it as potential waste, with score **1.0 (uncalibrated)** and hypothetical **12 W / 0.012 kWh / Rp18** one-hour savings. | **PASS** |
| Apply and acknowledgment | Direct API apply returned HTTP **202** for command `46200a91-2ccf-4fd8-9cd8-6c45ea6e2685`; its matching ESP32 acknowledgment reported `ok=true,is_on=false`, and later fresh telemetry showed the lamp OFF. A separate installed-Chrome browser click on **Terapkan: matikan** showed the matching success feedback, backend history `confirmed` for command `a3dd27d5-cb29-49b5-bd00-9618556f0b1d`, and fresh OFF telemetry. Lamp was left OFF. | **PASS** |
| Dismissal and persistence | Direct dismissal returned HTTP **200**; the current recommendation disappeared and ignored local history reported `dismissed`, `confirmed` entries with persistence `ok`. | **PASS** |

The browser action probe saw one HTTP **404 resource log** while polling the command-ack endpoint before the acknowledgment existed. This is the documented API pending state, not a JavaScript exception; the matching positive ack and success feedback followed. The physical lamp LED was **not visually inspected in this Phase 06 run**. Phase 04 separately recorded user-confirmed lamp LED ON/OFF; visual confirmation of this specific AI command remains **PENDING MANUAL VERIFICATION**.

## Manual reproduction

1. From the project root, run `.\backend\.venv\Scripts\python.exe ml/training/generate.py` and `.\backend\.venv\Scripts\python.exe ml/training/train.py`. Restart the local backend so it loads the generated model once. Check `/api/ai/model` for `status=available`; compare the metrics to [machine-learning.md](../architecture/machine-learning.md). Generated CSV, model and metadata are intentionally ignored by Git, so a fresh clone starts unavailable until this step.
2. Start the private Wokwi simulation in **Chrome Incognito** with its unshared `secrets.h`, the backend on `localhost:8000`, and Vite on `localhost:5173`. Check `/api/status` for MQTT connected, four subscriptions, and three fresh rooms. Chrome Incognito is the working Wokwi WiFi workaround; the ordinary-browser failure's root cause remains unknown.
3. Set living-room light above about 470 lux, leave rule automation for its lamp disabled/manual, and turn that lamp ON through **Perangkat**. Wait for a positive ack and fresh ON telemetry. Open **AI Advisor** and verify the lamp card cites actual light, model score, and hypothetical one-hour savings. Click **Terapkan: matikan**, wait for positive matching ack and fresh OFF telemetry, then visually inspect the Wokwi lamp LED. The corresponding history entry should be `confirmed`.
4. Turn the lamp ON again under the same bright condition, click **Tutup saran**, check the card disappears and history records `dismissed`. Turn it OFF and wait for telemetry before testing another recommendation. Pause Wokwi for >15 seconds and confirm the room becomes stale and the AI action is unavailable; resume to see fresh analysis. Disconnecting MQTT should suspend all recommendations.

The user previously chose to keep the existing academic-prototype MQTT passwords. **Rotation remains a pending security task before use outside this demo.** The secret audit found no credentials in Git-eligible files. Broker-side ACL enforcement was verified in earlier phases and was not changed here; this phase did not repeat an authenticated ACL matrix probe.
