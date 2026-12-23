from io import BytesIO

import pytest
from app.modules.media_upload.service import MediaUploadService
from werkzeug.datastructures import FileStorage


def test_upload_saves_whitelisted_extension_and_returns_public_path(settings):
    service = MediaUploadService(settings)
    file = FileStorage(stream=BytesIO(b"image-bytes"), filename="answer.PNG")
    data = service.save_upload(file, content_length=11)
    url = data["url"]
    assert url.startswith("/uploads/") and url.endswith(".PNG")
    with open(settings.uploads_dir + "/" + url.rsplit("/", 1)[1], "rb") as saved:
        assert saved.read() == b"image-bytes"


def test_upload_rejects_missing_file_oversize_and_unknown_extension(settings):
    service = MediaUploadService(settings)
    with pytest.raises(ValueError, match="缺少文件"):
        service.save_upload(None, 0)
    oversize = FileStorage(stream=BytesIO(b"x"), filename="a.jpg")
    with pytest.raises(ValueError, match="文件不能超过"):
        service.save_upload(oversize, content_length=settings.max_upload_mb * 1024 * 1024 + 1)
    bad = FileStorage(stream=BytesIO(b"x"), filename="shell.exe")
    with pytest.raises(ValueError, match="仅支持"):
        service.save_upload(bad, content_length=1)


def test_upload_http_flow_uses_data_envelope_and_serves_file(client, token_service):
    token = token_service.create_token({"user_id": 1, "role": "student"})
    headers = {"Authorization": "Bearer " + token}
    unauth = client.post(
        "/api/media-upload/upload",
        data={"file": (BytesIO(b"img"), "a.jpg")},
        content_type="multipart/form-data",
    )
    assert unauth.status_code == 401
    response = client.post(
        "/api/media-upload/upload",
        data={"file": (BytesIO(b"img-bytes"), "answer.jpg")},
        content_type="multipart/form-data",
        headers=headers,
    )
    assert response.status_code == 200
    url = response.json["data"]["url"]
    served = client.get(url)
    assert served.status_code == 200
    assert served.data == b"img-bytes"
    missing = client.post(
        "/api/media-upload/upload", data={}, content_type="multipart/form-data", headers=headers
    )
    assert missing.status_code == 400
    assert missing.json == {"code": 400, "message": "缺少文件"}
