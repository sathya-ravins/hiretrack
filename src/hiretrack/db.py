import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker


def make_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5)


@contextmanager
def tenant_session(factory: sessionmaker[Session], user_id: uuid.UUID) -> Iterator[Session]:
    """A transaction in which row-level security sees only this user's rows.

    set_config(..., true) is transaction-local, so the setting cannot leak to the
    next request that borrows the same pooled connection.
    """
    with factory.begin() as session:
        session.execute(
            text("SELECT set_config('app.user_id', :user_id, true)"), {"user_id": str(user_id)}
        )
        yield session
