from __future__ import annotations

from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.uploaded_file import UploadedFile, UploadedFilePurpose
from app.models.user import User
from app.schemas.upload import UploadedFileResponse
from app.utils.media import absolute_media_url, save_image_file

router = APIRouter()


@router.post('', response_model=list[UploadedFileResponse], status_code=status.HTTP_201_CREATED)
def upload_files(
    request: Request,
    purpose: UploadedFilePurpose,
    files: list[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    folder = settings.temp_dir / purpose.value
    created: list[UploadedFile] = []
    for file in files:
        path, size, content_type = save_image_file(file, folder)
        record = UploadedFile(
            owner_id=current_user.id,
            purpose=purpose,
            file_path=path.relative_to(settings.media_root).as_posix(),
            original_name=file.filename or 'image',
            content_type=content_type,
            size=size,
        )
        db.add(record)
        created.append(record)
    db.commit()
    for item in created:
        db.refresh(item)
    return [
        {
            'id': item.id,
            'purpose': item.purpose,
            'url': absolute_media_url(request, item.file_path),
            'original_name': item.original_name,
            'content_type': item.content_type,
            'size': item.size,
            'created_at': item.created_at,
        }
        for item in created
    ]
