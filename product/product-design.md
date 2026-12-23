# 观微元 DeltaScope 产品设计与业务规则

> 版本：1.0
> 适用代码：`backend/app/modules/*`、`frontend/miniprogram/pages/*`
> 说明：本文档描述当前版本的业务规则；标记为“已知边界”的条目是现阶段尚未治理的行为。

## 1. 产品定位

观微元（DeltaScope）是面向高校数学学习场景的微信小程序，围绕“每周一题”形成：

```text
教师发布题目 → 学生提交作答 → 教师批改反馈 → 学生查看结果
                    ↘ 社区论坛交流学习经验
                    ↘ 学习资源 / 知识地图 / 学情看板 / 排行榜
```

目标用户：学生（默认注册身份）、认证教师、平台管理员。
设计日活规模：首批上线约 100 DAU，单机模块化单体即可承载。

## 2. 业务板块范围

### 2.1 当前版本业务板块

| 板块 | 所属后端模块 | 小程序页面/入口 |
|---|---|---|
| 身份与权限：注册、登录、教师认证、管理员授权、个人资料 | `identity` | 登录、注册、我的、个人资料、权限管理 |
| 每周一题：出题、当前题、提交、结果、待批改、批改/重批 | `assessment` | 学生发现页、提交页、教师工作台/发布/批改页 |
| 社区论坛：频道筛选、帖子列表/详情/发布 | `community` | 社区、发帖、笔记/帖子详情 |
| 学习资源：资源中心、分类筛选、资源详情 | `learning` | 资源列表、笔记/资源详情 |
| 知识图谱：知识点节点与规则展示 | `learning` | 知识地图页 |
| 学情看板与排行榜：学习统计、周积分榜、本人评语查看 | `insight` | 学习页、我的、成长榜 |
| 通用能力：登录后图片上传与文件访问 | `media` | 教师上传题目图、学生上传答卷图 |

### 2.2 产品范围说明

- 当前版本聚焦上述七个业务板块，不包含 AI 证明辅导、可视化/AR 实验室等尚未开放的能力，小程序不提供对应入口。
- 登录方式为账号/手机号 + 密码，仅支持 Bearer Token 鉴权；不提供微信一键登录或身份 Header 认证。
- 注册仅面向学生；成为教师的路径为“学生登录后凭教研认证码认证”或“管理员授予”。
- 管理员是 `users` 表中的正式账号，角色枚举包含 `admin`，由部署引导命令创建。

## 3. 角色与权限矩阵

| 能力 | 游客 | 学生 student | 教师 teacher | 管理员 admin |
|---|---:|---:|---:|---:|
| 查看公开排行榜 | ✓ | ✓ | ✓ | ✓ |
| 注册 / 登录 | ✓ | — | — | — |
| 查看/修改本人资料 | — | ✓ | ✓ | 仅查看，不支持修改 |
| 切换为教师（需认证码）/ 切换为学生 | — | ✓ | ✓（可降级为学生） | ✗ |
| 查看当前题目、提交、查看本人结果、学习看板 | — | ✓ | ✗ | ✗ |
| 资源中心、资源详情、知识图谱、论坛浏览/发帖 | — | ✓ | ✗ | ✗ |
| 发布题目、待批改列表、答卷详情、批改 | — | ✗ | ✓ | ✗ |
| 搜索用户、授予/撤销教师角色 | — | ✗ | ✗ | ✓ |
| 上传图片 | — | ✓ | ✓ | ✓（登录即可） |

规则说明：

1. 后端接口由 `@auth_required(role=...)` 校验访问令牌中的身份与角色；无令牌或令牌无效返回 HTTP 401，角色不匹配返回 HTTP 403。
2. 邀请/撤销教师即时更新数据库角色；**教师端重新认证或新登录后获得对应新令牌**。
3. 管理员不能通过接口修改自身角色，也不能被授予/撤销教师操作改写成其他角色，避免系统无可管理账号。
4. 管理员账号由部署引导命令根据环境变量创建，密码使用与普通用户相同的 PBKDF2 算法入库，登录统一从用户表校验。

