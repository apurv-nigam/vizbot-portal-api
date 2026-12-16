from dataclasses import dataclass
from uuid import UUID

import httpx
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_db

bearer_scheme = HTTPBearer()

_jwks_cache: dict | None = None


async def _get_jwks(domain: str) -> dict:
    global _jwks_cache
    if _jwks_cache is None:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"https://{domain}/.well-known/jwks.json")
            resp.raise_for_status()
            _jwks_cache = resp.json()
    return _jwks_cache


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> dict:
    token = credentials.credentials
    jwks = await _get_jwks(settings.auth0_domain)

    try:
        unverified_header = jwt.get_unverified_header(token)
    except jwt.DecodeError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")

    rsa_key = {}
    for key in jwks.get("keys", []):
        if key["kid"] == unverified_header.get("kid"):
            rsa_key = key
            break

    if not rsa_key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unable to find signing key")

    try:
        payload = jwt.decode(
            token,
            jwt.algorithms.RSAAlgorithm.from_jwk(rsa_key),
            algorithms=["RS256"],
            audience=settings.auth0_audience,
            issuer=f"https://{settings.auth0_domain}/",
            # Allow for small clock differences with Auth0; without this a token used
            # within a second or two of being issued fails the iat check on a slow clock.
            leeway=30,
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")

    return payload


@dataclass
class UserContext:
    user_id: UUID
    auth0_id: str
    org_id: UUID | None
    role: str | None


async def get_user_context(
    payload: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserContext:
    from app.users.models import OrgMember, User

    auth0_id = payload["sub"]

    result = await db.execute(select(User).where(User.auth0_id == auth0_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "User not synced. Call POST /auth/sync first.")

    result = await db.execute(
        select(OrgMember).where(OrgMember.user_id == user.id).limit(1)
    )
    membership = result.scalar_one_or_none()

    return UserContext(
        user_id=user.id,
        auth0_id=auth0_id,
        org_id=membership.org_id if membership else None,
        role=membership.role if membership else None,
    )
