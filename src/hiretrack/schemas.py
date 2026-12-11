import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from hiretrack.models import CompanySize, Stage


class CompanyIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    size: CompanySize


class CompanyOut(CompanyIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class CvVersionIn(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=50_000)


class CvVersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    label: str
    created_at: datetime


class CvVersionOut(CvVersionSummary):
    body: str


class ApplicationIn(BaseModel):
    company_id: uuid.UUID
    cv_version_id: uuid.UUID | None = None
    role_title: str = Field(min_length=1, max_length=200)
    applied_on: date
    source: str | None = Field(default=None, max_length=120)


class ApplicationPatch(BaseModel):
    cv_version_id: uuid.UUID | None = None
    role_title: str | None = Field(default=None, min_length=1, max_length=200)
    source: str | None = Field(default=None, max_length=120)


class StageEventIn(BaseModel):
    stage: Stage
    occurred_on: date
    note: str | None = Field(default=None, max_length=2000)


class StageEventOut(StageEventIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class ApplicationOut(BaseModel):
    id: uuid.UUID
    company: CompanyOut
    cv_version_id: uuid.UUID | None
    role_title: str
    applied_on: date
    source: str | None
    stage: Stage
    stage_on: date


class ApplicationDetail(ApplicationOut):
    events: list[StageEventOut]
    job_post: dict[str, object] | None


class DiffSegment(BaseModel):
    op: Literal["equal", "insert", "delete"]
    text: str


class CvComparison(BaseModel):
    base: CvVersionSummary
    head: CvVersionSummary
    segments: list[DiffSegment]
    words_added: int
    words_removed: int


class ReplyRateOut(BaseModel):
    cv_version: CvVersionSummary
    sent: int
    settled: int
    replied: int
    rate: float | None
    low: float | None
    high: float | None


class ReplyRates(BaseModel):
    window_days: int
    min_settled: int
    versions: list[ReplyRateOut]


class CurvePointOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    day: int
    still_waiting: float
    low: float
    high: float


class ForecastOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    waited_days: int
    horizon_days: int
    reply_chance: float | None


class GhostingCurveOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    group: str
    applications: int
    replies: int
    median_days: float | None
    points: list[CurvePointOut] | None
    forecast: ForecastOut | None
    reason: str | None


class GhostingReport(BaseModel):
    stage: Stage
    min_applications: int
    min_replies: int
    horizon_days: int
    curves: list[GhostingCurveOut]