## 4. 身份与权限业务规则（identity）

### 4.1 注册

- 入口：`POST /api/common/auth/register`；仅允许 `role=student`。
- 手机号为必填标识（或 `account` 字段传入），服务端只保留数字字符，必须为 11 位。
- 密码长度 8～128 个字符；服务端使用 PBKDF2-HMAC-SHA256（600,000 次迭代、16 字节随机盐）存储。
- 手机号/账号已存在返回 HTTP 409 与业务码 409（`ConflictError`）。
- 注册成功即返回登录态：`user_id、phone、nickname=未设置昵称、role=student、token`。

### 4.2 登录

- 入口：`POST /api/common/auth/login`；账号可为 `account` 或 `phone`；密码 1～128 字符，错误统一提示“手机号或密码错误”。
- 兼容已有 SHA-256 密码哈希校验（只读兼容，新密码全部为 PBKDF2）。
- 可传 `role` 限定登录身份；与实际角色不符返回 400“选择的身份与实际不符”。
- 管理员使用 `account=ADMIN_ACCOUNT` 与 bootstrap 时设置的密码，从小程序登录页登录，登录后进入权限管理页。
- 令牌为服务端自研 HMAC-SHA256 签名格式 `base64url(payload).hexsign`，载荷含 `user_id、role、phone、exp`，默认有效期 7 天（`TOKEN_EXPIRES_IN=604800`）。

### 4.3 角色切换 / 教师认证

- 入口：`POST /api/common/auth/select-role`，需要登录；`target_role ∈ {student, teacher}`。
- 目标为 teacher 时必须提供 `teacher_auth_code`，与 `TEACHER_AUTH_CODE` 常量时间比较，错误提示“教研授权码错误”。
- 成功后更新数据库角色并用新角色重新签发令牌；目标为 student 时可将教师降级为学生。
- 管理员调用一律拒绝，提示“管理员身份不支持切换”。

### 4.4 管理员授权

- `GET /api/common/admin/users/search?keyword=`：按账号模糊搜索，按 id 倒序最多返回 20 条，输出 `id、account、nickname、avatar_url、role`。
- `POST /api/common/admin/role/teacher/grant` 与 `/revoke`：请求体 `{account}`；授予 `teacher` 或撤销为 `student`。
- 账号不存在返回 400“未找到该账号”；目标为管理员返回 400“管理员身份不支持修改”。

### 4.5 个人资料

- 读取：`GET /api/common/profile/me`，字段 `user_id、phone、nickname、avatar_url、role、school、college、major、grade、class_name、real_name`。
- 更新：`POST /api/common/profile/update`，按提交模型整体更新；`real_name` 与 `college` 必填。
- 学生必须填写 `major`；`nickname` 为空时默认使用真实姓名。
- 教师提交后 `nickname` 强制等于 `real_name`。
- 管理员不支持修改资料。
- 新注册学生首次进入资料页，若未完成必填项需先完善；已填写完整则自动进入对应角色首页。

## 5. 每周一题与批改业务规则（assessment）

### 5.1 出题

- 教师接口：`POST /api/teacher/question/publish`。
- 标题 1～128 字符、正文 1～5000 字符、图片 1～9 项且去空白后非空、满分 `> 0` 的 Decimal、`deadline` 为日期时间。
- 新题状态固定 `published`；返回 `question_id`。
- 小程序发布页当前只采集满分、截止时间、题目图片；标题与正文由前端按日期生成占位文案（已知边界：尚无独立标题/正文编辑表单）。

### 5.2 当前题目

- `GET /api/student/question/current`：筛选 `status='published' AND deadline >= NOW`，按 `deadline DESC, id DESC` 取第一条。
- 返回 `id、teacher_id、title、content、image_urls、max_score、deadline、status`，无题时返回 `data: null`。
- 时间口径：服务端与数据库使用各自的本地原始时间（`datetime.now()` / MySQL `NOW()`），前端按 RFC1123 解析；Docker 部署需显式统一时区（见部署文档，已知边界）。

