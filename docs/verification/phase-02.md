# Phase 02 verification — Wokwi and ESP32 firmware

Date: **2026-12-02 (Asia/Jakarta)**. Workspace: `C:\Project\ecohome`.

**Phase status: STATIC PASS; RUNTIME PENDING MANUAL VERIFICATION.** The requested circuit, firmware, contract, instructions, and local static checks are complete. Wokwi browser compilation and interactive acceptance checks were not observed in this session, so Phase 02's runtime acceptance criteria remain unverified. Stop here; Phase 03 is not implemented.

## Scope and files

- `firmware/diagram.json`: one ESP32 DevKit V1, three DHT22, three PIR, three photoresistor modules, six color-coded appliance LEDs, six 220 Ω resistors, three room labels, and Serial Monitor wiring.
- `firmware/sketch.ino`: DHTesp and ArduinoJson, ADC1 lux conversion, three-room five-second Serial telemetry, all LEDs initially off, local serial commands, and bounded Wokwi-GUEST channel 6 WiFi retries. No MQTT client or broker connection.
- `firmware/libraries.txt`: pinned DHT sensor library for ESPx 1.19 and ArduinoJson 7.4.3.
- `firmware/README.md`: exact browser import steps, mappings, commands, expected output, and manual checklist.
- `docs/architecture/telemetry.md`: version 1 per-room JSON contract, IDs, nominal powers, null policy, and illustrative examples.
- `scripts/verify-firmware.py`: dependency-free static verification.
- Root `README.md` and `AGENTS.md`: current phase boundary and links.

## Official source review

