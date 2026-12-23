# 图片上传与访问 · 产品模块详细设计

> 文档状态：工作稿（MVP 上传/读取已实现；内容校验与访问控制为目标规则）
> 对应总纲：[产品设计与业务规则](../product-design.md) 第 3.4、5.5.4 节
> 代码现状：`backend/app/modules/media_upload/`、前端 `services/media-upload.js` 以及 `pages/student/submit`、`pages/teacher/publish` 的图片上传已实现
> 关联待确认：Q05、Q12、Q14、Q15、Q18

## 1. 模块定位

图片上传与访问是跨场景的公共媒体能力：当前服务于**周题精练的题图与作答图片**（教师上传题目图片 1～9 张，学生上传答卷图片 1～9 张），后续目标服务知识卡/交互研习中的图片输入与 AI OCR 识读。它既是文件存储与访问模块，也是作答证据与个人隐私数据的入口。

- **当前实现**：登录用户 multipart 上传，大小上限与扩展名白名单校验，`secure_filename` 清理后 UUID 重命名保存到 `UPLOADS_DIR`，`/uploads/<name>` 公开读取；前端选择/压缩/上传与多图并发上传。
- **目标**：真实文件内容校验；作答图片访问控制；保留/删除策略；向外部 AI 传输时的脱敏/最小化；上传与统一错误/401 处理。
- **边界**：不负责题目/答卷业务字段校验与权限；`media_upload` 无数据库表，不跟踪文件与业务对象归属关系（当前仅保存 URL 字符串）。

## 2. 场景

| 场景 | 参与方 | 入口/时机 | 说明 |
|---|---|---|---|
| 教师上传题图 | 教师 | 教师发布页“题目图片” | 选择/拍照 1～9 张，逐张上传获得 `/uploads/<uuid>.<ext>` URL，随题目 `image_urls` 提交 |
| 学生上传承答图片 | 学生 | 学生提交页“上传答题图片” | 选择/拍照最多 9 张，可预览/删除；提交时压缩并全部上传后提交答卷 |
| 查看题图/答卷 | 学生/教师 | 首页题目卡、提交页、教师工作台详情 | 前端展示 `BASE_URL + 相对URL` 或远程地址；点击全屏预览 |
| 通用图片上传 | 已登录用户 | `POST /api/media-upload/upload` | 头像等未来场景可复用；当前前端无头像上传控件（资料页仍为 URL 文本字段） |
| 目标：AI OCR/多模态识读 | SuperMath AI | 周题错题整理、交互研习步骤识读 | 读取作答图片进行 OCR/公式识别并记录识别置信度；发送外部模型前脱敏/最小化（Q14） |
| 目标：安全访问与生命周期 | 系统/管理员/学生 | 查看/删除/账号注销 | 作答图片仅本人/授权教师/管理员可访问；过期删除、失败清理、审计与配额（Q15/Q18） |

## 3. 页面/组件大概结构

### 3.1 当前 MVP（无独立页面，嵌入业务页面）

| 位置 | 大概结构 | 行为 |
|---|---|---|
| `pages/teacher/publish`（教师发布页图片区） | “题目图片（最多9张）”标签；已上传图片横向预览（`baseUrl + url`）；未满 9 张时显示“+”上传块 | 点击“+”调 `wx.chooseMedia`（相册/相机，最多补足 9 张）→ 逐张 `uploadFile` 上传 → 追加 `imageUrls`；未上传完成前不能发布；无删除已上传图片按钮（当前） |
| `pages/student/submit`（学生提交页） | “上传答题图片”卡片：已选图片网格（每张可点击预览、右上角“✕”删除）、“添加图片”块（未满 9 张）；底部“提交答案”按钮 | `chooseAndCompressImages(剩余张数)` 选择并压缩（quality=70）；点提交时 `uploadImages` 并发上传全部本地文件得到 URL 数组 → 调提交接口；提交失败 toast 错误；不保存远端草稿 |
| `pages/student/hall`、`pages/teacher/detail` 等展示区 | 题图横滑/答卷图片横滑、点击预览 | 读取业务返回的图片 URL 列表；详情页用 `baseUrl + item` 拼接相对地址 |
| 前端服务 `services/media-upload.js` | `chooseAndCompressImages(count=9)`、`uploadImage(filePath, uploadUrl?)`、`uploadImages(filePaths)`、`uploadFile(filePath)` | 统一封装压缩、Bearer 上传头、`multipart/form-data`、解析 `{code:0,data:{url}}`；`uploadImage` 失败 reject 后端 data 或解析错误 |

### 3.2 目标扩展（规划，Q15）

```text
上传组件（统一）：已选图片网格/预览/删除/失败重试/上传进度/大小与格式提示/隐私说明（用于周题、交互研习等）
作答图片访问：本人/授权教师/管理员按需鉴权读取，非公开地址；过期/删除可审计
```

## 4. 功能详解

### 4.1 流程框架