### 5.3 学生提交

- `POST /api/student/answer/submit`，仅学生角色；请求体 `{question_id, image_urls(1~9)}`。
- 事务内校验：必须等于当前有效题目；未超过截止时间；同一学生同一题目仅允许一次提交（数据库唯一键兜底）。
- 成功插入状态为 `submitted` 的提交记录并返回 `submission_id`。
- 查看本人结果：`GET /api/student/answer/result?question_id=`，不存在返回 `data: null`。

### 5.4 待批改与详情

- `GET /api/teacher/submissions/pending`：取当前题目下状态为 `submitted` 的提交，按 `submit_time ASC, id ASC`；无当前题目返回空数组。
- `GET /api/teacher/submission/detail?submission_id=`：返回指定提交完整字段，不存在返回 `data: null`。
- 当前规则为“教师共享批改池”，未限制必须由出题教师本人批改。

### 5.5 批改与重批

- `POST /api/teacher/submission/grade`，请求体 `{submission_id, score(>=0), teacher_comment(<=500)}`。
- 单事务内：读取提交与题目满分 → 校验分数不超过满分 → `SELECT ... FOR UPDATE` 锁定提交当前分数 → 更新提交为 `graded`、写入评语与 `graded_at=NOW()` → 按 `新分数 - 原分数` 增量更新 `student_scores.total_score` 投影。
- 支持重复批改（重批），总分只调整差值；响应 `score` 为请求分数转字符串。
- 已知边界：分数未限制最多两位小数，而数据库为 `DECIMAL(10,2)`；极端并发重复提交可能由唯一键抛错返回 500。

## 6. 社区论坛业务规则（community）

- 发帖：`POST /api/student/forum/post`，仅学生；标题 4～128 字符、正文 4～5000 字符、频道枚举 `qa/checkin/share/mentor`、课程 ≤64 字符；服务层再次 trim 并校验标题正文至少 4 个字。
- 发帖在**同一事务**内写入 `forum_posts`（状态 published）并记录 `learning_events(event_type='forum_post', target_type='forum_post', target_id=post_id)`。
- 列表：`GET /api/student/forum?channel=`，返回四个固定频道说明与最近 20 条已发布帖子，按 `created_at DESC, id DESC`；`channel` 传值则按频道过滤。
- 详情：`GET /api/student/forum/post/<id>`，仅返回 published 帖子，否则 400“帖子不存在或已下架”。
- 种子数据包含两条 `author_id=NULL` 的官方示例帖。回复、点赞、审核与举报不在本期范围（`reply_count` 字段保留用于展示）。

## 7. 学习资源与知识图谱业务规则（learning）

### 7.1 学习资源

- 列表 `GET /api/student/resources?category=`：仅返回 `status IN ('published','planning')`，最多 30 条，按 `sort_order ASC,id ASC`；固定筛选项：全部/课程资料(course)/题目解析(solution)/备考专题(exam)。
- 详情 `GET /api/student/resources/<id>`：仅 published/planning 可查看，返回 `id、category、course、title、summary、status`；不存在返回 400“资源不存在或暂不可查看”。
- 资源正文/附件当前未纳入返回模型，计划中资源以介绍文案展示。

### 7.2 知识图谱

- `GET /api/student/knowledge-graph?course=`：按课程过滤，按 `sort_order ASC,id ASC` 返回全部节点 `id、parent_id、course、name、description、difficulty、sort_order、status`。
- 同时返回三条前端展示规则（知识节点、完成学习点亮、后续由学情数据推荐）。

## 8. 学情洞察业务规则（insight）

### 8.1 学习行为事件

