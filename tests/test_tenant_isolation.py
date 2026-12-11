import uuid
from datetime import date

import pytest
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from hiretrack.db import tenant_session
from hiretrack.models import Application, Company, CompanySize, User


def _user(factory: sessionmaker[Session], email: str) -> uuid.UUID:
    with factory.begin() as session:
        user = User(email=email)
        session.add(user)
        session.flush()
        return user.id


def _company(factory: sessionmaker[Session], owner: uuid.UUID, name: str) -> uuid.UUID:
    with tenant_session(factory, owner) as session:
        company = Company(user_id=owner, name=name, size=CompanySize.SMALL)
        session.add(company)
        session.flush()
        return company.id


def test_user_sees_only_own_companies(session_factory: sessionmaker[Session]) -> None:
    alice = _user(session_factory, "alice@example.com")
    bob = _user(session_factory, "bob@example.com")
    _company(session_factory, alice, "Monzo")
    _company(session_factory, bob, "Octopus Energy")

    with tenant_session(session_factory, alice) as session:
        names = session.scalars(select(Company.name)).all()

    assert names == ["Monzo"]


def test_no_tenant_set_sees_nothing(session_factory: sessionmaker[Session]) -> None:
    alice = _user(session_factory, "alice@example.com")
    _company(session_factory, alice, "Monzo")

    with session_factory.begin() as session:
        assert session.scalars(select(Company)).all() == []


def _insert(factory: sessionmaker[Session], row: object, tenant: uuid.UUID | None) -> None:
    if tenant is None:
        with factory.begin() as session:
            session.add(row)
    else:
        with tenant_session(factory, tenant) as session:
            session.add(row)


def test_cannot_write_a_row_for_another_user(session_factory: sessionmaker[Session]) -> None:
    alice = _user(session_factory, "alice@example.com")
    bob = _user(session_factory, "bob@example.com")
    planted = Company(user_id=bob, name="Planted", size=CompanySize.LARGE)

    with pytest.raises(DBAPIError, match="row-level security"):
        _insert(session_factory, planted, tenant=alice)


def test_application_cannot_reference_another_users_company(
    session_factory: sessionmaker[Session], owner_engine: Engine
) -> None:
    alice = _user(session_factory, "alice@example.com")
    bob = _user(session_factory, "bob@example.com")
    bobs_company = _company(session_factory, bob, "Octopus Energy")
    crossed = Application(
        user_id=alice,
        company_id=bobs_company,
        role_title="Platform engineer",
        applied_on=date(2026, 11, 2),
    )

    # The composite foreign key holds even for the owner role, which RLS skips.
    with pytest.raises(IntegrityError, match="applications_company_id_user_id_fkey"):
        _insert(sessionmaker(owner_engine), crossed, tenant=None)


def test_tenant_setting_does_not_outlive_the_transaction(
    session_factory: sessionmaker[Session],
) -> None:
    alice = _user(session_factory, "alice@example.com")
    with tenant_session(session_factory, alice) as session:
        connection = session.connection()
        assert connection.scalar(text("SELECT current_setting('app.user_id', true)")) == str(alice)

    with session_factory.begin() as session:
        leftover = session.scalar(text("SELECT current_setting('app.user_id', true)"))
    assert leftover in (None, "")
