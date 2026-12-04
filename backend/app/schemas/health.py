from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["ecohome-api"] = "ecohome-api"
    version: Literal["0.1.0"] = "0.1.0"
    mqtt: Literal["unconfigured", "connecting", "connected", "disconnected"] = "unconfigured"
