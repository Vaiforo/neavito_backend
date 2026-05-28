from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings


pwd_context = CryptContext(schemes=['pbkdf2_sha256'], deprecated='auto')
ALGORITHM = 'HS256'


class TokenError(Exception):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(user_id: int) -> str:
    now = utcnow()
    payload = {
        'sub': str(user_id),
        'type': 'access',
        'iat': int(now.timestamp()),
        'exp': int((now + timedelta(minutes=settings.access_token_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def create_refresh_token(user_id: int) -> tuple[str, str, datetime]:
    now = utcnow()
    jti = str(uuid4())
    expires_at = now + timedelta(days=settings.refresh_token_expire_days)
    payload = {
        'sub': str(user_id),
        'jti': jti,
        'type': 'refresh',
        'iat': int(now.timestamp()),
        'exp': int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)
    return token, jti, expires_at


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise TokenError('Invalid or expired token') from exc


def decode_access_token(token: str) -> int:
    payload = decode_token(token)
    if payload.get('type') != 'access':
        raise TokenError('Invalid access token')
    sub = payload.get('sub')
    if not sub:
        raise TokenError('Invalid access token payload')
    return int(sub)


def decode_refresh_token(token: str) -> tuple[int, str]:
    payload = decode_token(token)
    if payload.get('type') != 'refresh':
        raise TokenError('Invalid refresh token')
    sub = payload.get('sub')
    jti = payload.get('jti')
    if not sub or not jti:
        raise TokenError('Invalid refresh token payload')
    return int(sub), str(jti)
