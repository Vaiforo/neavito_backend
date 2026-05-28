from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from app.models.listing import ListingStatus


class ListingSort(str, Enum):
    newest = 'newest'
    oldest = 'oldest'
    price_asc = 'price_asc'
    price_desc = 'price_desc'


class ListingPhotoResponse(BaseModel):
    id: int
    url: str
    sort_order: int


class ListingSellerResponse(BaseModel):
    id: int
    username: str | None
    avatar_url: str | None


class ListingCategoryResponse(BaseModel):
    id: int
    name: str
    slug: str


class ListingCardResponse(BaseModel):
    id: int
    title: str
    price: float
    city: str
    address: str
    published_at: datetime | None
    cover_photo_url: str | None
    is_favorite: bool
    status: ListingStatus


class ListingDetailResponse(BaseModel):
    id: int
    title: str
    description: str
    price: float
    city: str
    address: str
    published_at: datetime | None
    status: ListingStatus
    is_favorite: bool
    is_owner: bool
    can_write_message: bool
    category: ListingCategoryResponse
    seller: ListingSellerResponse
    photos: list[ListingPhotoResponse]
    created_at: datetime
    updated_at: datetime


class ListingCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    description: str = Field(min_length=2, max_length=5000)
    price: float = Field(ge=0)
    city: str = Field(min_length=1, max_length=120)
    address: str = Field(min_length=1, max_length=255)
    category_id: int
    status: ListingStatus = ListingStatus.active
    upload_ids: list[str] | None = None


class ListingUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, min_length=2, max_length=5000)
    price: float | None = Field(default=None, ge=0)
    city: str | None = Field(default=None, min_length=1, max_length=120)
    address: str | None = Field(default=None, min_length=1, max_length=255)
    category_id: int | None = None
    status: ListingStatus | None = None
    upload_ids: list[str] | None = None
    remove_photo_ids: list[int] | None = None
    photo_order: list[int] | None = None


class ListingStatusUpdateRequest(BaseModel):
    status: ListingStatus


class ChatCreateResponse(BaseModel):
    chat_id: int
    created: bool
