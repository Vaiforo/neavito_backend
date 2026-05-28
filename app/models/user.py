from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class User(Base, TimestampMixin):
    __tablename__ = 'users'

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    profile = relationship('Profile', back_populates='user', uselist=False, cascade='all, delete-orphan')
    listings = relationship('Listing', back_populates='owner')
    favorites = relationship('Favorite', back_populates='user', cascade='all, delete-orphan')
    refresh_tokens = relationship('RefreshToken', back_populates='user', cascade='all, delete-orphan')
    uploaded_files = relationship('UploadedFile', back_populates='owner', cascade='all, delete-orphan')
    buyer_chats = relationship('Chat', back_populates='buyer', foreign_keys='Chat.buyer_id')
    seller_chats = relationship('Chat', back_populates='seller', foreign_keys='Chat.seller_id')
    messages = relationship('Message', back_populates='sender')
