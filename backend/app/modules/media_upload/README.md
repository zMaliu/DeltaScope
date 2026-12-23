# media_upload · 图片上传与访问模块

> 路径：`backend/app/modules/media_upload/`
> 产品对应：图片上传/访问（题图、作答图片等；产品 v2.0 见 [产品设计与业务规则](../../../../product/product-design.md) 第 5.5.4 节、Q14/Q15）
> 当前状态：MVP 已实现登录用户图片上传、UUID 重命名保存与公开读取；内容校验、作答图片访问控制、保留期为【目标规则】。

## 1. 职责

- 接收已登录用户的 multipart 图片上传（字段 `file`），校验文件存在、大小上限与扩展名白名单；
- 以 UUID hex + 原扩展名保存到 `Settings.uploads_dir`（默认 `backend/uploads`，Docker 为 `/app/uploads` 卷 `uploads_data`）；
- 通过 `/uploads/<path:filename>` 提供静态文件读取。

## 2. 文件地图

| 文件 | 内容 |
|---|---|
| `router.py` | 导出 `media_upload_api`（前缀 `/api/media-upload`：POST `/upload`，需登录）与 `media_upload_files`（无前缀：GET `/uploads/<path:filename>`） |
| `schemas.py` | `UploadResponse{url: str}` |
| `service.py` | `MediaUploadService(settings)`：`uploads_dir` 属性、`save_upload(file, content_length)` |
| 依赖 | 仅 `app.core.config.Settings` 与文件系统；不依赖业务模块，无数据库表，无 `repository.py` |

## 3. HTTP 接口

| 方法 | 路径 | 认证/角色 | 请求 → 响应 |
|---|---|---|---|
| POST | `/api/media-upload/upload` | `@auth_required()`（任意已登录角色） | `multipart/form-data` 字段 `file` → `ok({"url":"/uploads/<uuid><ext>"})` |
| GET | `/uploads/<path:filename>` | 公开（无鉴权） | `send_from_directory(service.uploads_dir, filename)` 返回文件 |

权限：上传要求登录；读取不要求登录/角色。`Flask MAX_CONTENT_LENGTH` 全局限制请求体（默认 5MB），超过由 Flask 处理（413/错误包）；`MAX_UPLOAD_MB` 是业务校验上限。

## 4. 规则与流程

1. `media_upload.router.upload` 取 `request.files.get("file")` 与 `request.content_length or 0` 调 `save_upload`。
2. `save_upload`：`file` 为空 → `ValueError("缺少文件")`；`content_length > max_upload_mb * 1024 * 1024` → `ValueError("文件不能超过 XMB")`；创建 `uploads_dir`；`werkzeug.utils.secure_filename(file.filename or "image.jpg")`，取扩展名（无扩展名默认 `.jpg`），大小写不敏感检查是否在 `allowed_upload_extensions`（默认 `.jpg,.jpeg,.png,.webp`），否则 `ValueError("仅支持 jpg/jpeg/png/webp 图片")`。
3. 最终文件名 `uuid4().hex + ext`，`file.save(save_path)` 保存，返回 `{"url":"/uploads/<final_name>"}`；服务层校验错误 `ValueError` 由全局处理器映射 400。
4. `uploaded_file` 用 Flask `send_from_directory` 读取，防目录穿越；响应经 after_request 添加 `X-Content-Type-Options: nosniff` 等头。

## 5. 配置

- `UPLOADS_DIR`：上传目录；未配置默认 `backend/uploads`；Docker Compose 设为 `/app/uploads` 并挂载 `uploads_data` 卷。
- `MAX_UPLOAD_MB`（默认 5）与 `MAX_CONTENT_LENGTH`（默认 5242880 字节）共同约束上传大小；`ALLOWED_UPLOAD_EXTENSIONS` 可覆盖默认扩展名集合。

## 6. 已知边界与目标

- **仅扩展名校验**：不检查 MIME、文件魔数或解码后是否为真实图片；扩展名可伪造（`secure_filename` 与 UUID 重命名只解决路径/文件名冲突，不验证内容）。
- **读取公开**：`/uploads/<path>` 无需登录，适合公开静态资源但作答图片/题图可能包含个人信息；目标需明确访问范围与保留期（Q15）。
- 无图片压缩/尺寸/病毒扫描/限流/配额按用户限制；`content_length` 依赖请求头，缺失时为 0，文件流真实大小由 Flask `MAX_CONTENT_LENGTH` 兜底；上传失败不会清理已部分写入文件（当前 `file.save` 直接写最终路径）。
- 面向外部 LLM/OCR 发送图片时需脱敏与最小化（产品文档 3.4、Q14）。

## 7. 测试映射

| 测试 | 覆盖内容 |
|---|---|
| `backend/tests/test_media_upload_service.py` | 上传保存与返回 URL、拒绝空文件/超限/非法扩展名、路径安全、HTTP 上传与读取 |
| `backend/tests/test_integration_mysql.py` | 学生上传 → 返回 `/uploads/...` → 客户端读取内容一致 |
| `frontend/tests/services.test.js` | 前端 `media-upload.js` 的上传 URL、Bearer、读取 `data.url` 契约 |

## 8. 相关文档

- [产品设计与业务规则](../../../../product/product-design.md) 第 5.5.4 节 · [图片上传与访问模块详细设计](../../../../product/modules/media-upload.md)
- [后端开发说明](../../../README.md) · [模块索引](../README.md) · [接口契约](../../../../docs/api-contract.md)
