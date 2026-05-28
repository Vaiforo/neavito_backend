from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Favorite(Base, TimestampMixin):
    __tablename__ = 'favorites'
    __table_args__ = (UniqueConstraint('user_id', 'listing_id', name='uq_favorite_user_listing'),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey('listings.id', ondelete='CASCADE'), nullable=False, index=True)

    user = relationship('User', back_populates='favorites')
    listing = relationship('Listing', back_populates='favorited_by')
