"""Local, advisory-only Phase 06 AI API."""

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from app.schemas.advisor import (ApplyResult, DecisionHistory, DismissResult, ModelInfo,
                                 RecommendationList, valid_recommendation_id)
from app.services.advisor import AdvisorError

router = APIRouter(prefix="/ai", tags=["advisor"])


class ApplyOptions(BaseModel):
    takeover_priority: bool = False


@router.get("/model", response_model=ModelInfo)
def model(request: Request):
    return request.app.state.advisor.model_info()


@router.get("/recommendations", response_model=RecommendationList)
def recommendations(request: Request):
    return request.app.state.advisor.recommendations()


@router.post("/recommendations/{recommendation_id}/apply", status_code=202, response_model=ApplyResult)
def apply(recommendation_id: str, request: Request, options: ApplyOptions | None = None):
    if not valid_recommendation_id(recommendation_id):
        raise HTTPException(status_code=404, detail="Unknown recommendation")
    try:
        return request.app.state.advisor.apply(recommendation_id, takeover=options.takeover_priority if options else False)
    except AdvisorError as error:
        raise HTTPException(status_code=error.status, detail=error.detail) from error


@router.post("/recommendations/{recommendation_id}/dismiss", response_model=DismissResult)
def dismiss(recommendation_id: str, request: Request):
    if not valid_recommendation_id(recommendation_id):
        raise HTTPException(status_code=404, detail="Unknown recommendation")
    try:
        return request.app.state.advisor.dismiss(recommendation_id)
    except AdvisorError as error:
        raise HTTPException(status_code=error.status, detail=error.detail) from error


@router.get("/history", response_model=DecisionHistory)
def history(request: Request, limit: int = Query(default=30, ge=1, le=100)):
    return request.app.state.advisor.history(limit)
