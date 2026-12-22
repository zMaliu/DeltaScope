# media 媒体上传与访问模块

职责：登录用户上传图片的校验与保存、`/uploads/<filename>` 静态文件读取。

- 拥有数据：文件系统中的 `UPLOADS_DIR`（Docker 卷 `uploads_data`），无数据库表。
- 内部文件：`router.py` 导出 `/api/common/upload` 与 `/uploads/<path>` 蓝图；`schemas.py::UploadResponse`；`service.py::MediaService(settings)`。
- 规则：multipart 字段 `file`；扩展名白名单 `.jpg/.jpeg/.png/.webp`（忽略大小写）；`MAX_UPLOAD_MB` 默认 5MB；`secure_filename` 后 UUID hex 重命名；成功返回 `{"code":0,"data":{"url":"/uploads/<name>"}}`。
- 配置来自注入的 Settings，不读取全局环境；不依赖业务模块。
- 测试：`tests/test_media_service.py`（保存、拒绝路径与 HTTP 上传/读取）。
