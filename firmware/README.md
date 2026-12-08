# EcoHome Wokwi firmware — v2 sensor controls

## V2 private Wokwi update and manual verification

Keep the existing DevKit V1 `diagram.json`, GPIO mapping, pinned `libraries.txt`, public `emqx_ca.h`, and private unshared `secrets.h`. In the **private** browser Wokwi project, replace only the `sketch.ino` tab with the current local `firmware/sketch.ino`; do not copy a local password into a shared project. Restart simulation, confirm compilation, and check Serial Monitor for `MQTT connected` followed by three `schema_version:2` room JSON objects every five seconds. Each must include `sensor_mode`, `raw_sensors`, and `sensor_sources`. At boot mode is `live`, all four sources per room are `raw`, and top-level readings equal raw readings. The circuit and pins are unchanged.

Before testing overrides, add the four new exact `ecohome/v2/` topic/action rows from [mqtt-acl.csv](../docs/architecture/mqtt-acl.csv) to EMQX Client Authorization. Keep the existing whitelist or All Users deny fallback and TLS settings. Restart the local backend so it subscribes to `ecohome/v2/sensor-acks`; `/api/status` should show **5/5** confirmed subscriptions. `GET /api/simulation/state` shows `mode:live, confirmed:true` only after all three fresh v2 samples arrive. Old firmware still supports v1 features but cannot confirm simulation mode.

Send `POST /api/simulation/commands` with `{"operation":"mode","mode":"simulation"}`. Poll `GET /api/simulation/commands/{command_id}` for a matching `sensor_ack` with `ok:true`, then wait for confirmed simulation mode; HTTP 202 alone is not confirmation. Set one override with `{"operation":"set","room_id":"living-room","sensor":"temperature_c","value":30}`. Verify ack and fresh telemetry where `raw_sensors.temperature_c` still reflects DHT22, top-level `temperature_c` is 30, and `sensor_sources.temperature_c` is `override`. Test humidity 0–100, lux 0–100000, and boolean motion independently in all rooms. Clear with `{"operation":"clear","room_id":"living-room","sensor":"temperature_c"}` and verify the actual raw reading returns. `{"operation":"mode","mode":"live"}` clears all overrides. Test invalid ranges and duplicate command IDs in the private simulator before claiming runtime PASS.

Firmware boots in Live Mode, drops overrides on restart, and continues raw sensor reads if WiFi/MQTT fails. Effective values and acknowledgments must come from ESP32, never from a frontend mock. See [MQTT contract](../docs/architecture/mqtt.md). Browser compilation, firmware upload, and broker ACL application require manual evidence.

This browser-only Wokwi project simulates three rooms, nine sensor components, and six virtual appliances. The LEDs show appliance state; their rated wattages are metadata rather than measured power. Firmware prints one JSON telemetry object per room every five seconds and publishes the same samples to EMQX over TLS when configured. It accepts exact device command topics and publishes acknowledgements.

## Parts and wiring

Exactly one Wokwi `wokwi-esp32-devkit-v1`, three `wokwi-dht22`, three `wokwi-pir-motion-sensor`, three `wokwi-photoresistor-sensor`, three yellow lamp LEDs, two blue AC LEDs, one green fan LED, and six 220 Ω resistors. The three `wokwi-text` items label the room groups.

| Room | DHT22 SDA | PIR OUT | LDR AO (ADC1) | Lamp LED | Other LED |
| --- | ---: | ---: | ---: | ---: | ---: |
| Living room | GPIO16 (`RX2` in diagram) | GPIO19 | GPIO32 | GPIO13 | AC GPIO25 |
| Bedroom | GPIO17 (`TX2` in diagram) | GPIO21 | GPIO33 | GPIO14 | AC GPIO26 |
| Kitchen | GPIO18 | GPIO22 | GPIO34 | GPIO23 | Fan GPIO27 |