| Claim checked | Primary source | Result |
| --- | --- | --- |
| Circuit file shape and supported part type IDs | [Wokwi diagram format](https://docs.wokwi.com/diagram-format) | PASS source review |
| DevKit V1 `RX2`/`TX2` = GPIO16/17, `Dxx` pins, `3V3` = 3.3 V, `GND.1`/`.2` = ground, UART0 pins | [Wokwi board definition](https://github.com/wokwi/wokwi-boards/blob/main/boards/esp32-devkit-v1/board.json) | PASS source review |
| DHT22 `VCC`, `SDA`, `GND`; recommended ESPx DHT library | [Wokwi DHT22 reference](https://docs.wokwi.com/parts/wokwi-dht22), [DHTesp library properties](https://github.com/beegee-tokyo/DHTesp/blob/master/library.properties) | PASS source review |
| PIR `VCC`, `OUT`, `GND` and motion trigger behavior | [Wokwi PIR reference](https://docs.wokwi.com/parts/wokwi-pir-motion-sensor) | PASS source review |
| Photoresistor `VCC`, `GND`, `AO`; 10 kΩ divider, `rl10=50`, `gamma=0.7` | [Wokwi photoresistor reference](https://docs.wokwi.com/parts/wokwi-photoresistor-sensor) | PASS source review |
| LED `A`/`C` and resistor `1`/`2`, resistor value attribute | [Wokwi LED](https://docs.wokwi.com/parts/wokwi-led), [Wokwi resistor](https://docs.wokwi.com/parts/wokwi-resistor) | PASS source review |
| GPIO32/33/34 are ADC1 channels 4/5/6 | [Espressif ADC reference](https://docs.espressif.com/projects/esp-idf/en/v4.4/esp32/api-reference/peripherals/adc.html) | PASS source review |
| Wokwi-GUEST is open on channel 6 | [Wokwi ESP32 WiFi guide](https://docs.wokwi.com/guides/esp32-wifi) | PASS source review |
| `libraries.txt` name/version syntax and ArduinoJson v7 API | [Wokwi library guide](https://docs.wokwi.com/guides/libraries), [ArduinoJson v7](https://arduinojson.org/v7/api/jsondocument/) | PASS source review |

Official source review verifies documented names and model characteristics, not actual execution of this project in Wokwi.

## Executed checks

| Check | Method | Result |
| --- | --- | --- |
| Valid `diagram.json`, unique part IDs, requested part counts | `python scripts/verify-firmware.py` | **PASS**; 25 parts: requested 22 electrical parts plus 3 text labels |
| Pin names, power/ground, LED resistor chains and complete connections | Same script with documented Wokwi pin whitelist and expected connection set | **PASS**; exactly 47 valid, distinct connections; all nine sensors powered and grounded; each LED has its own resistor |
| GPIO conflicts and ADC choice | Same script checks all 15 assigned GPIOs | **PASS**; 15 unique; LDRs use GPIO32/33/34 ADC1 |
| Firmware ↔ diagram GPIO mapping and rated powers | Same script parses room/device tables and checks each circuit connection | **PASS**; all three room IDs and six device IDs/powers match |
| Required firmware/static markers | Same script checks DHTesp/ArduinoJson, WiFi channel, ADC setup, five-second interval, null handling | **PASS** source check; does not establish compilation/runtime |
| Strict example JSON and nominal IDs/powers | Same script parses both fenced examples with nonfinite values rejected | **PASS**; normal and null examples valid |
| Lux equation sanity | Same script inverts ideal divider at 100 and 500 lux with 12-bit rounding | **PASS**; estimates within 2% of input under ideal model; not a simulator calibration test |
| Frontend regression | `npm.cmd run typecheck`, `npm.cmd run build`, `npm.cmd run lint` in `frontend/` | **PASS**; all exit 0; production build completed |
| Backend dependency/test regression | `.\.venv\Scripts\python.exe -m pip check`, then `-m pytest` in `backend/` | **PASS**; no broken requirements; 6 passed, 1 pre-existing Starlette/HTTPX deprecation warning |
| Live backend health | Uvicorn `--host localhost --port 8000`, urllib GET `/api/health` | **PASS**; HTTP 200; `{"status":"ok","service":"ecohome-api","version":"0.1.0","mqtt":"disabled"}`; server stopped afterward |
| Git status | `git -c safe.directory=C:/Project/ecohome status --short --branch` | **PASS** inspection; main remains uncommitted, no remote or unrelated file changes |
| Project storage and remaining disk | `python scripts/measure-storage.py` | **PASS** budget; snapshot below |

## Browser acceptance still required

| Acceptance item | Status |
| --- | --- |
| Wokwi compiles and starts sketch with pinned libraries | **PENDING MANUAL VERIFICATION** |
| Three DHT22, three PIR and three LDR controls produce corresponding room changes | **PENDING MANUAL VERIFICATION** |
| Six LEDs initially OFF and each responds to its own serial command | **PENDING MANUAL VERIFICATION** |
| Wokwi-GUEST connects on channel 6; sensor reads continue through WiFi outage/reconnect | **PENDING MANUAL VERIFICATION** |
| Three actual JSON telemetry lines every five seconds for multiple cycles, with null handling | **PENDING MANUAL VERIFICATION** |

This session offered no interactive browser control for Wokwi. The current [new ESP32 browser project](https://wokwi.com/projects/new/esp32) page was inspected as web content, but the sketch was **not uploaded, compiled, or run there**. The starter currently displays a DevKitC V4; replacing its diagram with this project's file selects the required DevKit V1. No Arduino IDE, PlatformIO, CLI compiler, Docker image, or local toolchain was installed, in line with the task constraints. The exact import, command, and interaction steps are in [firmware/README.md](../../firmware/README.md). Please perform that checklist in a browser and append the observed outcomes here; until then, runtime acceptance is not a PASS.

## Storage snapshot

At the post-implementation measurement, before this report was added:

- Logical file bytes: **561,822,802** (~0.562 GB).
- Cluster-rounded file estimate: **643,506,176** bytes (~0.644 GB).
- Budget: **1,500,000,000** bytes; headroom approximately **856 MB** against the conservative estimate.
- Remaining C: disk space: **14,645,534,720** bytes (~14.65 GB).

The measurement includes dependencies, build output, Git, source and existing caches; directory/MFT metadata is excluded by the storage script. Disk free space can change independently of this project.

## Limits and handoff

No static or Phase 01 regression failures remain. The only acceptance blocker is unobserved Wokwi browser execution. Rated appliance wattages are declared values, not measured electrical consumption. Light readings use an approximate voltage-divider calculation; real ESP32 ADC nonlinearity and saturation limit accuracy. Phase 03 MQTT and backend ingestion are intentionally absent.
