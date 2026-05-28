from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import HTTPException, Request, UploadFile, status
from sqlalchemy import asc, desc, func, or_
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.security import utcnow
from app.models.category import Category
from app.models.favorite import Favorite
from app.models.listing import Listing, ListingPhoto, ListingStatus
from app.models.uploaded_file import UploadedFile, UploadedFilePurpose
from app.models.user import User
from app.schemas.common import PaginationMeta
from app.schemas.listing import ListingSort
from app.utils.media import absolute_media_url, remove_local_file, save_image_file
from app.utils.serializers import serialize_listing_card, serialize_listing_detail


def validate_category_exists(db: Session, category_id: int) -> Category:
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Category not found')
    return category


_ALLOWED_PUBLIC_STATUSES = {ListingStatus.active, ListingStatus.sold}


def build_listing_query(
    db: Session,
    viewer: Optional[User],
    *,
    search: Optional[str] = None,
    category_id: Optional[int] = None,
    seller_id: Optional[int] = None,
    status_value: Optional[ListingStatus] = None,
    sort: ListingSort = ListingSort.newest,
    favorites_only: bool = False,
    own_only: bool = False,
):
    query = db.query(Listing).filter(Listing.deleted_at.is_(None))

    if favorites_only:
        if viewer is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Authentication required')
        query = query.join(Favorite, Favorite.listing_id == Listing.id).filter(Favorite.user_id == viewer.id)

    if own_only:
        if viewer is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Authentication required')
        query = query.filter(Listing.owner_id == viewer.id)
    elif seller_id is not None:
        query = query.filter(Listing.owner_id == seller_id)

    owner_view = viewer is not None and (own_only or (seller_id is not None and viewer.id == seller_id))
    if status_value is not None:
        if not owner_view and status_value not in _ALLOWED_PUBLIC_STATUSES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='This status is not public')
        query = query.filter(Listing.status == status_value)
    else:
        if not owner_view:
            query = query.filter(Listing.status == ListingStatus.active)

    if category_id is not None:
        query = query.filter(Listing.category_id == category_id)

    if search:
        pattern = f'%{search.strip()}%'
        query = query.filter(
            or_(
                Listing.title.ilike(pattern),
                Listing.description.ilike(pattern),
                Listing.city.ilike(pattern),
                Listing.address.ilike(pattern),
            )
        )

    if sort == ListingSort.newest:
        query = query.order_by(desc(Listing.published_at), desc(Listing.created_at))
    elif sort == ListingSort.oldest:
        query = query.order_by(asc(Listing.published_at), asc(Listing.created_at))
    elif sort == ListingSort.price_asc:
        query = query.order_by(asc(Listing.price), desc(Listing.created_at))
    elif sort == ListingSort.price_desc:
        query = query.order_by(desc(Listing.price), desc(Listing.created_at))

    return query.options(
        selectinload(Listing.photos),
        selectinload(Listing.owner).selectinload(User.profile),
        selectinload(Listing.category),
    )


