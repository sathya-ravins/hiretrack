import logging
import uuid
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from hiretrack.deps import TenantDb
from hiretrack.job_posts import Embedder, JobPostParser, ParsedJobPost, ParseError, RulesParser
from hiretrack.models import Application, Company, CvVersion
from hiretrack.routes.applications import application_detail, owned_application
from hiretrack.schemas import ApplicationDetail

router = APIRouter(tags=["job posts"])
log = logging.getLogger(__name__)
_rules = RulesParser()


class JobPostIn(BaseModel):
    text: str = Field(min_length=20, max_length=50_000)


class ParseOut(BaseModel):
    parser: str
    fallback_reason: str | None
    parsed: ParsedJobPost


class SimilarApplication(BaseModel):
    id: uuid.UUID
    company: str
    role_title: str
    cv_label: str | None
    similarity: float


def _parser(request: Request) -> JobPostParser:
    parser: JobPostParser = request.app.state.job_post_parser
    return parser


def _embedder(request: Request) -> Embedder:
    embedder: Embedder = request.app.state.embedder
    return embedder


Parser = Annotated[JobPostParser, Depends(_parser)]
EmbedderDep = Annotated[Embedder, Depends(_embedder)]


def parse_with_fallback(parser: JobPostParser, text: str) -> ParseOut:
    try:
        return ParseOut(parser=parser.name, fallback_reason=None, parsed=parser.parse(text))
    except (httpx.HTTPError, ParseError) as error:
        # A slow or confused model should not stop the user saving the post.
        log.warning("job post parser %s failed, using rules: %s", parser.name, error)
        return ParseOut(
            parser=_rules.name, fallback_reason=str(error)[:300], parsed=_rules.parse(text)
        )


@router.post("/job-posts/parse")
def parse_job_post(body: JobPostIn, parser: Parser, _: TenantDb) -> ParseOut:
    return parse_with_fallback(parser, body.text)


@router.put("/applications/{application_id}/job-post")
def attach_job_post(
    application_id: uuid.UUID,
    body: JobPostIn,
    db: TenantDb,
    parser: Parser,
    embedder: EmbedderDep,
) -> ApplicationDetail:
    application, company = owned_application(db, application_id)
    result = parse_with_fallback(parser, body.text)
    stored: dict[str, Any] = {"text": body.text, **result.model_dump(mode="json")}
    application.job_post = stored
    application.job_embedding = embedder.embed(body.text)
    db.flush()
    return application_detail(db, application, company)


@router.get("/applications/{application_id}/similar")
def similar_applications(
    application_id: uuid.UUID,
    db: TenantDb,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> list[SimilarApplication]:
    application, _ = owned_application(db, application_id)
    if application.job_embedding is None:
        return []
    distance = Application.job_embedding.cosine_distance(application.job_embedding)
    rows = db.execute(
        select(Application, Company.name, CvVersion.label, distance)
        .join(Company, Company.id == Application.company_id)
        .outerjoin(CvVersion, CvVersion.id == Application.cv_version_id)
        .where(Application.id != application.id, Application.job_embedding.is_not(None))
        .order_by(distance)
        .limit(limit)
    ).all()
    return [
        SimilarApplication(
            id=other.id,
            company=company_name,
            role_title=other.role_title,
            cv_label=cv_label,
            similarity=1.0 - float(cosine_distance),
        )
        for other, company_name, cv_label, cosine_distance in rows
    ]
