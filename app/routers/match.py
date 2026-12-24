"""Offer-to-profile matching endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Application
from app.schemas import MatchRequest, MatchResult, Profile
from app.services.matcher import analyze

router = APIRouter(tags=["match"])


@router.post("/match", response_model=MatchResult)
def match_offer(payload: MatchRequest) -> MatchResult:
    """Analyze how well a job offer fits a profile."""
    result = analyze(payload.offer_text, payload.profile.skills, payload.profile.years_experience)
    return MatchResult(**result.__dict__)


@router.post("/applications/{application_id}/match", response_model=MatchResult)
def match_application(
    application_id: int,
    profile: Profile,
    db: Annotated[Session, Depends(get_db)],
) -> MatchResult:
    """Score a saved application using its notes as the offer text and store the score."""
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Application {application_id} not found")
    if not application.notes or len(application.notes) < 30:
        raise HTTPException(
            status_code=422,
            detail="Paste the offer description in the application notes (30+ characters) to analyze it",
        )
    result = analyze(f"{application.role}\n{application.notes}", profile.skills, profile.years_experience)
    application.match_score = result.score
    db.commit()
    return MatchResult(**result.__dict__)
