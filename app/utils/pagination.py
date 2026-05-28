from __future__ import annotations

from fastapi import HTTPException, status

from app.core.config import settings


def sanitize_limit(limit: int) -> int:
    if limit < 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='limit must be >= 1')
    return min(limit, settings.max_page_size)


def sanitize_page(page: int) -> int:
    if page < 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='page must be >= 1')
    return page
