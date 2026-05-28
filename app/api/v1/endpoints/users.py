from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user_optional
from app.core.config import settings
from app.core.database import get_db
from app.models.listing import Listing, ListingStatus
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.listing import ListingCardResponse, ListingSort
from app.schemas.profile import PublicUserResponse
from app.services.listings import build_listing_query, paginate_query, serialize_listing_cards
from app.utils.pagination import sanitize_limit, sanitize_page
from app.utils.serializers import serialize_public_user

router = APIRouter()


@router.get('/{user_id}', response_model=PublicUserResponse)
def public_user_profile(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    user = db.query(User).options(selectinload(User.profile)).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=404, detail='User not found')
    active_count = db.query(Listing).filter(Listing.owner_id == user.id, Listing.deleted_at.is_(None), Listing.status == ListingStatus.active).count()
    sold_count = db.query(Listing).filter(Listing.owner_id == user.id, Listing.deleted_at.is_(None), Listing.status == ListingStatus.sold).count()
    return serialize_public_user(user, request, active_count, sold_count)


@router.get('/{user_id}/listings', response_model=PaginatedResponse[ListingCardResponse])
def public_user_listings(
    user_id: int,
    request: Request,
    page: int = 1,
    limit: int = settings.default_page_size,
    search: str | None = None,
    category_id: int | None = None,
    status_value: ListingStatus | None = Query(default=ListingStatus.active, alias='status'),
    sort: ListingSort = ListingSort.newest,
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    page = sanitize_page(page)
    limit = sanitize_limit(limit)
    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=404, detail='User not found')
    query = build_listing_query(
        db,
        current_user,
        seller_id=user_id,
        search=search,
        category_id=category_id,
        status_value=status_value,
        sort=sort,
    )
    items, meta = paginate_query(query, page, limit)
    return {'items': serialize_listing_cards(db, request, items, current_user), 'meta': meta}
