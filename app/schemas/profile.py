from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class ProfileResponse(BaseModel):
    username: str | None
    city: str | None
    address: str | None
    avatar_url: str | None
    about: str | None
    is_profile_complete: bool


class MeResponse(BaseModel):
    id: int
    email: EmailStr
    profile: ProfileResponse
    items_count_active: int
    items_count_sold: int


class ProfileUpdateRequest(BaseModel):
    username: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    address: str | None = Field(default=None, max_length=255)
    about: str | None = Field(default=None, max_length=2000)
    email: EmailStr | None = None
    avatar_upload_id: str | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=8, max_length=128)
    password: str = Field(min_length=8, max_length=128)
    password_confirm: str = Field(min_length=8, max_length=128)


class PublicUserResponse(BaseModel):
    id: int
    username: str | None
    avatar_url: str | None
    city: str | None
    address: str | None
    about: str | None
    items_count_active: int
    items_count_sold: int