```text
前端选择图片（wx.chooseMedia：相册/相机，数量=剩余上限）
        │
        ▼
压缩（wx.compressImage，quality=70；学生提交页/选择函数）→ 本地临时文件路径
        │
        ▼
wx.uploadFile：POST {BASE_URL}/api/media-upload/upload，multipart 字段 file，Authorization: Bearer <token>
        │
        ▼
后端 media_upload_api.upload（@auth_required 任意已登录角色）
  → MediaUploadService.save_upload(file, request.content_length or 0)：
     ① 文件存在？ ② content_length ≤ MAX_UPLOAD_MB*1024*1024？ ③ 扩展名白名单（jpg/jpeg/png/webp）？
     ④ secure_filename 清理 → 取扩展名（无扩展名默认 .jpg）→ uuid4().hex + ext
     ⑤ 创建 UPLOADS_DIR → file.save → 返回 {"url":"/uploads/<final_name>"}
        │
        ▼
前端解析 data.code==0 && data.data.url → 得到图片 URL
        │
        ├── 学生提交：全部上传完成 → assessmentService.submitAnswer(questionId, urls) → 写入 submissions.answer_image_urls
        ├── 教师发布：上传完成 → assessmentService.publishQuestion({..., image_urls: urls})
        └── 展示：GET /uploads/<filename>（当前无鉴权，Flask send_from_directory）
```

### 4.2 后端上传与访问规则（已实现）

- **接口 1**：`POST /api/media-upload/upload`，需要任意已登录 Bearer；请求 `multipart/form-data` 字段 `file`；成功统一包 `{"code":0,"data":{"url":"/uploads/<uuid><ext>"}}`。
- **接口 2**：`GET /uploads/<path:filename>`，公开（无鉴权）；`send_from_directory(service.uploads_dir, filename)` 返回文件，防目录穿越；响应经全局 after_request 加 `X-Request-ID`、`X-Content-Type-Options: nosniff`。
- **校验**：`file` 为空 → `ValueError("缺少文件")`；`content_length > max_upload_mb * 1024 * 1024` → `ValueError("文件不能超过 XMB")`；`secure_filename(file.filename or "image.jpg")` 后取扩展名（空扩展名按 `.jpg`），大小写不敏感匹配 `allowed_upload_extensions`（默认 `.jpg,.jpeg,.png,.webp`），否则 `ValueError("仅支持 jpg/jpeg/png/webp 图片")`；以上 `ValueError` 由全局处理器映射 400。
- **文件名与保存**：`uuid.uuid4().hex + ext`；`os.makedirs(uploads_dir, exist_ok=True)`；`file.save(save_path)` 直接写最终路径；返回 `/uploads/{final_name}`。
- **配置**：`Settings.max_upload_mb`（默认 5）、`allowed_upload_extensions`（默认 jpg/jpeg/png/webp）、`uploads_dir`（未配置默认 `backend/uploads`；Docker 为 `/app/uploads` 并挂载 `uploads_data` 卷）；Flask 全局 `MAX_CONTENT_LENGTH` 默认 5MB 限制整个请求体。
- **当前边界**：仅扩展名校验，不校验 MIME/魔数/解码后真实图片；`content_length` 来自请求头，缺失时为 0（依赖 Flask 全局体限制兜底）；无病毒扫描/尺寸压缩/用户配额/限流；上传失败不会清理可能残留文件；`/uploads/*` 公开可读，作答图片隐私边界不足；无删除/过期清理接口。

### 4.3 前端交互规则（已实现）

- 学生提交页：`chooseAndCompressImages(rest)` 按剩余可选数量调用 `wx.chooseMedia`（仅图片，相册/相机），对每个 tempFile 顺序 `wx.compressImage({src, quality:70})`，全部成功后返回压缩后路径数组；取消/失败 reject。
- 教师发布页：直接 `wx.chooseMedia` 选择图片后逐张 `uploadFile`，每成功一张追加 URL；满 9 张隐藏上传块；没有删除已上传图片操作（当前）。
- `uploadImage(filePath, uploadUrl)`：读取 `session.getToken()`，`wx.uploadFile` 地址默认 `${CONFIG.BASE_URL}/api/media-upload/upload`，header `Content-Type: multipart/form-data` + 有 token 时 `Authorization: Bearer`；成功解析 JSON 字符串，仅 `data.code===0 && data.data.url` 时 resolve(url)，否则 reject(data)；网络/解析失败 reject。
- `uploadImages(filePaths)`：`Promise.all(filePaths.map(uploadImage))` 并发返回 URL 数组；`uploadFile(filePath)`：上传并返回 `{url}`（供教师发布页使用）。
- **当前已知边界**：`services/media-upload.js` 直调 `wx.uploadFile`，未走 `core/request.js` 的 401 单次清理/跳转与统一 `statusCode` 错误对象；前端失败提示依赖 `error.message || 兜底`，后端拒绝 data 已含中文 `message`，网络/解析失败提示较粗；暂无上传进度/单张失败重试/前端大小预校验（超限由后端返回）。

### 4.4 目标安全与生命周期规则（Q14/Q15/Q18）

