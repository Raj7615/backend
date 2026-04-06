from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.firebase import FirebaseConfigurationError, verify_firebase_id_token
from app.db.session import get_db
from app.models import Farm, FarmMember, FarmMemberRole, User


DbSession = Annotated[Session, Depends(get_db)]


@dataclass(slots=True)
class FirebaseIdentity:
    uid: str
    email: str | None = None
    name: str | None = None
    phone_number: str | None = None
    claims: dict[str, Any] | None = None
    source: str = "bearer"


def _extract_bearer_token(authorization: str) -> str:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization must be Bearer <Firebase ID token>",
        )
    return token.strip()


def _firebase_http_exception(exc: Exception) -> HTTPException:
    error_name = exc.__class__.__name__
    if error_name == "ExpiredIdTokenError":
        detail = "Expired Firebase ID token"
        status_code = status.HTTP_401_UNAUTHORIZED
    elif error_name == "RevokedIdTokenError":
        detail = "Revoked Firebase ID token"
        status_code = status.HTTP_401_UNAUTHORIZED
    elif error_name == "CertificateFetchError":
        detail = "Unable to validate Firebase ID token right now"
        status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    else:
        detail = "Invalid Firebase ID token"
        status_code = status.HTTP_401_UNAUTHORIZED

    return HTTPException(status_code=status_code, detail=detail)


def get_firebase_identity(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    x_firebase_uid: Annotated[str | None, Header(alias="X-Firebase-UID")] = None,
) -> FirebaseIdentity:
    if authorization:
        try:
            claims = verify_firebase_id_token(_extract_bearer_token(authorization))
        except FirebaseConfigurationError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(exc),
            ) from exc
        except HTTPException:
            raise
        except Exception as exc:
            raise _firebase_http_exception(exc) from exc

        uid = claims.get("uid") or claims.get("user_id") or claims.get("sub")
        if not uid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Firebase token did not include a user id",
            )

        return FirebaseIdentity(
            uid=uid,
            email=claims.get("email"),
            name=claims.get("name"),
            phone_number=claims.get("phone_number"),
            claims=claims,
            source="bearer",
        )

    if x_firebase_uid and settings.allow_legacy_firebase_uid_header:
        return FirebaseIdentity(uid=x_firebase_uid, source="legacy_header")

    if settings.firebase_auth_configured:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header with a Firebase ID token is required",
        )

    if settings.allow_legacy_firebase_uid_header:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-Firebase-UID header is required",
        )

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Firebase authentication is not configured on the backend",
    )


FirebaseAuth = Annotated[FirebaseIdentity, Depends(get_firebase_identity)]


def get_current_user(
    db: DbSession,
    identity: FirebaseAuth,
) -> User:
    user = db.scalar(select(User).where(User.firebase_uid == identity.uid))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unknown Firebase user. Sync the user first via /auth/sync-user",
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def ensure_farm_access(db: Session, farm_id: str, user_id: str) -> Farm:
    farm = db.get(Farm, farm_id)
    if farm is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found")

    if farm.user_id == user_id:
        return farm

    membership = db.scalar(
        select(FarmMember).where(FarmMember.farm_id == farm_id, FarmMember.user_id == user_id)
    )
    if membership is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Farm access denied")
    return farm


def ensure_farm_write_access(db: Session, farm_id: str, user_id: str) -> Farm:
    farm = ensure_farm_access(db, farm_id, user_id)
    if farm.user_id == user_id:
        return farm

    membership = db.scalar(
        select(FarmMember).where(FarmMember.farm_id == farm_id, FarmMember.user_id == user_id)
    )
    if membership is None or membership.role == FarmMemberRole.VIEWER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Farm write access denied")
    return farm
