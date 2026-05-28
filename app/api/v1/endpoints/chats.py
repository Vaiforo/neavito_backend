from __future__ import annotations

from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, aliased, selectinload

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.core.security import TokenError, decode_access_token, utcnow
from app.models.chat import Chat
from app.models.listing import Listing
from app.models.message import Message
from app.models.profile import Profile
from app.models.user import User
from app.schemas.chat import ChatDetailResponse, ChatListItemResponse, MessageCreateRequest, MessageResponse, ReadMessagesResponse
from app.schemas.common import PaginatedResponse
from app.services.chats import get_chat_for_user, serialize_chat, serialize_chat_list, serialize_messages
from app.utils.pagination import sanitize_limit, sanitize_page
from app.websocket.manager import chat_manager

router = APIRouter()


@router.get('', response_model=PaginatedResponse[ChatListItemResponse])
def list_chats(
    request: Request,
    page: int = 1,
    limit: int = settings.default_page_size,
    search: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    page = sanitize_page(page)
    limit = sanitize_limit(limit)

    buyer_profile = aliased(Profile)
    seller_profile = aliased(Profile)

    query = (
        db.query(Chat)
        .join(Listing, Listing.id == Chat.listing_id)
        .outerjoin(buyer_profile, buyer_profile.user_id == Chat.buyer_id)
        .outerjoin(seller_profile, seller_profile.user_id == Chat.seller_id)
        .options(
            selectinload(Chat.listing).selectinload(Listing.photos),
            selectinload(Chat.buyer).selectinload(User.profile),
            selectinload(Chat.seller).selectinload(User.profile),
        )
        .filter(or_(Chat.buyer_id == current_user.id, Chat.seller_id == current_user.id))
    )

    if search:
        pattern = f'%{search.strip()}%'
        query = query.filter(
            or_(
                Listing.title.ilike(pattern),
                buyer_profile.username.ilike(pattern),
                seller_profile.username.ilike(pattern),
            )
        )

    query = query.order_by(Chat.updated_at.desc())
    total = query.order_by(None).count()
    items = query.offset((page - 1) * limit).limit(limit).all()
    pages = max((total + limit - 1) // limit, 1) if total else 0

    return {
        'items': serialize_chat_list(db, request, items, current_user),
        'meta': {'page': page, 'limit': limit, 'total': total, 'pages': pages},
    }


@router.get('/{chat_id}', response_model=ChatDetailResponse)
def get_chat(
    chat_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    chat = get_chat_for_user(db, chat_id, current_user.id)
    return serialize_chat(db, request, chat, current_user)


@router.get('/{chat_id}/messages', response_model=PaginatedResponse[MessageResponse])
def get_messages(
    chat_id: int,
    page: int = 1,
    limit: int = settings.default_page_size,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    page = sanitize_page(page)
    limit = sanitize_limit(limit)
    get_chat_for_user(db, chat_id, current_user.id)
    query = db.query(Message).filter(Message.chat_id == chat_id).order_by(Message.created_at.asc())
    total = query.order_by(None).count()
    items = query.offset((page - 1) * limit).limit(limit).all()
    pages = max((total + limit - 1) // limit, 1) if total else 0
    return {'items': serialize_messages(items), 'meta': {'page': page, 'limit': limit, 'total': total, 'pages': pages}}


@router.post('/{chat_id}/messages', response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def send_message(
    chat_id: int,
    payload: MessageCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    chat = get_chat_for_user(db, chat_id, current_user.id)
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Message text cannot be empty')
    message = Message(chat_id=chat.id, sender_id=current_user.id, text=text)
    db.add(message)
    chat.updated_at = utcnow()
    db.commit()
    db.refresh(message)

    payload_out = {
        'type': 'message_created',
        'chat_id': chat.id,
        'message': {
            'id': message.id,
            'chat_id': message.chat_id,
            'sender_id': message.sender_id,
            'text': message.text,
            'created_at': message.created_at.isoformat(),
            'is_read': message.is_read,
            'read_at': None,
        },
    }
    await chat_manager.broadcast(chat.id, payload_out)
    return payload_out['message']


@router.post('/{chat_id}/read', response_model=ReadMessagesResponse)
async def mark_messages_as_read(
    chat_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    chat = get_chat_for_user(db, chat_id, current_user.id)
    unread_messages = (
        db.query(Message)
        .filter(Message.chat_id == chat.id, Message.sender_id != current_user.id, Message.is_read.is_(False))
        .all()
    )
    now = utcnow()
    for message in unread_messages:
        message.is_read = True
        message.read_at = now
    if unread_messages:
        chat.updated_at = now
        db.commit()
        await chat_manager.broadcast(
            chat.id,
            {
                'type': 'messages_read',
                'chat_id': chat.id,
                'reader_id': current_user.id,
                'updated_message_ids': [message.id for message in unread_messages],
                'read_at': now.isoformat(),
            },
        )
    return {'updated_count': len(unread_messages)}


@router.websocket('/ws/chats/{chat_id}')
async def chat_websocket(websocket: WebSocket, chat_id: int, token: str = Query(...)):
    try:
        user_id = decode_access_token(token)
    except TokenError:
        await websocket.close(code=1008)
        return

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
        if not user:
            await websocket.close(code=1008)
            return
        chat = get_chat_for_user(db, chat_id, user.id)
        await chat_manager.connect(chat.id, user.id, websocket)
        await websocket.send_json({'type': 'connected', 'chat_id': chat.id, 'user_id': user.id})

        while True:
            data = await websocket.receive_text()
            if data.lower() == 'ping':
                await websocket.send_json({'type': 'pong', 'chat_id': chat.id})
    except WebSocketDisconnect:
        chat_manager.disconnect(chat_id, user_id)
    except HTTPException:
        await websocket.close(code=1008)
    finally:
        chat_manager.disconnect(chat_id, user_id)
        db.close()
