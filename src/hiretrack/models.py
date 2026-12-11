"""Tables. Every tenant table carries user_id, and child rows reference their parent
through (id, user_id), so the database rejects an application that points at another
user's company or CV version even if the API has a bug."""

import enum
import uuid
from datetime import date, datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# nomic-embed-text and most small sentence encoders produce 768 dimensions.
EMBEDDING_DIMENSIONS = 768


class Base(DeclarativeBase):
    pass


class CompanySize(enum.StrEnum):
    STARTUP = "startup"  # under 50 staff
    SMALL = "small"  # 50-249
    MEDIUM = "medium"  # 250-999
    LARGE = "large"  # 1000 and over


class Stage(enum.StrEnum):
    APPLIED = "applied"
    SCREENING = "screening"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


# Any of these counts as the company replying. WITHDRAWN does not: it ends the
# wait without a reply, which survival analysis treats as censored.
REPLY_STAGES = frozenset({Stage.SCREENING, Stage.INTERVIEW, Stage.OFFER, Stage.REJECTED})


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )


def _owner() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"))


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(String(320), unique=True)
    created_at: Mapped[datetime] = _created_at()


class Company(Base):
    __tablename__ = "companies"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        Index("companies_user_name_key", "user_id", func.lower(text("name")), unique=True),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    name: Mapped[str] = mapped_column(String(200))
    size: Mapped[CompanySize] = mapped_column(
        Enum(CompanySize, name="company_size", values_callable=lambda e: [m.value for m in e])
    )
    created_at: Mapped[datetime] = _created_at()


class CvVersion(Base):
    __tablename__ = "cv_versions"
    __table_args__ = (UniqueConstraint("id", "user_id"), UniqueConstraint("user_id", "label"))

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    label: Mapped[str] = mapped_column(String(80))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        ForeignKeyConstraint(
            ["company_id", "user_id"], ["companies.id", "companies.user_id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["cv_version_id", "user_id"], ["cv_versions.id", "cv_versions.user_id"]
        ),
        Index("applications_user_applied_idx", "user_id", "applied_on"),
        Index(
            "applications_job_embedding_hnsw",
            "job_embedding",
            postgresql_using="hnsw",
            postgresql_ops={"job_embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    company_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    cv_version_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    role_title: Mapped[str] = mapped_column(String(200))
    applied_on: Mapped[date] = mapped_column(Date)
    source: Mapped[str | None] = mapped_column(String(120))
    # The posting as pasted plus whatever the parser extracted from it.
    job_post: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    job_embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIMENSIONS))
    created_at: Mapped[datetime] = _created_at()


class StageEvent(Base):
    __tablename__ = "stage_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["application_id", "user_id"],
            ["applications.id", "applications.user_id"],
            ondelete="CASCADE",
        ),
        Index("stage_events_application_idx", "application_id", "occurred_on"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    stage: Mapped[Stage] = mapped_column(
        Enum(Stage, name="stage", values_callable=lambda e: [m.value for m in e])
    )
    occurred_on: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()
