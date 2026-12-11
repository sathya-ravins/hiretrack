import uuid
from collections import defaultdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from hiretrack.deps import TenantDb
from hiretrack.models import Application, Company, Stage, StageEvent
from hiretrack.schemas import GhostingCurveOut, GhostingReport
from hiretrack.survival import (
    FORECAST_HORIZON_DAYS,
    MIN_APPLICATIONS,
    MIN_REPLIES,
    Wait,
    ghosting_curves,
    waits_after,
)

router = APIRouter(prefix="/insights", tags=["insights"])

# Stages after which the user is waiting on the company. Offer, rejected and
# withdrawn end the process.
WAITING_STAGES = (Stage.APPLIED, Stage.SCREENING, Stage.INTERVIEW)


@router.get("/ghosting")
def ghosting(
    db: TenantDb,
    stage: Annotated[Stage, Query()] = Stage.APPLIED,
    waited_days: Annotated[int | None, Query(ge=0, le=365)] = None,
) -> GhostingReport:
    if stage not in WAITING_STAGES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"nothing to wait for after {stage.value}; use applied, screening or interview",
        )
    sizes = dict(
        db.execute(
            select(Application.id, Company.size).join(Company, Company.id == Application.company_id)
        ).all()
    )
    histories: dict[uuid.UUID, list[tuple[Stage, date]]] = defaultdict(list)
    events = db.execute(
        select(StageEvent.application_id, StageEvent.stage, StageEvent.occurred_on).order_by(
            StageEvent.application_id, StageEvent.occurred_on, StageEvent.created_at
        )
    )
    for application_id, event_stage, occurred_on in events:
        histories[application_id].append((event_stage, occurred_on))

    today = date.today()
    waits: list[Wait] = []
    for application_id, history in histories.items():
        wait = waits_after(stage, history, sizes[application_id], today)
        if wait is not None:
            waits.append(wait)

    return GhostingReport(
        stage=stage,
        min_applications=MIN_APPLICATIONS,
        min_replies=MIN_REPLIES,
        horizon_days=FORECAST_HORIZON_DAYS,
        curves=[GhostingCurveOut.model_validate(c) for c in ghosting_curves(waits, waited_days)],
    )
