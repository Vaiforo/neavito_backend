from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.security import hash_password, verify_password
from app.models.listing import Listing, ListingStatus
from app.models.uploaded_file import UploadedFile, UploadedFilePurpose
from app.models.user import User
from app.schemas.common import BasicMessageResponse, PaginatedResponse
from app.schemas.listing import ListingCardResponse, ListingSort
from app.schemas.profile import ChangePasswordRequest, MeResponse, ProfileUpdateRequest
from app.services.listings import build_listing_query, paginate_query, serialize_listing_cards
from app.utils.media import remove_local_file, save_image_file
from app.utils.pagination import sanitize_limit, sanitize_page
from app.utils.serializers import is_profile_complete, serialize_profile

router = APIRouter()


@router.get('/me', response_model=MeResponse)
def get_me(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    active_count = db.query(Listing).filter(
        Listing.owner_id == current_user.id,
        Listing.deleted_at.is_(None),
        Listing.status == ListingStatus.active,
    ).count()
    sold_count = db.query(Listing).filter(
        Listing.owner_id == current_user.id,
        Listing.deleted_at.is_(None),
        Listing.status == ListingStatus.sold,
    ).count()
    return {
        'id': current_user.id,
        'email': current_user.email,
        'profile': serialize_profile(current_user.profile, request),
        'items_count_active': active_count,
        'items_count_sold': sold_count,
    }


@router.patch('/me/profile', response_model=MeResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = current_user.profile

    if payload.email and payload.email.lower() != current_user.email:
        exists = db.query(User).filter(User.email == payload.email.lower(), User.id != current_user.id).first()
        if exists:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail='Email already in use')
        current_user.email = payload.email.lower()

    if payload.username is not None:
        profile.username = payload.username.strip() or None
    if payload.city is not None:
        profile.city = payload.city.strip() or None
    if payload.address is not None:
        profile.address = payload.address.strip() or None
    if payload.about is not None:
        profile.about = payload.about.strip() or None

    if payload.avatar_upload_id:
        upload = (
            db.query(UploadedFile)
            .filter(
                UploadedFile.id == payload.avatar_upload_id,
                UploadedFile.owner_id == current_user.id,
                UploadedFile.purpose == UploadedFilePurpose.avatar,
                UploadedFile.consumed_at.is_(None),
            )
            .first()
        )
        if not upload:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Avatar upload not found')
        source = settings.media_root / upload.file_path
        if not source.exists():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Avatar file not found on disk')
        target_dir = settings.avatars_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        ext = source.suffix or '.jpg'
        target = target_dir / f'user_{current_user.id}{ext}'
        if profile.avatar_path:
            remove_local_file(settings.media_root / profile.avatar_path)
        source.replace(target)
        profile.avatar_path = target.relative_to(settings.media_root).as_posix()
        from app.core.security import utcnow
        upload.consumed_at = utcnow()

    db.commit()
    db.refresh(current_user)
    active_count = db.query(Listing).filter(Listing.owner_id == current_user.id, Listing.deleted_at.is_(None), Listing.status == ListingStatus.active).count()
    sold_count = db.query(Listing).filter(Listing.owner_id == current_user.id, Listing.deleted_at.is_(None), Listing.status == ListingStatus.sold).count()
    return {
        'id': current_user.id,
        'email': current_user.email,
        'profile': serialize_profile(current_user.profile, request),
        'items_count_active': active_count,
        'items_count_sold': sold_count,
    }


@router.patch('/me/password', response_model=BasicMessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Current password is incorrect')
    if payload.password != payload.password_confirm:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Passwords do not match')
    current_user.password_hash = hash_password(payload.password)
    db.commit()
    return {'message': 'Password updated successfully'}


@router.post('/me/avatar', response_model=BasicMessageResponse)
def upload_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_path, _, _ = save_image_file(file, settings.avatars_dir)
    profile = current_user.profile
    if profile.avatar_path:
        remove_local_file(settings.media_root / profile.avatar_path)
    profile.avatar_path = target_path.relative_to(settings.media_root).as_posix()
    db.commit()
    return {'message': 'Avatar uploaded successfully'}


@router.get('/me/listings', response_model=PaginatedResponse[ListingCardResponse])
def my_listings(
    request: Request,
    page: int = 1,
    limit: int = settings.default_page_size,
    status_value: ListingStatus | None = Query(default=None, alias='status'),
    search: str | None = None,
    category_id: int | None = None,
    sort: ListingSort = ListingSort.newest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    page = sanitize_page(page)
    limit = sanitize_limit(limit)
    query = build_listing_query(
        db,
        current_user,
        own_only=True,
        status_value=status_value,
        search=search,
        category_id=category_id,
        sort=sort,
    )
    listings, meta = paginate_query(query, page, limit)
    return {'items': serialize_listing_cards(db, request, listings, current_user), 'meta': meta}
