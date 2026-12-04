"""Probe allowed and forbidden subscriptions for both accounts without printing secrets."""

import ast
import os
import re
import ssl
import sys
from pathlib import Path
from threading import Event

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import paho.mqtt.client as mqtt  # noqa: E402

from app.core.mqtt_config import mqtt_config  # noqa: E402


def probe(username: str, password: str, allowed: str, forbidden: str, config) -> bool:
    responses: dict[str, str] = {}
    pending: dict[int, str] = {}
    finished = Event()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                         client_id=f"ecohome-acl-probe-{username}-{os.getpid()}", protocol=mqtt.MQTTv311)
    client.username_pw_set(username, password)
    client.tls_set_context(ssl.create_default_context(cafile=str(config.ca_file)))

    def on_connect(connection, _userdata, _flags, reason, _properties):
        if reason != 0:
            responses["connection"] = "rejected"
            finished.set()
            return
        responses["connection"] = "accepted"
        for topic in (allowed, forbidden):
            result, mid = connection.subscribe(topic, qos=1)
            if result == mqtt.MQTT_ERR_SUCCESS:
                pending[mid] = topic
            else:
                responses[topic] = "request_failed"

    def on_subscribe(_connection, _userdata, mid, reasons, _properties):
        topic = pending.pop(mid, None)
        if topic is not None:
            responses[topic] = "denied" if not reasons or any(code.is_failure for code in reasons) else "allowed"
        if allowed in responses and forbidden in responses:
            finished.set()

    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    try:
        client.connect(config.host, config.port, keepalive=15)
        client.loop_start()
        finished.wait(10)
    finally:
        client.disconnect()
        client.loop_stop()
    print(username + " connection:", responses.get("connection", "timeout"))
    print(username + " allowed_subscribe:", responses.get(allowed, "timeout"))
    print(username + " forbidden_subscribe:", responses.get(forbidden, "timeout"))
    return responses.get(allowed) == "allowed" and responses.get(forbidden) == "denied"


def main() -> int:
    config = mqtt_config()
    if not config.password:
        print("SKIP: backend MQTT password is not configured")
        return 2
    backend_ok = probe(config.username, config.password,
                       "ecohome/v1/telemetry/living-room",
                       "ecohome/v1/commands/living-room-lamp", config)
    secret_file = ROOT / "firmware/secrets.h"
    if not secret_file.is_file():
        print("SKIP: ESP32 local password file is absent")
        return 0 if backend_ok else 1
    match = re.search(r'^#define\s+ECOHOME_MQTT_PASSWORD\s+("(?:\\.|[^"\\])*")',
                      secret_file.read_text(encoding="utf-8"), re.M)
    try:
        esp32_password = ast.literal_eval(match.group(1)) if match else ""
    except (SyntaxError, ValueError):
        esp32_password = ""
    if not esp32_password:
        print("SKIP: ESP32 local password is blank or unreadable")
        return 0 if backend_ok else 1
    esp32_ok = probe("ecohome-esp32", esp32_password,
                     "ecohome/v1/commands/living-room-lamp",
                     "ecohome/v1/telemetry/living-room", config)
    return 0 if backend_ok and esp32_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
