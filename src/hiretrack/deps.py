from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session, sessionmaker

from hiretrack.auth import current_email, user_id_for
from hiretrack.db import tenant_session


def _factory(request: Request) -> sessionmaker[Session]:
    factory: sessionmaker[Session] = request.app.state.session_factory
    return factory


def tenant_db(
    email: Annotated[str, Depends(current_email)],
    factory: Annotated[sessionmaker[Session], Depends(_factory)],
) -> Iterator[Session]:
    user_id = user_id_for(factory, email)
    with tenant_session(factory, user_id) as session:
        session.info["user_id"] = user_id
        yield session


TenantDb = Annotated[Session, Depends(tenant_db)]