1. **内容校验**：除扩展名外，服务端检查 MIME/文件魔数或解码验证真实图片格式；伪装扩展名拒绝 400；明确允许格式清单及大小上限。
2. **访问控制**：作答图片默认为个人学习数据，需鉴权且仅本人、授权教师/助教（批改/复盘所需）与必要管理员可访问；公开题图与私人作答图片区分策略；具体鉴权下载方案由架构确定。
3. **保留与删除**：明确作答图片/题图的保留期限；学生删除/隐藏错题、账号注销时同步清理或匿名化关联文件；业务提交失败/过期草稿产生孤儿文件需清理；删除留审计记录（Q15/Q18）。
4. **外部模型传输**：调用外部 OCR/多模态/LLM 时仅发送任务必要的图片区域/压缩版本，去除直接身份信息，记录模型/用途/时间，不用于未经同意的训练（Q14）。
5. **滥用与配额**：按用户/接口限流、单用户存储配额、异常上传审计；前端统一错误归一化与 401 处理（作为上传服务重构目标）。

## 5. 验收标准

### 5.1 当前 MVP 已实现验收【已实现】

| 编号 | 验收条件 |
|---|---|
| MU-C01 | 未登录/无效令牌调用 `POST /api/media-upload/upload` 返回 401；任意已登录角色（学生/教师/管理员）携带合法图片可成功上传，返回 `{"code":0,"data":{"url":"/uploads/<uuid><ext>"}}` |
| MU-C02 | 缺少 `file` 返回 400“缺少文件”；文件超过 `MAX_UPLOAD_MB` 返回 400 含上限提示；扩展名不在白名单（如 `.gif/.txt`）返回 400“仅支持 jpg/jpeg/png/webp 图片”；无扩展名按 `.jpg` 处理（当前实现）；大小写扩展名按小写匹配 |
| MU-C03 | 上传成功文件保存到 `UPLOADS_DIR`，文件名为 UUID hex + 原扩展名；`GET /uploads/<filename>` 返回原始文件内容且当前无需登录；`send_from_directory` 阻止路径穿越 |
| MU-C04 | 教师发布页 `uploadFile` 成功后 URL 可随题目 `image_urls` 发布并在学生端显示；学生提交页 `chooseAndCompressImages` 最多可选剩余数量（合计 ≤9）、压缩质量 70、`uploadImages` 并发上传得到 URL 数组后提交答卷；答案图片可在教师详情预览 |
| MU-C05 | 前端上传带 `Authorization: Bearer`、`multipart/form-data` 字段名 `file`，成功后读取 `data.data.url` 并解析后端 `{code,message}` 错误信息；`MAX_UPLOAD_MB`/`ALLOWED_UPLOAD_EXTENSIONS`/`UPLOADS_DIR` 配置变化在服务层生效 |

### 5.2 目标规则验收【目标规则】（依赖 Q14/Q15/Q18 的条目确认后冻结）

| 编号 | 状态/依据 | 验收条件 |
|---|---|---|
| MU-T01 | 【目标规则】 | 服务端校验真实文件内容/格式：伪造扩展名（如非图片内容命名为 .png）被拒绝并返回 400；合法 jpg/jpeg/png/webp 通过；MIME/错误包与契约一致 |
| MU-T02 | 【目标规则】Q15 | 作答图片不再匿名公开：未登录/非本人/非授权教师访问返回 401/403；学生本人、授权教师/助教及必要管理员按权限可读取；公开题图与私人作答图片策略区分（按确认方案） |
| MU-T03 | 【目标规则】Q15/Q18 | 学生删除/隐藏错题、账号注销或超过保留期后，关联作答图片按确认策略清理/匿名化；删除操作有审计记录；上传中失败不残留无引用文件 |
| MU-T04 | 【目标规则】Q14 | 外部 OCR/多模态/LLM 调用仅传输完成任务必要的数据，去除手机号/姓名等直接身份信息，并记录调用主体/用途/时间；不将学生数据用于未授权训练 |
| MU-T05 | 【目标规则】Q18 | 上传接口具备限流/单用户配额/异常审计；前端上传错误统一为带 message/statusCode/code 的对象，401 按统一单次清理跳转处理，支持失败重试与进度提示（如确认纳入本期） |
| MU-T06 | 【目标规则】 | 文件大小校验不依赖可伪造请求头，超限在任何情况下被拒绝且不写盘；单文件大小/数量（题图 1～9、作答 1～9）与业务规则一致，前后端提示一致 |

## 6. 待确认与变更记录

待确认：Q05（周题作答图片/公式输入形态与首期范围）、Q12（交互研习是否用 OCR/图片输入及输入方式）、Q14（外部模型/数据边界）、Q15（作答图片访问范围/保留期/删除）、Q18（账号安全/配额/注销）。

| 版本 | 日期 | 说明 |
|---|---|---|
| 0.1 | 2026-12-23 | 首版模块详细设计：MVP 上传/压缩/读取流程与边界、题图/答卷嵌入结构、目标安全/生命周期与验收标准 |
