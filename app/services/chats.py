from __future__ import annotations

from fastapi import HTTPException, Request, status
from sqlalchemy import desc
from sqlalchemy.orm import Session, selectinload

from app.models.chat import Chat
from app.models.listing import Listing, ListingStatus
from app.models.message import Message
from app.models.user import User
from app.utils.serializers import serialize_chat_detail, serialize_chat_list_item, serialize_message


def get_or_create_chat(db: Session, listing: Listing, buyer: User) -> tuple[Chat, bool]:
    if listing.owner_id == buyer.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Cannot start chat with yourself')
    if listing.status != ListingStatus.active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Chat can be started only for active listings')

    chat = (
        db.query(Chat)
        .filter(Chat.listing_id == listing.id, Chat.buyer_id == buyer.id, Chat.seller_id == listing.owner_id)
        .first()
    )
    if chat:
        return chat, False

    chat = Chat(listing_id=listing.id, buyer_id=buyer.id, seller_id=listing.owner_id)
    db.add(chat)
    db.commit()
    db.refresh(chat)
    return chat, True


def get_chat_for_user(db: Session, chat_id: int, user_id: int) -> Chat:
    chat = (
        db.query(Chat)
        .options(
            selectinload(Chat.listing).selectinload(Listing.photos),
            selectinload(Chat.buyer).selectinload(User.profile),
            selectinload(Chat.seller).selectinload(User.profile),
        )
        .filter(Chat.id == chat_id)
        .first()
    )
    if not chat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Chat not found')
    if user_id not in {chat.buyer_id, chat.seller_id}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='No access to this chat')
    return chat


def get_last_message(db: Session, chat_id: int) -> Message | None:
    return db.query(Message).filter(Message.chat_id == chat_id).order_by(desc(Message.created_at)).first()


def get_unread_count(db: Session, chat_id: int, current_user_id: int) -> int:
    return (
        db.query(Message)
        .filter(Message.chat_id == chat_id, Message.sender_id != current_user_id, Message.is_read.is_(False))
        .count()
    )


def serialize_chat_list(db: Session, request: Request, chats: list[Chat], current_user: User) -> list:
    items = []
    for chat in chats:
        last_message = get_last_message(db, chat.id)
        unread_count = get_unread_count(db, chat.id, current_user.id)
        items.append(serialize_chat_list_item(chat, request, current_user.id, last_message, unread_count))
    return items


def serialize_chat(db: Session, request: Request, chat: Chat, current_user: User):
    unread_count = get_unread_count(db, chat.id, current_user.id)
    return serialize_chat_detail(chat, request, current_user.id, unread_count)


def serialize_messages(messages: list[Message]):
    return [serialize_message(message) for message in messages]
