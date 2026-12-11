import uuid
from collections import defaultdict

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from hiretrack.deps import TenantDb
from hiretrack.models import Application, Company, CvVersion, Stage, StageEvent
from hiretrack.schemas import (
    ApplicationDetail,
    ApplicationIn,
    ApplicationOut,
    ApplicationPatch,
    CompanyOut,
    StageEventIn,
    StageEventOut,
)

router = APIRouter(prefix="/applications", tags=["applications"])

# Nothing follows these: a rejection or withdrawal closes the application.
CLOSING_STAGES = frozenset({Stage.REJECTED, Stage.WITHDRAWN})


def _summary(
    application: Application, company: Company, events: list[StageEvent]
) -> ApplicationOut:
    latest = events[-1]
    return ApplicationOut(
        id=application.id,
        company=CompanyOut.model_validate(company),
        cv_version_id=application.cv_version_id,
        role_title=application.role_title,
        applied_on=application.applied_on,
        source=application.source,
        stage=latest.stage,
        stage_on=latest.occurred_on,
    )


def _events_by_application(db: TenantDb, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[StageEvent]]:
    grouped: dict[uuid.UUID, list[StageEvent]] = defaultdict(list)
    events = db.scalars(
        select(StageEvent)
        .where(StageEvent.application_id.in_(ids))
        .order_by(StageEvent.occurred_on, StageEvent.created_at)
    )
    for event in events:
        grouped[event.application_id].append(event)
    return grouped


def owned_application(db: TenantDb, application_id: uuid.UUID) -> tuple[Application, Company]:
    row = db.execute(
        select(Application, Company)
        .join(Company, Company.id == Application.company_id)
        .where(Application.id == application_id)
    ).one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "application not found")
    application, company = row
    return application, company


def _require_cv_version(db: TenantDb, cv_version_id: uuid.UUID | None) -> None:
    if cv_version_id is not None and db.get(CvVersion, cv_version_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown cv_version_id")


def application_detail(
    db: TenantDb, application: Application, company: Company
) -> ApplicationDetail:
    events = _events_by_application(db, [application.id])[application.id]
    return ApplicationDetail(
        **dict(_summary(application, company, events)),
        events=[StageEventOut.model_validate(event) for event in events],
        job_post=application.job_post,
    )


@router.get("")
def list_applications(db: TenantDb) -> list[ApplicationOut]:
    rows = db.execute(
        select(Application, Company)
        .join(Company, Company.id == Application.company_id)
        .order_by(Application.applied_on.desc(), Application.created_at.desc())
    ).all()
    events = _events_by_application(db, [application.id for application, _ in rows])
    return [_summary(application, company, events[application.id]) for application, company in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_application(body: ApplicationIn, db: TenantDb) -> ApplicationDetail:
    company = db.get(Company, body.company_id)
    if company is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown company_id")
    _require_cv_version(db, body.cv_version_id)
    user_id = db.info["user_id"]
    application = Application(user_id=user_id, **body.model_dump())
    db.add(application)
    db.flush()
    db.add(
        StageEvent(
            user_id=user_id,
            application_id=application.id,
            stage=Stage.APPLIED,
            occurred_on=body.applied_on,
        )
    )
    db.flush()
    return application_detail(db, application, company)


@router.get("/{application_id}")
def get_application(application_id: uuid.UUID, db: TenantDb) -> ApplicationDetail:
    return application_detail(db, *owned_application(db, application_id))


@router.patch("/{application_id}")
def update_application(
    application_id: uuid.UUID, body: ApplicationPatch, db: TenantDb
) -> ApplicationDetail:
    application, company = owned_application(db, application_id)
    changes = body.model_dump(exclude_unset=True)
    if "cv_version_id" in changes:
        _require_cv_version(db, changes["cv_version_id"])
    for field, value in changes.items():
        setattr(application, field, value)
    db.flush()
    return application_detail(db, application, company)


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(application_id: uuid.UUID, db: TenantDb) -> Response:
    application, _ = owned_application(db, application_id)
    db.delete(application)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{application_id}/events", status_code=status.HTTP_201_CREATED)
def add_stage_event(
    application_id: uuid.UUID, body: StageEventIn, db: TenantDb
) -> ApplicationDetail:
    application, company = owned_application(db, application_id)
    if body.stage is Stage.APPLIED:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "the applied event is created with the application",
        )
    if body.occurred_on < application.applied_on:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "a stage cannot come before the application"
        )
    latest = _events_by_application(db, [application.id])[application.id][-1]
    if latest.stage in CLOSING_STAGES:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"application is closed ({latest.stage.value})"
        )
    if body.occurred_on < latest.occurred_on:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "a stage cannot come before the previous one"
        )
    db.add(
        StageEvent(user_id=db.info["user_id"], application_id=application.id, **body.model_dump())
    )
    db.flush()
    return application_detail(db, application, company)
