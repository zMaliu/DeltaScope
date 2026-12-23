import os
import uuid
from typing import Any, Dict

from werkzeug.utils import secure_filename

from app.core.config import Settings


class MediaUploadService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def uploads_dir(self) -> str:
        return self._settings.uploads_dir

    def save_upload(self, file: Any, content_length: int) -> Dict[str, str]:
        if not file:
            raise ValueError("缺少文件")
        settings = self._settings
        if content_length > settings.max_upload_mb * 1024 * 1024:
            raise ValueError(f"文件不能超过 {settings.max_upload_mb}MB")
        os.makedirs(settings.uploads_dir, exist_ok=True)
        filename = secure_filename(file.filename or "image.jpg")
        ext = os.path.splitext(filename)[1] or ".jpg"
        if ext.lower() not in settings.allowed_upload_extensions:
            raise ValueError("仅支持 jpg/jpeg/png/webp 图片")
        final_name = f"{uuid.uuid4().hex}{ext}"
        save_path = os.path.join(settings.uploads_dir, final_name)
        file.save(save_path)
        return {"url": f"/uploads/{final_name}"}