- `learning_events` 由 insight 模块独占写入；目前业务触发点为论坛发帖 `forum_post`。
- `resource_view` 计数已预留但暂无浏览上报接口，因此当前恒为 0（已知边界）。

### 8.2 学情看板

`GET /api/student/learning-dashboard`（仅学生，按令牌用户统计）：

| 维度 | 展示文案 | 计算 |
|---|---|---|
| 每周一题 | `{n} 次提交`，percent = min(100, 提交数×25) | 学生全部提交数（任意状态） |
| 批改反馈 | `{n} 次反馈`，percent = min(100, 已批改数×25) | 状态为 graded 的提交数 |
| 论坛活跃 | `{n} 次发帖`，percent = min(100, forum_post 事件数×20) | learning_events 计数 |
| 资源学习 | `{n} 次浏览`，percent = min(100, resource_view 事件数×15) | 当前为 0 |

响应同时包含三条固定建议文本、上述 `dimensions` 数组，以及结构化 `stats: {submitted, graded, forum_posts, resource_views}`，前端统计卡片与学习页仅读取 `stats`。

### 8.3 排行榜

`GET /api/common/ranking?limit=50`（公开，limit 限制在 1～100）：

- 参与人：所有角色为 student 的用户。
- 周积分：该学生已批改提交对应题目满足 `YEARWEEK(question.deadline, 1) = YEARWEEK(NOW(), 1)` 的 `SUM(score)`；同时返回该聚合的 `question_id/teacher_comment`（分别取 MAX）。
- 总分：`student_scores.total_score` 分数投影，无记录则 0。
- 排序：周积分原始值降序（无周积分记录者排在最后）、首次提交时间升序、用户 id 升序；最后应用 limit。
- 响应字段：`user_id、nickname、avatar_url、week_score、total_score、question_id、teacher_comment`（Decimal 在 JSON 中为字符串）。
- 已知边界：排行榜为公开接口且携带 `teacher_comment` 字段，仅受邀评分的本人查看属于前端展示规则，后端尚未按用户裁剪。

## 9. 上传与媒体规则（media）

- `POST /api/common/upload`：任意已登录用户，multipart 字段名 `file`；缺少文件/超过 `MAX_UPLOAD_MB`（默认 5MB）/扩展名不在 `.jpg,.jpeg,.png,.webp` 白名单时返回 400。
- 扩展名大小写不敏感，使用 `secure_filename` 清理后取扩展名，新文件名为 UUID hex + 扩展名。
- 成功响应 `{code:0, data:{url:"/uploads/<name>"}}`。
- `GET /uploads/<path>` 直接返回文件，不做登录校验；上传文件保存在 `UPLOADS_DIR`，Docker 中为持久化卷。

## 10. 已知边界与后续治理清单

以下为当前版本已有的产品与技术边界，后续版本将逐步治理：

1. 令牌中角色未每请求回查数据库，教师被撤销后旧令牌在过期前仍有效。
2. 批改/答卷详情未做教师归属校验；公开排行榜携带教师评语。
3. 截止时间使用无时区本地时间；Docker 默认 UTC 与中国用户预期存在偏差。
4. 分数小数位、并发重复提交错误码、资料整体更新语义、资源浏览埋点与内容审核等待完善。
5. 发布页标题/正文占位、论坛回复/审核为已知产品能力缺口。

## 11. 核心用户旅程

1. **学生**：注册 → 完善资料（姓名/学院/专业）→ 发现页查看本周题目与倒计时 → 上传图片提交 → 等待批改 → 查看得分、评语 → 在学情看板看到提交/批改/发帖统计 → 浏览资源、知识地图、参与论坛、查看排行榜。
2. **教师**：学生注册 → 我的页输入教师认证码（或管理员后台授予）→ 工作台查看待批改 → 发布新题 → 查看答卷详情并评分/重批 → 学生端可见反馈。
3. **管理员**：使用 bootstrap 管理员账号登录 → 权限管理页 → 按账号搜索用户 → 授予/撤销教师角色。
