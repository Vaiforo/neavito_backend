from __future__ import annotations

from fastapi import Request

from app.models.category import Category
from app.models.chat import Chat
from app.models.listing import Listing, ListingPhoto, ListingStatus
from app.models.message import Message
from app.models.profile import Profile
from app.models.user import User
from app.utils.media import absolute_media_url


def is_profile_complete(profile: Profile | None) -> bool:
    if profile is None:
        return False
    return bool(profile.username and profile.city and profile.address)


def serialize_profile(profile: Profile | None, request: Request) -> dict:
    return {
        'username': profile.username if profile else None,
        'city': profile.city if profile else None,
        'address': profile.address if profile else None,
        'avatar_url': absolute_media_url(request, profile.avatar_path if profile else None),
        'about': profile.about if profile else None,
        'is_profile_complete': is_profile_complete(profile),
    }


def serialize_public_user(user: User, request: Request, active_count: int, sold_count: int) -> dict:
    profile = user.profile
    return {
        'id': user.id,
        'username': profile.username if profile else None,
        'avatar_url': absolute_media_url(request, profile.avatar_path if profile else None),
        'city': profile.city if profile else None,
        'address': profile.address if profile else None,
        'about': profile.about if profile else None,
        'items_count_active': active_count,
        'items_count_sold': sold_count,
    }


def _listing_cover_url(listing: Listing, request: Request) -> str | None:
    if not listing.photos:
        return None
    first = sorted(listing.photos, key=lambda x: x.sort_order)[0]
    return absolute_media_url(request, first.file_path)


def serialize_listing_card(listing: Listing, request: Request, is_favorite: bool = False) -> dict:
    return {
        'id': listing.id,
        'title': listing.title,
        'price': float(listing.price),
        'city': listing.city,
        'address': listing.address,
        'published_at': listing.published_at,
        'cover_photo_url': _listing_cover_url(listing, request),
        'is_favorite': is_favorite,
        'status': listing.status,
    }


def serialize_listing_photo(photo: ListingPhoto, request: Request) -> dict:
    return {
        'id': photo.id,
        'url': absolute_media_url(request, photo.file_path),
        'sort_order': photo.sort_order,
    }


def serialize_listing_detail(listing: Listing, request: Request, *, is_favorite: bool, current_user_id: int | None) -> dict:
    profile = listing.owner.profile
    is_owner = current_user_id == listing.owner_id if current_user_id is not None else False
    can_write_message = current_user_id is not None and not is_owner and listing.status == ListingStatus.active
    return {
        'id': listing.id,
        'title': listing.title,
        'description': listing.description,
        'price': float(listing.price),
        'city': listing.city,
        'address': listing.address,
        'published_at': listing.published_at,
        'status': listing.status,
        'is_favorite': is_favorite,
        'is_owner': is_owner,
        'can_write_message': can_write_message,
        'category': {
            'id': listing.category.id,
            'name': listing.category.name,
            'slug': listing.category.slug,
        },
        'seller': {
            'id': listing.owner.id,
            'username': profile.username if profile else None,
            'avatar_url': absolute_media_url(request, profile.avatar_path if profile else None),
        },
        'photos': [serialize_listing_photo(photo, request) for photo in sorted(listing.photos, key=lambda x: x.sort_order)],
        'created_at': listing.created_at,
        'updated_at': listing.updated_at,
    }


def serialize_chat_user(user: User, request: Request) -> dict:
    return {
        'id': user.id,
        'username': user.profile.username if user.profile else None,
        'avatar_url': absolute_media_url(request, user.profile.avatar_path if user.profile else None),
    }


def serialize_message(message: Message) -> dict:
    return {
        'id': message.id,
        'chat_id': message.chat_id,
        'sender_id': message.sender_id,
        'text': message.text,
        'created_at': message.created_at,
        'is_read': message.is_read,
        'read_at': message.read_at,
    }


def serialize_chat_list_item(chat: Chat, request: Request, current_user_id: int, last_message: Message | None, unread_count: int) -> dict:
    other_user = chat.seller if chat.buyer_id == current_user_id else chat.buyer
    return {
        'id': chat.id,
        'listing': serialize_listing_card(chat.listing, request, is_favorite=False),
        'other_user': serialize_chat_user(other_user, request),
        'last_message': serialize_message(last_message) if last_message else None,
        'unread_count': unread_count,
        'updated_at': chat.updated_at,
    }


def serialize_chat_detail(chat: Chat, request: Request, current_user_id: int, unread_count: int) -> dict:
    return {
        'id': chat.id,
        'listing': serialize_listing_card(chat.listing, request, is_favorite=False),
        'buyer': serialize_chat_user(chat.buyer, request),
        'seller': serialize_chat_user(chat.seller, request),
        'unread_count': unread_count,
        'created_at': chat.created_at,
        'updated_at': chat.updated_at,
    }