def paginate_query(query, page: int, limit: int) -> tuple[list, PaginationMeta]:
    total = query.order_by(None).count()
    pages = max((total + limit - 1) // limit, 1) if total else 0
    items = query.offset((page - 1) * limit).limit(limit).all()
    return items, PaginationMeta(page=page, limit=limit, total=total, pages=pages)


def favorite_ids_for_listings(db: Session, user: Optional[User], listing_ids: list[int]) -> set[int]:
    if user is None or not listing_ids:
        return set()
    rows = (
        db.query(Favorite.listing_id)
        .filter(Favorite.user_id == user.id, Favorite.listing_id.in_(listing_ids))
        .all()
    )
    return {row[0] for row in rows}


def serialize_listing_cards(db: Session, request: Request, listings: list[Listing], viewer: Optional[User]) -> list:
    favorite_ids = favorite_ids_for_listings(db, viewer, [item.id for item in listings])
    return [serialize_listing_card(item, request, is_favorite=item.id in favorite_ids) for item in listings]


def get_listing_or_404(db: Session, listing_id: int) -> Listing:
    listing = (
        db.query(Listing)
        .options(
            selectinload(Listing.photos),
            selectinload(Listing.owner).selectinload(User.profile),
            selectinload(Listing.category),
        )
        .filter(Listing.id == listing_id, Listing.deleted_at.is_(None))
        .first()
    )
    if not listing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Listing not found')
    return listing


def ensure_listing_visible(listing: Listing, viewer: Optional[User]) -> None:
    is_owner = viewer is not None and viewer.id == listing.owner_id
    if listing.status in {ListingStatus.draft, ListingStatus.archived} and not is_owner:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Listing not found')


def serialize_single_listing(db: Session, request: Request, listing: Listing, viewer: Optional[User]):
    favorite_ids = favorite_ids_for_listings(db, viewer, [listing.id])
    return serialize_listing_detail(
        listing,
        request,
        is_favorite=listing.id in favorite_ids,
        current_user_id=viewer.id if viewer else None,
    )


def _listing_dir(listing_id: int) -> Path:
    path = settings.listings_dir / str(listing_id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def attach_uploaded_files_to_listing(db: Session, listing: Listing, owner_id: int, upload_ids: list[str]) -> None:
    if not upload_ids:
        return
    uploads = (
        db.query(UploadedFile)
        .filter(
            UploadedFile.id.in_(upload_ids),
            UploadedFile.owner_id == owner_id,
            UploadedFile.purpose == UploadedFilePurpose.listing,
            UploadedFile.consumed_at.is_(None),
        )
        .all()
    )
    if len(uploads) != len(set(upload_ids)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Some uploads are invalid or already used')

    next_order = max([photo.sort_order for photo in listing.photos], default=0) + 1
    target_dir = _listing_dir(listing.id)

    for upload in uploads:
        source = settings.media_root / upload.file_path
        if not source.exists():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Uploaded file is missing on disk')
        ext = source.suffix or '.jpg'
        target_name = f'{uuid4().hex}{ext}'
        target = target_dir / target_name
        shutil.move(str(source), str(target))
        relative_path = target.relative_to(settings.media_root).as_posix()
        db.add(ListingPhoto(listing_id=listing.id, file_path=relative_path, sort_order=next_order))
        upload.consumed_at = utcnow()
        next_order += 1


def add_direct_photos_to_listing(db: Session, listing: Listing, files: list[UploadFile]) -> list[ListingPhoto]:
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='No files uploaded')
    target_dir = _listing_dir(listing.id)
    next_order = max([photo.sort_order for photo in listing.photos], default=0) + 1
    created: list[ListingPhoto] = []
    for file in files:
        relative_path, _, _ = save_image_file(file, target_dir)
        photo = ListingPhoto(
            listing_id=listing.id,
            file_path=relative_path.relative_to(settings.media_root).as_posix(),
            sort_order=next_order,
        )
        db.add(photo)
        created.append(photo)
        next_order += 1
    db.flush()
    return created


def delete_listing_photo(photo: ListingPhoto) -> None:
    remove_local_file(settings.media_root / photo.file_path)


def apply_listing_update_photos(db: Session, listing: Listing, upload_ids: list[str] | None, remove_photo_ids: list[int] | None, photo_order: list[int] | None) -> None:
    if remove_photo_ids:
        to_delete = [photo for photo in listing.photos if photo.id in remove_photo_ids]
        for photo in to_delete:
            delete_listing_photo(photo)
            db.delete(photo)
        db.flush()

    if upload_ids:
        attach_uploaded_files_to_listing(db, listing, listing.owner_id, upload_ids)
        db.flush()

    if photo_order:
        photo_map = {photo.id: photo for photo in listing.photos}
        order = 1
        for photo_id in photo_order:
            photo = photo_map.get(photo_id)
            if photo:
                photo.sort_order = order
                order += 1
        for photo in sorted(listing.photos, key=lambda x: x.id):
            if photo.id not in set(photo_order):
                photo.sort_order = order
                order += 1
