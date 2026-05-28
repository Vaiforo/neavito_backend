from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.models.uploaded_file import UploadedFilePurpose


class UploadedFileResponse(BaseModel):
    id: str
    purpose: UploadedFilePurpose
    url: str
    original_name: str
    content_type: str
    size: int
    created_at: datetime
