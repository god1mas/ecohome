"""Dependency-free static checks for the Phase 03 broker contract and CA."""

import csv
import re
import ssl
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROOMS = ("living-room", "bedroom", "kitchen")
DEVICES = ("living-room-lamp", "living-room-ac", "bedroom-lamp", "bedroom-ac",
           "kitchen-lamp", "kitchen-fan")
BASE = "ecohome/v1"


def main():
    with (ROOT / "docs/architecture/mqtt-acl.csv").open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        assert reader.fieldnames == ["clientid", "username", "topic", "action", "access"]
        rows = list(reader)
    actual = {(row["username"], row["topic"], row["action"], row["access"])
              for row in rows}
    assert len(rows) == len(actual) == 24
    assert all(row["clientid"] == "" for row in rows)
    expected = set()
    for room in ROOMS:
        topic = f"{BASE}/telemetry/{room}"
        expected.update({("ecohome-esp32", topic, "pub", "allow"),
                         ("ecohome-backend", topic, "sub", "allow")})
    for device in DEVICES:
        topic = f"{BASE}/commands/{device}"
        expected.update({("ecohome-esp32", topic, "sub", "allow"),
                         ("ecohome-backend", topic, "pub", "allow")})
    expected.update({("ecohome-esp32", f"{BASE}/acks", "pub", "allow"),
                     ("ecohome-backend", f"{BASE}/acks", "sub", "allow")})
    expected.update({("ecohome-esp32", "ecohome/v2/sensor-control", "sub", "allow"),
                     ("ecohome-backend", "ecohome/v2/sensor-control", "pub", "allow"),
                     ("ecohome-esp32", "ecohome/v2/sensor-acks", "pub", "allow"),
                     ("ecohome-backend", "ecohome/v2/sensor-acks", "sub", "allow")})
    assert actual == expected, f"ACL mismatch: missing {expected-actual}, extra {actual-expected}"

    ca = (ROOT / "certs/emqx-ca.crt").read_text(encoding="ascii").strip()
    header = (ROOT / "firmware/emqx_ca.h").read_text(encoding="ascii")
    assert ca in header and header.count("BEGIN CERTIFICATE") == 1
    cert = ssl._ssl._test_decode_cert(str(ROOT / "certs/emqx-ca.crt"))
    assert "DigiCert Global Root G2" in str(cert["subject"])
    sketch = (ROOT / "firmware/sketch.ino").read_text(encoding="utf-8")
    backend = (ROOT / "backend/app/mqtt/bridge.py").read_text(encoding="utf-8")
    assert 'MQTT_PORT = 8883' in sketch and 'MQTT_USERNAME[] = "ecohome-esp32"' in sketch
    assert 'secureClient.setCACert(EMQX_CA_CERT)' in sketch
    assert 'mqttClient.publish(MQTT_ACK_TOPIC' in sketch
    assert 'mqttClient.subscribe(topic.c_str(), 1)' in sketch
    assert 'mqttClient.publish(topic.c_str(), payload.c_str(), false)' in sketch
    assert 'client.tls_set_context(context)' in backend and 'retain=False' in backend
    assert 'client.subscribe(topic, qos=1)' in backend
    assert 'ECOHOME_MQTT_PASSWORD ""' in (ROOT / "firmware/secrets.example.h").read_text()
    assert re.search(r'^ECOHOME_MQTT_PASSWORD=\s*$',
                     (ROOT / "backend/.env.local.example").read_text(), re.M)
    assert 'SENSOR_CONTROL_TOPIC' in sketch and 'SENSOR_ACK_TOPIC' in sketch
    assert 'SENSOR_CONTROL_TOPIC' in backend and 'SENSOR_ACK_TOPIC' in backend
    print("PASS 24 exact username ACL rows, public CA/header, TLS MQTT source mapping, blank credential templates")


if __name__ == "__main__":
    main()
