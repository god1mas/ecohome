"""Static diagram, pin and telemetry checks. No Arduino toolchain required."""

from collections import Counter
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = ROOT / "firmware"

ROOMS = {
    "living-room": {"part": "living", "dht": (16, "RX2"), "pir": (19, "D19"),
                    "ldr": (32, "D32"), "devices": [("lamp", 13, 12), ("ac", 25, 750)]},
    "bedroom": {"part": "bedroom", "dht": (17, "TX2"), "pir": (21, "D21"),
                "ldr": (33, "D33"), "devices": [("lamp", 14, 12), ("ac", 26, 500)]},
    "kitchen": {"part": "kitchen", "dht": (18, "D18"), "pir": (22, "D22"),
                "ldr": (34, "D34"), "devices": [("lamp", 23, 10), ("fan", 27, 45)]},
}
PART_PINS = {
    "wokwi-dht22": {"VCC", "SDA", "NC", "GND"},
    "wokwi-pir-motion-sensor": {"VCC", "OUT", "GND"},
    "wokwi-photoresistor-sensor": {"VCC", "GND", "DO", "AO"},
    "wokwi-led": {"A", "C"},
    "wokwi-resistor": {"1", "2"},
    "wokwi-text": set(),
    "wokwi-esp32-devkit-v1": {"TX0", "RX0", "3V3", "GND.1", "GND.2", "RX2", "TX2"}
        | {f"D{n}" for n in (13, 14, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33, 34)},
}


def reject_nonfinite(value: str) -> None:
    raise ValueError(f"Non-JSON numeric constant: {value}")


def parse_endpoint(endpoint: str, parts: dict) -> tuple[str, str]:
    part_id, separator, pin = endpoint.partition(":")
    assert separator and pin, f"Malformed endpoint: {endpoint}"
    if part_id == "$serialMonitor":
        assert pin in {"RX", "TX"}
    else:
        assert part_id in parts, f"Unknown part: {part_id}"
        assert pin in PART_PINS[parts[part_id]["type"]], f"Invalid pin: {endpoint}"
    return part_id, pin


def validate_diagram() -> None:
    data = json.loads((FIRMWARE / "diagram.json").read_text(encoding="utf-8"),
                      parse_constant=reject_nonfinite)
    assert data["version"] == 1 and data["editor"] == "wokwi"
    parts = {part["id"]: part for part in data["parts"]}
    assert len(parts) == len(data["parts"]), "Duplicate part IDs"
    assert all(part["type"] in PART_PINS for part in parts.values())
    counts = Counter(part["type"] for part in parts.values())
    assert counts == Counter({"wokwi-esp32-devkit-v1": 1, "wokwi-dht22": 3,
                             "wokwi-pir-motion-sensor": 3, "wokwi-photoresistor-sensor": 3,
                             "wokwi-led": 6, "wokwi-resistor": 6, "wokwi-text": 3})
    assert "esp" in parts and parts["esp"]["type"] == "wokwi-esp32-devkit-v1"

    pairs = []
    for connection in data["connections"]:
        assert len(connection) == 4 and isinstance(connection[3], list)
        parse_endpoint(connection[0], parts)
        parse_endpoint(connection[1], parts)
        assert connection[2] in {"", "red", "black", "green", "purple", "orange", "yellow", "blue"}
        pairs.append((connection[0], connection[1]))
    assert len(pairs) == len(set(pairs)), "Duplicate wires"
    actual = set(pairs)
    expected = {("esp:TX0", "$serialMonitor:RX"), ("esp:RX0", "$serialMonitor:TX")}
    for room, spec in ROOMS.items():
        key = spec["part"]
        assert parts[f"{key}-title"]["attrs"]["text"].upper() == room.replace("-", " ").upper()
        for sensor in ("dht", "pir", "ldr"):
            ident = f"{key}-{sensor}"
            expected.update({("esp:3V3", f"{ident}:VCC"),
                             (f"{ident}:GND", "esp:GND.1")})
        expected.update({(f"{key}-dht:SDA", f"esp:{spec['dht'][1]}"),
                         (f"{key}-pir:OUT", f"esp:{spec['pir'][1]}"),
                         (f"{key}-ldr:AO", f"esp:{spec['ldr'][1]}")})
        ldr_attrs = parts[f"{key}-ldr"]["attrs"]
        assert float(ldr_attrs["rl10"]) == 50 and float(ldr_attrs["gamma"]) == 0.7
        for kind, pin, _power in spec["devices"]:
            led = f"{key}-{kind}"
            resistor = f"{led}-resistor"
            assert parts[led]["attrs"]["color"] == ("yellow" if kind == "lamp" else "blue" if kind == "ac" else "green")
            assert parts[led]["attrs"].get("label")
            assert parts[resistor]["attrs"]["value"] == "220"
            expected.update({(f"esp:D{pin}", f"{led}:A"),
                             (f"{led}:C", f"{resistor}:1"),
                             (f"{resistor}:2", "esp:GND.2")})
    assert actual == expected, f"Missing connections: {expected - actual}; unexpected: {actual - expected}"
    gpios = [spec[k][0] for spec in ROOMS.values() for k in ("dht", "pir", "ldr")]
    gpios += [pin for spec in ROOMS.values() for _, pin, _ in spec["devices"]]
    assert len(gpios) == len(set(gpios)) == 15, "Conflicting GPIO assignments"
    assert [spec["ldr"][0] for spec in ROOMS.values()] == [32, 33, 34]
    print(f"PASS diagram JSON, {len(parts)} unique valid parts, {len(pairs)} exact valid wires, 15 unique GPIOs and ADC1 inputs")


