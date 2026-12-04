"""Deterministic, explicitly synthetic device scenarios; never real observations."""

import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.ml.features import device_kind  # noqa: E402
from app.schemas.messaging import ROOM_DEVICES  # noqa: E402

SEED = 606
COUNT_SCENARIOS = 2500
FIELDS = ("source", "scenario_id", "step", "room_id", "device_id", "device_kind",
          "is_on", "temperature_c", "humidity_pct", "light_lux", "motion_detected", "label")
OUTPUT = ROOT / "data/synthetic/device-scenarios.csv"


def label(kind: str, on: int, temp: float, humidity: float, lux: float) -> int:
    """Potential waste assumptions; PIR absence alone is never a positive label."""
    if not on:
        return 0
    return int((kind == "lamp" and lux >= 450) or
               (kind == "ac" and temp <= 23) or
               (kind == "fan" and temp <= 24 and humidity <= 65))


def generate() -> list[dict]:
    rng = random.Random(SEED)
    rooms = tuple(ROOM_DEVICES)
    rows = []
    for scenario in range(COUNT_SCENARIOS):
        room = rooms[scenario % 3]
        base_temp = rng.uniform(18, 36)
        base_humidity = rng.uniform(30, 85)
        base_lux = rng.uniform(0, 1000)
        if scenario % 10 == 0:  # Boundary-rich trajectories without test-informed tuning.
            base_temp = rng.choice((22.8, 23.2, 23.8, 24.2, 29.8, 30.2))
            base_lux = rng.choice((398, 402, 448, 452))
        for step in range(2):
            temperature = round(max(-40, min(80, base_temp + rng.uniform(-0.35, 0.35))), 2)
            humidity = round(max(0, min(100, base_humidity + rng.uniform(-2, 2))), 2)
            lux = round(max(0, base_lux + rng.uniform(-20, 20)), 2)
            motion = int(rng.random() < 0.6)
            for device_id, _watts in ROOM_DEVICES[room]:
                kind = device_kind(device_id)
                on = int(rng.random() < 0.55)
                rows.append({"source": "synthetic", "scenario_id": scenario, "step": step,
                             "room_id": room, "device_id": device_id, "device_kind": kind,
                             "is_on": on, "temperature_c": temperature,
                             "humidity_pct": humidity, "light_lux": lux,
                             "motion_detected": motion,
                             "label": label(kind, on, temperature, humidity, lux)})
    return rows


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    rows = generate()
    with OUTPUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"synthetic rows={len(rows)}, positive={sum(row['label'] for row in rows)}, scenarios={COUNT_SCENARIOS}, path={OUTPUT}")


if __name__ == "__main__":
    main()
