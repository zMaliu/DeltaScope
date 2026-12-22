from typing import Any, Tuple

from flask import Blueprint, request, send_from_directory

from app.core.auth import auth_required
from app.core.http import ok
from app.modules.media.schemas import UploadResponse
from app.modules.media.service import MediaService


def create_blueprints(service: MediaService) -> Tuple[Blueprint, Blueprint]:
    api_bp = Blueprint("media_api", __name__, url_prefix="/api/common")
    files_bp = Blueprint("media_files", __name__)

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
