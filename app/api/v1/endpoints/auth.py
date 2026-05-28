from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.security import TokenError, decode_refresh_token, hash_password, utcnow, verify_password
from app.models.profile import Profile
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import LoginRequest, LogoutRequest, RefreshTokenRequest, RegisterRequest, TokenPairResponse
from app.services.auth import issue_token_pair, validate_refresh_token

router = APIRouter()


@router.post('/register', response_model=TokenPairResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if payload.password != payload.password_confirm:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Passwords do not match')

    exists = db.query(User).filter(User.email == payload.email.lower()).first()
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail='Email already registered')

    user = User(email=payload.email.lower(), password_hash=hash_password(payload.password))
    user.profile = Profile()
    db.add(user)
    db.commit()
    db.refresh(user)
    return issue_token_pair(db, user)


@router.post('/login', response_model=TokenPairResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(selectinload(User.profile))
        .filter(User.email == payload.email.lower(), User.is_active.is_(True))
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid credentials')
    return issue_token_pair(db, user)


@router.post('/refresh', response_model=TokenPairResponse)
def refresh(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    try:
        user_id, jti = decode_refresh_token(payload.refresh_token)
    except TokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    record = validate_refresh_token(db, user_id, jti)
    record.revoked_at = utcnow()

    user = (
        db.query(User)
        .options(selectinload(User.profile))
        .filter(User.id == user_id, User.is_active.is_(True))
        .first()
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='User not found or inactive')

    db.commit()
    return issue_token_pair(db, user)


@router.post('/logout')
def logout(payload: LogoutRequest, db: Session = Depends(get_db)):
    try:
        _, jti = decode_refresh_token(payload.refresh_token)
    except TokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    record = db.query(RefreshToken).filter(RefreshToken.jti == jti).first()
    if record and record.revoked_at is None:
        record.revoked_at = utcnow()
        db.commit()

    return {'message': 'Logged out successfully'}
