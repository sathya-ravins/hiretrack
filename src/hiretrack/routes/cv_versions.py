import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from hiretrack.deps import TenantDb
from hiretrack.models import CvVersion
from hiretrack.schemas import CvVersionIn, CvVersionOut, CvVersionSummary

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
