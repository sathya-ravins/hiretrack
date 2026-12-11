"""Request authentication.

The web app owns the sign-in (Auth.js locally, Cognito in AWS). For each call to this
API its server signs a short-lived HS256 token with the shared secret; this module
verifies it and maps the email to a user row. Browsers never hold this token.
"""

import uuid
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from hiretrack.config import Settings, get_settings
from hiretrack.models import User

bearer = HTTPBearer(auto_error=False)
# Tokens are minted per request, so a leaked one is only useful for a few minutes.
MAX_TOKEN_AGE_SECONDS = 300


def verify_token(token: str, settings: Settings) -> str:
    """Return the verified email, or raise 401."""
    if not settings.api_token_secret:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "authentication is not configured")
    try:
        claims = jwt.decode(
            token,
            settings.api_token_secret,
            algorithms=["HS256"],
            audience=settings.auth_audience,
            options={"require": ["exp", "iat", "email"]},
        )
    except jwt.InvalidTokenError as error:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token") from error
    if claims["exp"] - claims["iat"] > MAX_TOKEN_AGE_SECONDS:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token lifetime too long")
    email = claims["email"]
    if not isinstance(email, str) or "@" not in email:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token")
    return email.lower()


def user_id_for(factory: sessionmaker[Session], email: str) -> uuid.UUID:
    with factory.begin() as session:
        existing = session.scalar(select(User.id).where(User.email == email))
        if existing is not None:
            return existing
        # Two first requests from the same new user can race; DO NOTHING plus a
        # re-read gives both the same row.
        session.execute(insert(User).values(email=email).on_conflict_do_nothing())
        return session.scalars(select(User.id).where(User.email == email)).one()


def current_email(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> str:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    return verify_token(credentials.credentials, settings)
