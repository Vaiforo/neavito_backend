from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_current_user_optional
from app.core.config import settings
from app.core.database import get_db
from app.core.security import utcnow
from app.models.listing import Listing, ListingPhoto, ListingStatus
from app.models.user import User
from app.schemas.common import BasicMessageResponse, PaginatedResponse
from app.schemas.listing import (
    ChatCreateResponse,
    ListingCardResponse,
    ListingCreateRequest,
    ListingDetailResponse,
    ListingPhotoResponse,
    ListingSort,
    ListingStatusUpdateRequest,
    ListingUpdateRequest,
)
from app.services.chats import get_or_create_chat
from app.services.listings import (
    add_direct_photos_to_listing,
    apply_listing_update_photos,
    attach_uploaded_files_to_listing,
    build_listing_query,
    ensure_listing_visible,
    get_listing_or_404,
    paginate_query,
    serialize_listing_cards,
    serialize_single_listing,
    validate_category_exists,
)
from app.utils.media import absolute_media_url
from app.utils.pagination import sanitize_limit, sanitize_page
from app.utils.serializers import serialize_listing_photo

router = APIRouter()


@router.get('', response_model=PaginatedResponse[ListingCardResponse])
def list_listings(
    request: Request,
    page: int = 1,
    limit: int = settings.default_page_size,
    search: str | None = None,
    category_id: int | None = None,
    seller_id: int | None = None,
    status_value: ListingStatus | None = Query(default=None, alias='status'),
    sort: ListingSort = ListingSort.newest,
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    page = sanitize_page(page)
    limit = sanitize_limit(limit)
    query = build_listing_query(
        db,
        current_user,
        search=search,
        category_id=category_id,
        seller_id=seller_id,
        status_value=status_value,
        sort=sort,
    )
    listings, meta = paginate_query(query, page, limit)
    return {'items': serialize_listing_cards(db, request, listings, current_user), 'meta': meta}


@router.get('/{listing_id}', response_model=ListingDetailResponse)
def get_listing(
    listing_id: int,
    request: Request,
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    listing = get_listing_or_404(db, listing_id)
    ensure_listing_visible(listing, current_user)
    return serialize_single_listing(db, request, listing, current_user)


@router.post('', response_model=ListingDetailResponse, status_code=status.HTTP_201_CREATED)
def create_listing(
    payload: ListingCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_category_exists(db, payload.category_id)
    listing = Listing(
        owner_id=current_user.id,
        category_id=payload.category_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        price=Decimal(str(payload.price)),
        city=payload.city.strip(),
        address=payload.address.strip(),
        status=payload.status,
    )
    listing.ensure_published_at()
    db.add(listing)
    db.commit()
    db.refresh(listing)

    if payload.upload_ids:
        listing = get_listing_or_404(db, listing.id)
        attach_uploaded_files_to_listing(db, listing, current_user.id, payload.upload_ids)
        db.commit()

    listing = get_listing_or_404(db, listing.id)
    return serialize_single_listing(db, request, listing, current_user)


@router.patch('/{listing_id}', response_model=ListingDetailResponse)
def update_listing(
    listing_id: int,
    payload: ListingUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    listing = get_listing_or_404(db, listing_id)
    if listing.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='You can edit only your own listings')

    if payload.category_id is not None:
        validate_category_exists(db, payload.category_id)
        listing.category_id = payload.category_id
    if payload.title is not None:
        listing.title = payload.title.strip()
    if payload.description is not None:
        listing.description = payload.description.strip()
    if payload.price is not None:
        listing.price = Decimal(str(payload.price))
    if payload.city is not None:
        listing.city = payload.city.strip()
    if payload.address is not None:
        listing.address = payload.address.strip()
    if payload.status is not None:
        listing.status = payload.status
        listing.ensure_published_at()

    apply_listing_update_photos(db, listing, payload.upload_ids, payload.remove_photo_ids, payload.photo_order)
    db.commit()
    listing = get_listing_or_404(db, listing.id)
    return serialize_single_listing(db, request, listing, current_user)


@router.delete('/{listing_id}', response_model=BasicMessageResponse)
def delete_listing(
    listing_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    listing = get_listing_or_404(db, listing_id)
    if listing.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='You can delete only your own listings')
    listing.deleted_at = utcnow()
    listing.status = ListingStatus.archived
    db.commit()
    return {'message': 'Listing deleted successfully'}


@router.patch('/{listing_id}/status', response_model=ListingDetailResponse)
def update_listing_status(
    listing_id: int,
    payload: ListingStatusUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    listing = get_listing_or_404(db, listing_id)
    if listing.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='You can change status only for your own listing')
    listing.status = payload.status
    listing.ensure_published_at()
    db.commit()
    listing = get_listing_or_404(db, listing.id)
    return serialize_single_listing(db, request, listing, current_user)


@router.post('/{listing_id}/photos', response_model=list[ListingPhotoResponse], status_code=status.HTTP_201_CREATED)
def upload_listing_photos(
    listing_id: int,
    request: Request,
    files: list[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    listing = get_listing_or_404(db, listing_id)
    if listing.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='You can upload photos only to your own listing')
    photos = add_direct_photos_to_listing(db, listing, files)
    db.commit()
    return [serialize_listing_photo(photo, request) for photo in photos]


@router.delete('/{listing_id}/photos/{photo_id}', response_model=BasicMessageResponse)
def delete_photo(
    listing_id: int,
    photo_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    listing = get_listing_or_404(db, listing_id)
    if listing.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='You can delete photos only from your own listing')
    photo = db.query(ListingPhoto).filter(ListingPhoto.id == photo_id, ListingPhoto.listing_id == listing.id).first()
    if not photo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Photo not found')
    from app.services.listings import delete_listing_photo
    delete_listing_photo(photo)
    db.delete(photo)
    db.commit()
    return {'message': 'Photo deleted successfully'}


@router.post('/{listing_id}/chat', response_model=ChatCreateResponse)
def create_chat_for_listing(
    listing_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    listing = get_listing_or_404(db, listing_id)
    ensure_listing_visible(listing, current_user)
    chat, created = get_or_create_chat(db, listing, current_user)
    return {'chat_id': chat.id, 'created': created}
