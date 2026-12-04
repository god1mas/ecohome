"""Read one ignored local password file without shell evaluation or logging."""

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class MqttConfig:
    host: str = "z1f11121.ala.asia-southeast1.emqxsl.com"
    port: int = 8883
    username: str = "ecohome-backend"
    password: str = ""
    ca_file: Path = ROOT / "certs" / "emqx-ca.crt"


def mqtt_config() -> MqttConfig:
    password = ""
    local = ROOT / "backend" / ".env.local"
    if local.is_file():
        for line in local.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("ECOHOME_MQTT_PASSWORD="):
                password = line.partition("=")[2]
    password = os.getenv("ECOHOME_MQTT_PASSWORD", password)
    return MqttConfig(password=password)
