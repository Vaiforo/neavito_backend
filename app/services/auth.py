from __future__ import annotations

from datetime import timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import create_access_token, create_refresh_token, utcnow
from app.models.profile import Profile
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import AuthUserResponse, TokenPairResponse
from app.utils.serializers import is_profile_complete


def _as_utc(dt):
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def issue_token_pair(db: Session, user: User) -> TokenPairResponse:
    access_token = create_access_token(user.id)
    refresh_token, jti, expires_at = create_refresh_token(user.id)
    db.add(RefreshToken(user_id=user.id, jti=jti, expires_at=expires_at))
    db.commit()
    return TokenPairResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=AuthUserResponse(
            id=user.id,
            email=user.email,
            is_profile_complete=is_profile_complete(user.profile),
        ),
    )


def revoke_refresh_token(db: Session, jti: str) -> None:
    record = db.query(RefreshToken).filter(RefreshToken.jti == jti).first()
    if record and record.revoked_at is None:
        record.revoked_at = utcnow()
        db.commit()


def validate_refresh_token(db: Session, user_id: int, jti: str) -> RefreshToken:
    record = (
        db.query(RefreshToken)
        .filter(RefreshToken.user_id == user_id, RefreshToken.jti == jti)
        .first()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Refresh token not found')
    if record.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Refresh token revoked')
    if _as_utc(record.expires_at) <= utcnow():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Refresh token expired')
    return record