def validate_firmware() -> None:
    source = (FIRMWARE / "sketch.ino").read_text(encoding="utf-8")
    room_table = re.search(r"constexpr RoomConfig ROOMS\[\] = \{(.*?)\n\};", source, re.S)
    device_table = re.search(r"DeviceConfig devices\[\] = \{(.*?)\n\};", source, re.S)
    assert room_table and device_table
    rooms = re.findall(r'\{"([\w-]+)",\s*(\d+),\s*(\d+),\s*(\d+)\}', room_table.group(1))
    devices = re.findall(r'\{"([\w-]+)",\s*(\d+),\s*(\d+),\s*(\d+),\s*false\}', device_table.group(1))
    assert len(rooms) == 3 and len(devices) == 6
    for index, (room, spec) in enumerate(ROOMS.items()):
        assert rooms[index] == (room, *(str(spec[key][0]) for key in ("dht", "pir", "ldr")))
        for kind, pin, power in spec["devices"]:
            assert (f"{room}-{kind}", str(index), str(pin), str(power)) in devices
    required = ["#include <DHTesp.h>", "#include <ArduinoJson.h>",
                'WiFi.begin("Wokwi-GUEST", "", 6)', "analogReadResolution(12)",
                "analogSetAttenuation(ADC_11db)", "TELEMETRY_INTERVAL_MS = 5000",
                "WIFI_TIMEOUT_MS = 10000", "WIFI_RETRY_MS = 15000",
                'rawSensors["temperature_c"] = nullptr', 'rawSensors["humidity_pct"] = nullptr',
                'rawSensors["light_lux"] = nullptr', 'rawSensors["motion_detected"] = nullptr',
                "serializeJson(doc, Serial)", "setDevice(i, false)"]
    assert all(token in source for token in required), "Firmware lacks a required static marker"
    assert "PubSubClient" in source and "WiFiClientSecure" in source
    assert 'secureClient.setCACert(EMQX_CA_CERT)' in source
    assert 'mqttClient.setServer(MQTT_HOST, MQTT_PORT)' in source
    assert 'ECOHOME_MQTT_PASSWORD' in source
    assert 'ecohome/v1/commands/' in source and 'ecohome/v1/telemetry/' in source
    assert 'handleSensorControl' in source and 'sensorOverrides' in source
    assert 'doc["sensor_mode"]' in source and 'raw_sensors' in source and 'sensor_sources' in source
    libraries = (FIRMWARE / "libraries.txt").read_text(encoding="utf-8").splitlines()
    assert libraries == ["DHT sensor library for ESPx@1.19", "ArduinoJson@7.4.3", "PubSubClient@2.8"]
    print("PASS firmware room/device GPIO map, power values, libraries, JSON null handling and WiFi/telemetry source markers")


def validate_examples() -> None:
    document = (ROOT / "docs" / "architecture" / "telemetry.md").read_text(encoding="utf-8")
    examples = re.findall(r"```json\s*\n(.*?)\n```", document, re.S)
    assert len(examples) == 2
    keys = {"schema_version", "message_type", "node_id", "room_id", "sequence", "uptime_ms",
            "wifi_connected", "temperature_c", "humidity_pct", "light_lux", "motion_detected", "devices"}
    for example in examples:
        sample = json.loads(example, parse_constant=reject_nonfinite)
        assert set(sample) == keys
        assert sample["schema_version"] == 1 and sample["message_type"] == "telemetry"
        assert sample["node_id"] == "ecohome-esp32-01" and sample["room_id"] in ROOMS
        assert type(sample["sequence"]) is int and sample["sequence"] > 0
        assert type(sample["uptime_ms"]) is int and sample["uptime_ms"] >= 0
        assert type(sample["wifi_connected"]) is bool
        for key in ("temperature_c", "humidity_pct", "light_lux"):
            assert sample[key] is None or (type(sample[key]) in (int, float) and math.isfinite(sample[key]))
        assert sample["motion_detected"] is None or type(sample["motion_detected"]) is bool
        expected = ROOMS[sample["room_id"]]["devices"]
        assert len(sample["devices"]) == 2
        for device, (kind, _pin, power) in zip(sample["devices"], expected):
            assert device == {"device_id": f"{sample['room_id']}-{kind}",
                              "rated_power_w": power, "is_on": False}
    # Sanity-check divider inversion at two ordinary levels; this is math, not ADC simulation.
    for lux in (100.0, 500.0):
        resistance = 50.0 * (lux / 10.0) ** -0.7
        raw = round(4095.0 * resistance / (resistance + 10.0))
        voltage = raw * 3.3 / 4095.0
        estimate = 10.0 * (50.0 / (10.0 * voltage / (3.3 - voltage))) ** (1.0 / 0.7)
        assert abs(estimate - lux) / lux < 0.02
    print("PASS two strict JSON contract examples, exact IDs/powers/nulls, and LDR conversion math")


if __name__ == "__main__":
    validate_diagram()
    validate_firmware()
    validate_examples()
