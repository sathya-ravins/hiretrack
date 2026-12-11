import uuid
from datetime import date

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from hiretrack.cv_diff import diff_words
from hiretrack.deps import TenantDb
from hiretrack.models import REPLY_STAGES, Application, CvVersion, Stage, StageEvent
from hiretrack.reply_rates import (
    MIN_SETTLED,
    REPLY_WINDOW_DAYS,
    Outcome,
    ReplyRate,
    reply_rates,
)
from hiretrack.schemas import (
    CvComparison,
    CvVersionIn,
    CvVersionOut,
    CvVersionSummary,
    DiffSegment,
    ReplyRateOut,
    ReplyRates,
)

router = APIRouter(prefix="/cv-versions", tags=["cv versions"])


@router.get("")
def list_cv_versions(db: TenantDb) -> list[CvVersionSummary]:
    versions = db.scalars(select(CvVersion).order_by(CvVersion.created_at))
    return [CvVersionSummary.model_validate(version) for version in versions]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_cv_version(body: CvVersionIn, db: TenantDb) -> CvVersionOut:
    if db.scalar(select(CvVersion.id).where(CvVersion.label == body.label)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"label {body.label!r} already used")
    version = CvVersion(user_id=db.info["user_id"], label=body.label, body=body.body)
    db.add(version)
    db.flush()
    db.refresh(version)
    return CvVersionOut.model_validate(version)


@router.get("/compare")
def compare_cv_versions(base: uuid.UUID, head: uuid.UUID, db: TenantDb) -> CvComparison:
    old, new = get_owned_cv_version(db, base), get_owned_cv_version(db, head)
    segments, added, removed = diff_words(old.body, new.body)
    return CvComparison(
        base=CvVersionSummary.model_validate(old),
        head=CvVersionSummary.model_validate(new),
        segments=[DiffSegment(op=s.op, text=s.text) for s in segments],
        words_added=added,
        words_removed=removed,
    )


@router.get("/reply-rates")
def cv_reply_rates(db: TenantDb) -> ReplyRates:
    first_reply = (
        select(func.min(StageEvent.occurred_on))
        .where(
            StageEvent.application_id == Application.id,
            StageEvent.stage.in_(REPLY_STAGES),
        )
        .scalar_subquery()
    )
    withdrawn = (
        select(func.min(StageEvent.occurred_on))
        .where(
            StageEvent.application_id == Application.id,
            StageEvent.stage == Stage.WITHDRAWN,
        )
        .scalar_subquery()
    )
    rows = db.execute(
        select(Application.cv_version_id, Application.applied_on, first_reply, withdrawn).where(
            Application.cv_version_id.is_not(None)
        )
    ).all()
    outcomes = [
        Outcome(
            cv_version_id=version_id, applied_on=applied, first_reply_on=reply, withdrawn_on=out
        )
        for version_id, applied, reply, out in rows
        if version_id is not None
    ]
    rates = {rate.cv_version_id: rate for rate in reply_rates(outcomes, date.today())}
    versions = []
    for version in db.scalars(select(CvVersion).order_by(CvVersion.created_at)):
        rate = rates.get(version.id) or ReplyRate(version.id, 0, 0, 0, None, None, None)
        versions.append(
            ReplyRateOut(
                cv_version=CvVersionSummary.model_validate(version),
                sent=rate.sent,
                settled=rate.settled,
                replied=rate.replied,
                rate=rate.rate,
                low=rate.low,
                high=rate.high,
            )
        )
    return ReplyRates(window_days=REPLY_WINDOW_DAYS, min_settled=MIN_SETTLED, versions=versions)


def get_owned_cv_version(db: TenantDb, cv_version_id: uuid.UUID) -> CvVersion:
    # RLS hides other users' rows, so "not yours" and "does not exist" are the same
    # 404 and the response leaks nothing about other tenants.
    version = db.get(CvVersion, cv_version_id)
    if version is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "CV version not found")
    return version


@router.get("/{cv_version_id}")
def get_cv_version(cv_version_id: uuid.UUID, db: TenantDb) -> CvVersionOut:
    return CvVersionOut.model_validate(get_owned_cv_version(db, cv_version_id))
