"""The sole training/inference feature contract for six validated virtual devices."""

FEATURES = ("device_kind", "is_on", "temperature_c", "humidity_pct", "light_lux", "motion_detected")
KINDS = {"lamp", "ac", "fan"}


def device_kind(device_id: str) -> str:
    kind = device_id.rsplit("-", 1)[-1]
    if kind not in KINDS:
        raise ValueError("Unknown device kind")
    return kind


def from_telemetry(sample: dict, device: dict) -> dict | None:
    if any(sample.get(name) is None for name in ("temperature_c", "humidity_pct", "light_lux", "motion_detected")):
        return None
    return {"device_kind": device_kind(device["device_id"]), "is_on": int(device["is_on"]),
            "temperature_c": sample["temperature_c"], "humidity_pct": sample["humidity_pct"],
            "light_lux": sample["light_lux"], "motion_detected": int(sample["motion_detected"])}
