from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from hiretrack.deps import TenantDb
from hiretrack.models import Company
from hiretrack.schemas import CompanyIn, CompanyOut

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("")
def list_companies(db: TenantDb) -> list[CompanyOut]:
    companies = db.scalars(select(Company).order_by(func.lower(Company.name)))
    return [CompanyOut.model_validate(company) for company in companies]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_company(body: CompanyIn, db: TenantDb) -> CompanyOut:
    name = body.name.strip()
    taken = db.scalar(select(Company.id).where(func.lower(Company.name) == name.lower()))
    if taken is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"company {name!r} already exists")
    company = Company(user_id=db.info["user_id"], name=name, size=body.size)
    db.add(company)
    db.flush()
    return CompanyOut.model_validate(company)
