from __future__ import annotations

import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, Request, UploadFile, status

from app.core.config import settings


ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_IMAGE_CONTENT_TYPES = {'image/jpeg', 'image/png', 'image/webp'}


def absolute_media_url(request: Request, path: str | None) -> str | None:
    if not path:
        return None
    base = str(request.base_url).rstrip('/')
    return f'{base}{settings.media_url}/{path.lstrip("/")}'


def _normalize_ext(filename: str, content_type: str) -> str:
    ext = Path(filename or '').suffix.lower()
    if ext in ALLOWED_IMAGE_EXTENSIONS:
        return ext
    if content_type == 'image/png':
        return '.png'
    if content_type == 'image/webp':
        return '.webp'
    return '.jpg'


def save_image_file(upload_file: UploadFile, target_dir: Path) -> tuple[Path, int, str]:
    content_type = upload_file.content_type or ''
    if content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Only JPG, PNG and WEBP images are allowed')

    target_dir.mkdir(parents=True, exist_ok=True)
    ext = _normalize_ext(upload_file.filename or '', content_type)
    filename = f'{uuid4().hex}{ext}'
    target_path = target_dir / filename

    upload_file.file.seek(0)
    with target_path.open('wb') as buffer:
        shutil.copyfileobj(upload_file.file, buffer)

    size = target_path.stat().st_size
    return target_path, size, content_type


def remove_local_file(path: Path) -> None:
    try:
        if path.exists() and path.is_file():
            path.unlink()
    except OSError:
        pass
