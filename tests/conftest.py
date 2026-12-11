"""Each pytest worker migrates its own throwaway database on the local Postgres
(docker compose) or the CI service container, then connects as the API role so the
row-level security policies are exercised exactly as in production."""

import os
import time
from collections.abc import Iterator
from pathlib import Path

import jwt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from hiretrack.api import create_app
from hiretrack.config import Settings

ROOT = Path(__file__).resolve().parent.parent
ADMIN_URL = os.environ.get(
    "TEST_ADMIN_DATABASE_URL",
    "postgresql+psycopg://hiretrack_owner:local-dev-only@127.0.0.1:5433/postgres",
)
API_LOGIN = ("hiretrack_api", "local-dev-only")


@pytest.fixture(scope="session")
def database_name(worker_id: str) -> Iterator[str]:
    name = f"hiretrack_test_{worker_id}"
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    # Roles are cluster-wide, so parallel workers would race to create them.
    with admin.connect() as conn:
        conn.execute(text("SELECT pg_advisory_lock(3)"))
        conn.execute(text((ROOT / "infra/local/app-role.sql").read_text()))
        conn.execute(text("SELECT pg_advisory_unlock(3)"))
    yield name
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()


@pytest.fixture(scope="session")
def owner_url(database_name: str) -> str:
    return make_url(ADMIN_URL).set(database=database_name).render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def migrated(owner_url: str) -> str:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", owner_url.replace("%", "%%"))
    command.upgrade(config, "head")
    return owner_url


@pytest.fixture(scope="session")
def api_engine(migrated: str) -> Iterator[Engine]:
    user, password = API_LOGIN
    url = make_url(migrated).set(username=user, password=password)
    engine = create_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def owner_engine(migrated: str) -> Iterator[Engine]:
    engine = create_engine(migrated)
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(api_engine: Engine, owner_engine: Engine) -> Iterator[sessionmaker[Session]]:
    yield sessionmaker(api_engine, expire_on_commit=False)
    with owner_engine.begin() as conn:
        conn.execute(text("TRUNCATE users CASCADE"))


TEST_SECRET = "test-only-secret-that-is-long-enough-for-hs256"


@pytest.fixture
def client(api_engine: Engine, session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    settings = Settings(
        database_url=api_engine.url.render_as_string(hide_password=False),
        api_token_secret=TEST_SECRET,
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def bearer(email: str, *, lifetime: int = 60, secret: str = TEST_SECRET) -> dict[str, str]:
    now = int(time.time())
    token = jwt.encode(
        {"email": email, "aud": "hiretrack-api", "iat": now, "exp": now + lifetime},
        secret,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def alice() -> dict[str, str]:
    return bearer("alice@example.com")


@pytest.fixture
def bob() -> dict[str, str]:
    return bearer("bob@example.com")
