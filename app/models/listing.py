import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, utcnow


class ListingStatus(str, enum.Enum):
    draft = 'draft'
    active = 'active'
    sold = 'sold'
    archived = 'archived'


class Listing(Base, TimestampMixin):
    __tablename__ = 'listings'

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey('categories.id', ondelete='RESTRICT'), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[ListingStatus] = mapped_column(Enum(ListingStatus, name='listing_status'), default=ListingStatus.active, nullable=False, index=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    owner = relationship('User', back_populates='listings')
    category = relationship('Category', back_populates='listings')
    photos = relationship('ListingPhoto', back_populates='listing', cascade='all, delete-orphan', order_by='ListingPhoto.sort_order')
    favorited_by = relationship('Favorite', back_populates='listing', cascade='all, delete-orphan')
    chats = relationship('Chat', back_populates='listing')

    def ensure_published_at(self) -> None:
        if self.status == ListingStatus.active and self.published_at is None:
            self.published_at = utcnow()


class ListingPhoto(Base):
    __tablename__ = 'listing_photos'

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey('listings.id', ondelete='CASCADE'), nullable=False, index=True)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    sort_order: Mapped[int] = mapped_column(default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    listing = relationship('Listing', back_populates='photos')
