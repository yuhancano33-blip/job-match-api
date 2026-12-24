"""CRUD and statistics for job applications."""

from collections import Counter
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Application, ApplicationStatus
from app.schemas import ApplicationCreate, ApplicationRead, ApplicationUpdate, Page, Stats

router = APIRouter(prefix="/applications", tags=["applications"])

DbSession = Annotated[Session, Depends(get_db)]


def _get_or_404(db: Session, application_id: int) -> Application:
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Application {application_id} not found")
    return application


@router.post("", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
def create_application(payload: ApplicationCreate, db: DbSession, response: Response) -> Application:
    data = payload.model_dump()
    data["url"] = str(data["url"]) if data["url"] else None
    application = Application(**data)
    db.add(application)
    db.commit()
    db.refresh(application)
    response.headers["Location"] = f"/applications/{application.id}"
    return application


@router.get("", response_model=Page)
def list_applications(
    db: DbSession,
    status_filter: Annotated[ApplicationStatus | None, Query(alias="status")] = None,
    platform: str | None = None,
    q: Annotated[str | None, Query(max_length=100, description="Search in company and role")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=settings.max_page_size)] = 10,
) -> Page:
    query = select(Application)
    if status_filter is not None:
        query = query.where(Application.status == status_filter)
    if platform:
        query = query.where(func.lower(Application.platform) == platform.lower())
    if q:
        like = f"%{q.lower()}%"
        query = query.where(or_(func.lower(Application.company).like(like), func.lower(Application.role).like(like)))

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Application.created_at.desc(), Application.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return Page(items=[ApplicationRead.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)


@router.get("/stats", response_model=Stats)
def application_stats(db: DbSession) -> Stats:
    rows = db.scalars(select(Application)).all()
    by_status = Counter(r.status.value for r in rows)
    submitted = sum(n for s, n in by_status.items() if s != ApplicationStatus.draft)
    responded = by_status[ApplicationStatus.interview] + by_status[ApplicationStatus.offer]
    scores = [r.match_score for r in rows if r.match_score is not None]
    return Stats(
        total=len(rows),
        by_status={s.value: by_status.get(s.value, 0) for s in ApplicationStatus},
        by_platform=dict(Counter(r.platform for r in rows).most_common()),
        by_modality=dict(Counter(r.modality.value for r in rows).most_common()),
        response_rate=round(responded / submitted, 3) if submitted else 0.0,
        average_match_score=round(sum(scores) / len(scores), 1) if scores else None,
    )


@router.get("/{application_id}", response_model=ApplicationRead)
def get_application(application_id: int, db: DbSession) -> Application:
    return _get_or_404(db, application_id)


@router.patch("/{application_id}", response_model=ApplicationRead)
def update_application(application_id: int, payload: ApplicationUpdate, db: DbSession) -> Application:
    application = _get_or_404(db, application_id)
    changes = payload.model_dump(exclude_unset=True)
    if "url" in changes and changes["url"] is not None:
        changes["url"] = str(changes["url"])

    new_min = changes.get("salary_min", application.salary_min)
    new_max = changes.get("salary_max", application.salary_max)
    if new_min is not None and new_max is not None and new_max < new_min:
        raise HTTPException(
            status_code=422,
            detail="salary_max must be greater than or equal to salary_min",
        )

    for field, value in changes.items():
        setattr(application, field, value)
    db.commit()
    db.refresh(application)
    return application


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(application_id: int, db: DbSession) -> Response:
    db.delete(_get_or_404(db, application_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