All sensors use ESP32 `3V3` for VCC and common ground. DHT22 `SDA`, PIR `OUT`, and LDR `AO` connect to their mapped GPIO; the photoresistor `DO` and DHT22 `NC` remain unused. Each output GPIO drives one LED anode; its cathode passes through its own 220 Ω resistor to ground. Red wires carry 3.3 V, black ground, green DHT signals, purple PIR signals, orange LDR signals, and LED wires match their appliance color. No GPIO is shared by two signals. GPIO32/33/34 are ADC1 channels 4/5/6; GPIO34 is input-only, which is appropriate for the LDR.

## Import into Wokwi in a browser

1. Open [Wokwi's new ESP32 Arduino project](https://wokwi.com/projects/new/esp32) in a desktop browser. The current starter opens with a DevKitC V4; the next diagram paste replaces it with the required ESP32 DevKit V1. A Wokwi account is optional for trying the simulation; sign in if you want to save it to your Wokwi account.
2. In the Wokwi editor, select the `sketch.ino` tab. Replace its entire contents with the contents of this folder's `sketch.ino` file. Copy/paste from a local text editor; do not upload a compiled binary.
3. Select the `diagram.json` tab. Replace its entire contents with this folder's `diagram.json`. The circuit should show three labelled room groups and the ESP32. Wokwi reloads the diagram when you leave the editor or start simulation.
4. Open the `libraries.txt` tab. If it is absent, use **Library Manager** to add **DHT sensor library for ESPx**, **ArduinoJson**, and **PubSubClient** so Wokwi creates the file. Replace its contents with this folder's `libraries.txt`: `DHT sensor library for ESPx@1.19`, `ArduinoJson@7.4.3`, and `PubSubClient@2.8`, one per line. `WiFi.h` and `WiFiClientSecure.h` are part of the built-in ESP32 Arduino core.
5. Add editor tabs `emqx_ca.h` and `secrets.example.h` and copy the matching local files into them. The former contains only a public CA; the latter has an empty password. The sketch can compile without `secrets.h` and will continue Serial telemetry without MQTT.
6. To test authenticated MQTT, keep this Wokwi project **private and unshared**. Add a `secrets.h` tab copied from the ignored local file after filling its ESP32 password. Never add that tab to a project you share or publish. A safe shared version contains only the empty `secrets.example.h` and must omit `secrets.h`.
7. Click **Start Simulation**. Watch the browser compile log and Serial Monitor at **115200 baud**. Note the printed `MQTT client ID: ecohome-esp32-01-...`; it changes on each boot and helps distinguish simulator sessions in EMQX. Wait at least five seconds for the first three telemetry lines. `wifi_connected` should become `true` when Wokwi-GUEST connects. With a password, wait for NTP time and the `MQTT connected` line. That line confirms a connection, but backend receipt and broker permissions still need the checks below.

The diagram file already wires ESP32 UART0 to Wokwi's Serial Monitor. If the browser hides the terminal, expand the Serial Monitor panel. If Wokwi changes its library catalogue, select the same library names in Library Manager and record the versions it resolves before editing the pinned entries.

## Serial LED commands

Enter one command per line in the Serial Monitor and send with a newline. Commands are case-insensitive; spelling of IDs must match exactly. Every accepted command emits a JSON `command_ack` with `ok: true`. Unknown commands emit `ok: false`.

```text
living-room-lamp on
living-room-lamp off
living-room-ac on
living-room-ac off
bedroom-lamp on
bedroom-lamp off
bedroom-ac on
bedroom-ac off
kitchen-lamp on
kitchen-lamp off
kitchen-fan on
kitchen-fan off
all on
all off
```

All six LEDs start OFF. `all on` and `all off` are quick wiring checks. State in each subsequent telemetry object must match the visible LED state. The nominal loads are living lamp 12 W, living AC 750 W, bedroom lamp 12 W, bedroom AC 500 W, kitchen lamp 10 W, kitchen fan 45 W.

## Expected telemetry

Three compact JSON lines arrive about every five seconds, ordered `living-room`, `bedroom`, `kitchen`. Each line has `schema_version`, `node_id`, `room_id`, `sequence`, `uptime_ms`, temperature, humidity, approximate lux, motion, WiFi status, and the two device states for that room. The exact schema, rated powers, and illustrative examples are in [telemetry.md](../docs/architecture/telemetry.md). Invalid readings appear as JSON `null`; there is no invented timestamp. WiFi attempts time out after 10 seconds and retry, while local readings continue. MQTT reconnect attempts are spaced by 15 seconds; Serial telemetry still runs if MQTT is unavailable, although a bounded TLS connection attempt can briefly delay a sample.

The MQTT host, topics, command JSON and broker permission table are in [mqtt.md](../docs/architecture/mqtt.md). Local serial commands are still useful without broker connectivity. To test a remote command, use the backend `POST /api/commands`, then check `GET /api/commands/{command_id}` and the matching LED. The ESP32 publishes MQTT telemetry at QoS 0 and subscribes to commands at QoS 1; it does not retain messages.

With the backend running, `GET http://localhost:8000/api/status` should report `mqtt.connection: connected`, five confirmed backend subscriptions, zero failed subscriptions, and `fresh_rooms: 3`. `GET /api/rooms` should show three fresh samples whose sequences and receipt times advance every five seconds. If EMQX shows only one active session and `fresh_rooms: 0`, compare its client ID with both the backend status and the ESP32 Serial Monitor, check the private Wokwi simulation is still running, and inspect EMQX authorization-denial statistics. The broker-connected backend alone does not mean the ESP32 is online.

## Manual verification checklist

- [ ] Paste all three files into a new Wokwi ESP32 browser project; compile and start without errors.
- [ ] Confirm all nine sensor parts and all six LEDs are visible in the three labelled groups.
- [ ] Change temperature and humidity on each DHT22; verify each room's next telemetry changes appropriately.
- [ ] Click **Simulate Motion** on each PIR; verify only its room becomes `motion_detected: true`, then returns false after its delay.
- [ ] Change illumination on each photoresistor; verify only its room's `light_lux` changes, with approximate inverse ADC relationship. Very dark, saturated readings may be `null`.
- [ ] Send each of the 12 individual LED commands; verify the intended LED and `is_on` state change, and no other LED changes. Test `all on` and `all off`.
- [ ] Confirm `wifi_connected: true` for Wokwi-GUEST on channel 6. If WiFi is unavailable, confirm telemetry still arrives and `wifi_connected` is false; restore connectivity and confirm reconnect.
- [ ] Observe three valid telemetry JSON objects per five-second group for at least three groups. Confirm monotonic sequence and room order, rated powers, no NaN/Infinity, and no timestamp field.
- [ ] In a private project with `secrets.h`, confirm NTP time sync, verified TLS connection to EMQX, and `MQTT connected` without printing the password.
- [ ] Confirm all three telemetry topics reach the backend and `received_at_utc` is assigned there; confirm an LED changes after a backend command and its ack appears by command ID.
- [ ] Disconnect WiFi or broker, confirm Serial readings continue, then confirm MQTT reconnects and subscriptions resume.
- [ ] Confirm EMQX permits only the account/topic/action combinations in `mqtt-acl.csv`, including negative publish and subscribe attempts.

Report actual browser and broker outcomes in [Phase 03 verification](../docs/verification/phase-03.md). Current automated checks validate files, contract and backend behavior, but do not replace this manual simulation checklist.

Component and import references: [Wokwi diagram format](https://docs.wokwi.com/diagram-format), [Wokwi's DevKit V1 board pin definitions](https://github.com/wokwi/wokwi-boards/blob/main/boards/esp32-devkit-v1/board.json), [Wokwi libraries](https://docs.wokwi.com/guides/libraries), [DHT22](https://docs.wokwi.com/parts/wokwi-dht22), [PIR](https://docs.wokwi.com/parts/wokwi-pir-motion-sensor), [photoresistor](https://docs.wokwi.com/parts/wokwi-photoresistor-sensor), [LED](https://docs.wokwi.com/parts/wokwi-led), [resistor](https://docs.wokwi.com/parts/wokwi-resistor), [WiFi](https://docs.wokwi.com/guides/esp32-wifi).
