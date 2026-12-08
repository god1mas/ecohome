# EcoHome telemetry contract (schema versions 1 and 2)

V2 firmware emits `schema_version:2` and preserves all v1 room, device, power, sequence, uptime, WiFi, and effective sensor fields. It adds `sensor_mode` (`live` or `simulation`), `raw_sensors` (the four actual ESP32 readings, with invalid values as JSON `null`), and `sensor_sources` (each field is `raw` or `override`). The four top-level sensor values are the **effective** readings used by automation, AI and the UI. In Live Mode all sources must be `raw` and effective values must equal raw values. In Simulation Mode each field remains raw until the ESP32 accepts an override. Clearing a field or returning to Live Mode restores its actual Wokwi sensor reading. The backend rejects inconsistent metadata. No timestamp is invented on the ESP32; backend receipt time remains authoritative. The two JSON examples below document the compatible v1 format; v2 adds only the three named metadata fields.

The ESP32 emits **three newline-delimited JSON objects every five seconds**, one per room, in the order living room, bedroom, kitchen. In Phase 03 the same objects are also published over MQTT when connected. The firmware emits **no telemetry timestamp**. The backend adds `received_at_utc` when it accepts each MQTT sample.

## Identifiers and devices

| Room ID | Device ID | Rated power (W) |
| --- | --- | ---: |
| `living-room` | `living-room-lamp` | 12 |
| `living-room` | `living-room-ac` | 750 |
| `bedroom` | `bedroom-lamp` | 12 |
| `bedroom` | `bedroom-ac` | 500 |
| `kitchen` | `kitchen-lamp` | 10 |
| `kitchen` | `kitchen-fan` | 45 |

All six loads are represented by LEDs in the simulator. `rated_power_w` is nominal metadata for the virtual appliance, **not** measured LED consumption. `is_on` is the state of its GPIO output.

## Telemetry object

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer, always `1` | Contract revision |
| `message_type` | string, always `telemetry` | Distinguishes samples from local command acknowledgements |
| `node_id` | string, always `ecohome-esp32-01` | Simulated ESP32 identity |
| `room_id` | one of the three IDs above | Room owning the readings |
| `sequence` | positive integer | Global sequence, incremented once per room message; resets on reboot and wraps from 4,294,967,295 to 1 |
| `uptime_ms` | nonnegative integer | ESP32 `millis()` at emission; wraps after approximately 49.7 days |
| `wifi_connected` | boolean | Local WiFi association status; telemetry continues when false |
| `temperature_c` | number or `null` | DHT22 degrees Celsius; sensor error, nonfinite or out-of-range becomes null |
| `humidity_pct` | number or `null` | DHT22 percent, 0–100; sensor error or nonfinite becomes null |
| `light_lux` | nonnegative number or `null` | Approximate LDR illumination; saturated/invalid ADC or nonfinite result becomes null |
| `motion_detected` | boolean or `null` | PIR digital level; unrecognized level becomes null |
| `devices` | array of exactly two objects | Devices for this room, in lamp-then-AC/fan order |
| `devices[].device_id` | string | Exact device ID in the table |
| `devices[].rated_power_w` | positive integer | Nominal power from the table |
| `devices[].is_on` | boolean | Current LED state |

Example of a normal sample (illustrative values, **not** a verified simulator capture):

```json
{
  "schema_version": 1,
  "message_type": "telemetry",
  "node_id": "ecohome-esp32-01",
  "room_id": "living-room",
  "sequence": 1,
  "uptime_ms": 5031,
  "wifi_connected": true,
  "temperature_c": 24.0,
  "humidity_pct": 40.0,
  "light_lux": 500.0,
  "motion_detected": false,
  "devices": [
    {"device_id": "living-room-lamp", "rated_power_w": 12, "is_on": false},
    {"device_id": "living-room-ac", "rated_power_w": 750, "is_on": false}
  ]
}
```

Example with invalid climate/light readings and WiFi unavailable (illustrative):

```json
{
  "schema_version": 1,
  "message_type": "telemetry",
  "node_id": "ecohome-esp32-01",
  "room_id": "kitchen",
  "sequence": 3,
  "uptime_ms": 5040,
  "wifi_connected": false,
  "temperature_c": null,
  "humidity_pct": null,
  "light_lux": null,
  "motion_detected": true,
  "devices": [
    {"device_id": "kitchen-lamp", "rated_power_w": 10, "is_on": false},
    {"device_id": "kitchen-fan", "rated_power_w": 45, "is_on": false}
  ]
}
```

The photoresistor module uses an LDR and a fixed 10 kΩ resistor. Its default attributes are `rl10 = 50` kΩ at 10 lux and `gamma = 0.7`. With 3.3 V VCC and 12-bit ADC, the firmware estimates `Rldr = 10 kΩ × Vout / (3.3 V − Vout)` and `lux = 10 × (50 kΩ / Rldr)^(1/0.7)`. ADC pin attenuation is set to `ADC_11db`. Real ESP32 ADC nonlinearity and near-rail saturation limit accuracy. Raw ADC 0 or 4095 becomes `null`; this avoids pretending a clipped value is a measured lux value. All LDRs use ADC1, which remains available during WiFi use. The simulator’s reference formula assumes 5 V and a 10-bit ADC; this project scales the divider to its actual 3.3 V connection and 12-bit read resolution.

Serial commands produce a separate local JSON shape, `{"message_type":"command_ack","target":"living-room-lamp","is_on":true,"ok":true}`. MQTT command acknowledgements use the versioned contract in [mqtt.md](mqtt.md). Acknowledgements are **not telemetry** and do not carry a room reading or sequence. The Serial Monitor may also show ESP32 boot/runtime messages; consumers should select lines whose `message_type` is `telemetry`.

Sources: [Wokwi photoresistor reference](https://docs.wokwi.com/parts/wokwi-photoresistor-sensor), [Espressif ADC1 pin channels](https://docs.espressif.com/projects/esp-idf/en/v4.4/esp32/api-reference/peripherals/adc.html), [Arduino-ESP32 ADC API](https://github.com/espressif/arduino-esp32/blob/master/docs/en/api/adc.rst).
