from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.favorite import Favorite
from app.models.listing import Listing, ListingStatus
from app.models.user import User
from app.schemas.common import BasicMessageResponse, PaginatedResponse
from app.schemas.listing import ListingCardResponse, ListingSort
from app.services.listings import build_listing_query, get_listing_or_404, paginate_query, serialize_listing_cards
from app.utils.pagination import sanitize_limit, sanitize_page

router = APIRouter()


@router.get('', response_model=PaginatedResponse[ListingCardResponse])
def get_favorites(
    request: Request,
    page: int = 1,
    limit: int = settings.default_page_size,
    search: str | None = None,
    category_id: int | None = None,
    sort: ListingSort = ListingSort.newest,
    status_value: ListingStatus | None = Query(default=None, alias='status'),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    page = sanitize_page(page)
    limit = sanitize_limit(limit)
    query = build_listing_query(
        db,
        current_user,
        search=search,
        category_id=category_id,
        status_value=status_value,
        sort=sort,
        favorites_only=True,
    )
    listings, meta = paginate_query(query, page, limit)
    return {'items': serialize_listing_cards(db, request, listings, current_user), 'meta': meta}


@router.post('/{listing_id}', response_model=BasicMessageResponse, status_code=status.HTTP_201_CREATED)
def add_to_favorites(
    listing_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    listing = get_listing_or_404(db, listing_id)
    if listing.owner_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Your own listing cannot be added to favorites')
    exists = db.query(Favorite).filter(Favorite.user_id == current_user.id, Favorite.listing_id == listing.id).first()
    if exists:
        return {'message': 'Listing already in favorites'}
    db.add(Favorite(user_id=current_user.id, listing_id=listing.id))
    db.commit()
    return {'message': 'Listing added to favorites'}


@router.delete('/{listing_id}', response_model=BasicMessageResponse)
def remove_from_favorites(
    listing_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    favorite = db.query(Favorite).filter(Favorite.user_id == current_user.id, Favorite.listing_id == listing_id).first()
    if not favorite:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Favorite not found')
    db.delete(favorite)
    db.commit()
    return {'message': 'Listing removed from favorites'}
