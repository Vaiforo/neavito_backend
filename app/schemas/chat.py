from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.listing import ListingCardResponse


class ChatUserResponse(BaseModel):
    id: int
    username: str | None
    avatar_url: str | None


class MessageResponse(BaseModel):
    id: int
    chat_id: int
    sender_id: int
    text: str
    created_at: datetime
    is_read: bool
    read_at: datetime | None


class MessageCreateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class ChatListItemResponse(BaseModel):
    id: int
    listing: ListingCardResponse
    other_user: ChatUserResponse
    last_message: MessageResponse | None
    unread_count: int
    updated_at: datetime


class ChatDetailResponse(BaseModel):
    id: int
    listing: ListingCardResponse
    buyer: ChatUserResponse
    seller: ChatUserResponse
    unread_count: int
    created_at: datetime
    updated_at: datetime


class ReadMessagesResponse(BaseModel):
    updated_count: int
