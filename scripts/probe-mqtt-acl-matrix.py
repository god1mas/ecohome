"""Test every EcoHome ACL allow row and representative denies using MQTT v5 PUBACK/SUBACK."""

import ast
import csv
import os
import re
import ssl
import sys
from pathlib import Path
from threading import Event
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import paho.mqtt.client as mqtt  # noqa: E402

from app.core.mqtt_config import mqtt_config  # noqa: E402


def esp32_password() -> str:
    local = ROOT / "firmware/secrets.h"
    if not local.is_file():
        return ""
    match = re.search(r'^#define\s+ECOHOME_MQTT_PASSWORD\s+("(?:\\.|[^"\\])*")',
                      local.read_text(encoding="utf-8"), re.M)
    try:
        return ast.literal_eval(match.group(1)) if match else ""
    except (SyntaxError, ValueError):
        return ""


def check_account(username: str, password: str, rules: list[dict], config) -> bool:
    denied = [
        ("sub", "ecohome/v1/#"),
        ("sub", "ecohome/v1/probe-outside"),
        ("pub", "ecohome/v1/probe-outside"),
    ]
    if username == "ecohome-backend":
        denied += [("sub", "ecohome/v1/commands/living-room-lamp"),
                   ("pub", "ecohome/v1/telemetry/living-room")]
    else:
        denied += [("sub", "ecohome/v1/telemetry/living-room"),
                   ("pub", "ecohome/v1/commands/living-room-lamp")]
    cases = [(row["action"], row["topic"], True) for row in rules if row["username"] == username]
    cases += [(action, topic, False) for action, topic in denied]
    responses: dict[tuple[str, str], bool] = {}
    pending: dict[int, tuple[str, str]] = {}
    finished = Event()
    connected = False
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                         client_id=f"ecohome-acl-matrix-{uuid4().hex[:12]}", protocol=mqtt.MQTTv5)
    client.username_pw_set(username, password)
    client.tls_set_context(ssl.create_default_context(cafile=str(config.ca_file)))

    def on_connect(connection, _userdata, _flags, reason, _properties):
        nonlocal connected
        connected = not reason.is_failure
        if not connected:
            finished.set()
            return
        for action, topic, _expected in cases:
            if action == "sub":
                rc, mid = connection.subscribe(topic, qos=1)
            else:
                info = connection.publish(topic, b"{}", qos=1, retain=False)
                rc, mid = info.rc, info.mid
            if rc == mqtt.MQTT_ERR_SUCCESS:
                pending[mid] = (action, topic)
        if not pending:
            finished.set()

    def complete(mid, reasons):
        case = pending.pop(mid, None)
        if case is not None:
            responses[case] = bool(reasons) and all(not code.is_failure for code in reasons)
        if not pending:
            finished.set()

    def on_subscribe(_client, _userdata, mid, reason_codes, _properties):
        complete(mid, reason_codes)

    def on_publish(_client, _userdata, mid, reason_code, _properties):
        complete(mid, [reason_code])

    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_publish = on_publish
    try:
        client.connect(config.host, config.port, keepalive=20)
        client.loop_start()
        finished.wait(20)
    finally:
        client.disconnect()
        client.loop_stop()
    matched = sum(responses.get((action, topic)) is expected for action, topic, expected in cases)
    print(f"{username}: authenticated={connected}, matched={matched}/{len(cases)}, "
          f"allowed={sum(expected for _, _, expected in cases)}, denied={len(denied)}")
    for action, topic, expected in cases:
        actual = responses.get((action, topic))
        if actual is not expected:
            print(f"  MISMATCH {action} {topic}: expected={expected}, observed={actual}")
    return connected and matched == len(cases)


def main() -> int:
    config = mqtt_config()
    esp_password = esp32_password()
    if not config.password or not esp_password:
        print("SKIP: local account password is missing; no credentials printed")
        return 2
    with (ROOT / "docs/architecture/mqtt-acl.csv").open(newline="", encoding="utf-8") as source:
        rules = list(csv.DictReader(source))
    backend_ok = check_account(config.username, config.password, rules, config)
    esp32_ok = check_account("ecohome-esp32", esp_password, rules, config)
    return 0 if backend_ok and esp32_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
