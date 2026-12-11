from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from hiretrack.db import tenant_session
from hiretrack.demo_seed import APPLICATIONS, seed
from hiretrack.models import Application, Company, StageEvent, User


def _counts(factory: sessionmaker[Session], email: str) -> tuple[int, int]:
    with factory.begin() as session:
        user_id = session.scalars(select(User.id).where(User.email == email)).one()
    with tenant_session(factory, user_id) as session:
        applications = session.scalar(select(func.count()).select_from(Application)) or 0
        events = session.scalar(select(func.count()).select_from(StageEvent)) or 0
        demo_names = session.scalars(select(Company.name)).all()
    assert all(name.endswith("(demo)") for name in demo_names)
    return applications, events


def test_seed_is_repeatable(session_factory: sessionmaker[Session]) -> None:
    seed(session_factory, "demo@example.com", date(2026, 12, 11))
    first = _counts(session_factory, "demo@example.com")
    seed(session_factory, "demo@example.com", date(2026, 12, 11))
    assert _counts(session_factory, "demo@example.com") == first
    assert first[0] == APPLICATIONS
    assert first[1] > APPLICATIONS


def test_seed_leaves_other_accounts_alone(session_factory: sessionmaker[Session]) -> None:
    seed(session_factory, "other@example.com", date(2026, 12, 11))
    seed(session_factory, "demo@example.com", date(2026, 12, 11))
    assert _counts(session_factory, "other@example.com")[0] == APPLICATIONS
