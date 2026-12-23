from typing import Any, Tuple

from flask import Blueprint, request, send_from_directory

from app.core.auth import auth_required
from app.core.http import ok
from app.modules.media_upload.schemas import UploadResponse
from app.modules.media_upload.service import MediaUploadService


def create_blueprints(service: MediaUploadService) -> Tuple[Blueprint, Blueprint]:
    api_bp = Blueprint("media_upload_api", __name__, url_prefix="/api/media-upload")
    files_bp = Blueprint("media_upload_files", __name__)

    @api_bp.post("/upload")
    @auth_required()
    def upload() -> Any:
        file = request.files.get("file")
        data = service.save_upload(file, request.content_length or 0)
        return ok(UploadResponse(**data).dict())

    @files_bp.get("/uploads/<path:filename>")
    def uploaded_file(filename: str) -> Any:
        return send_from_directory(service.uploads_dir, filename)

    return api_bp, files_bp
