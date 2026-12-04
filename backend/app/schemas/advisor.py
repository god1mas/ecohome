"""Validated Phase 06 advisory API contracts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.messaging import DEVICE_IDS


class ModelInfo(BaseModel):
    status: Literal["available", "unavailable"]
    reason: str | None
    metadata: dict | None
    score_note: str = "Skor pohon keputusan bukan probabilitas terkalibrasi."


class Assessment(BaseModel):
    device_id: str
    room_id: str
    status: Literal["predicted", "skipped"]
    reason: str | None
    predicted_class: Literal[0, 1] | None
    model_score: float | None = Field(default=None, ge=0, le=1)
    observations: dict | None


class Recommendation(BaseModel):
    recommendation_id: str
    device_id: str
    room_id: str
    predicted_class: Literal[1]
    model_score: float = Field(ge=0, le=1)
    explanation: str
    proposed_is_on: Literal[False] = False
    potential_power_reduction_w: int = Field(ge=0)
    hypothetical_one_hour_kwh: float = Field(ge=0)
    hypothetical_one_hour_cost_rp: float = Field(ge=0)
    observations: dict
    actionable: bool
    action_block_reason: str | None


class RecommendationList(BaseModel):
    model_status: Literal["available", "unavailable"]
    mqtt_connected: bool
    fresh_rooms: int
    assessments: list[Assessment]
    recommendations: list[Recommendation]


class Decision(BaseModel):
    id: str
    recommendation_id: str
    device_id: str
    at_utc: str
    status: Literal["dismissed", "published", "confirmed", "rejected", "timeout", "unknown_after_restart"]
    command_id: str | None
    detail: str


class DecisionHistory(BaseModel):
    decisions: list[Decision]
    persistence: Literal["ok", "error", "disabled"]


class ApplyResult(BaseModel):
    status: Literal["published"]
    command_id: str
    device_id: str
    is_on: Literal[False] = False


class DismissResult(BaseModel):
    status: Literal["dismissed"]
    recommendation_id: str


def valid_recommendation_id(value: str) -> bool:
    return value in DEVICE_IDS
