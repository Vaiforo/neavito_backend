from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Chat(Base, TimestampMixin):
    __tablename__ = 'chats'
    __table_args__ = (UniqueConstraint('listing_id', 'buyer_id', 'seller_id', name='uq_chat_listing_buyer_seller'),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey('listings.id', ondelete='CASCADE'), nullable=False, index=True)
    buyer_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    seller_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)

    listing = relationship('Listing', back_populates='chats')
    buyer = relationship('User', foreign_keys=[buyer_id], back_populates='buyer_chats')
    seller = relationship('User', foreign_keys=[seller_id], back_populates='seller_chats')
    messages = relationship('Message', back_populates='chat', cascade='all, delete-orphan', order_by='Message.created_at')
