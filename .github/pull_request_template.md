## 关联与验收

- 关联 Issue：Closes #___
- 所属产品模块：___
- 对应功能 ID / 验收编号：___（`product/development-status.xlsx` 与模块文档）
- 规模：S / M / L（超过 400 行有效变更请说明拆分理由）

## 变更说明

<!-- 背景、实现内容、取舍与风险；对应产品总纲/模块文档章节。 -->

## 风险、回滚与配置变更

- 风险/已知限制：
- 回滚方案（上一稳定 tag/commit、迁移 downgrade/备份）：
- 配置/环境变量/数据迁移变更：无 / 已同步 `.env.example`、部署手册、迁移说明

## 自检清单

- [ ] 改动聚焦单一目标/模块；跨模块仅通过 `public.py`；SQL 仅访问自有表；依赖图无环、无 `configure_*` setter
- [ ] 请求/响应使用 Pydantic Schema，保持 `{code, message, data}` 契约
- [ ] 数据库变更附 Alembic 迁移（upgrade + downgrade）并更新数据库说明
- [ ] Service 拥有事务边界；Repository 不 commit；AI Prompt/JSON 归一化留在 `supermath_ai/tasks.py`
- [ ] 前端页面不直接 `wx.request/wx.uploadFile`，不直接读写登录缓存
- [ ] 已补/更新单测、契约、集成、架构测试；真实 MySQL 集成在 CI 通过
- [ ] 本地/CI 通过：ruff、black、mypy、pytest（--cov-fail-under=59）、eslint、prettier、node test（coverage）、check:docs、check:governance
- [ ] 更新 `product/development-status.xlsx` 对应行与 `CHANGELOG.md`
- [ ] 同步产品/模块文档、接口契约、架构/README/ADR（如适用）
- [ ] 未提交 `.env`、真实密钥、个人材料、`product/reference/private/`、缓存/运行产物

## 验证记录

<!-- 粘贴关键命令输出/测试名/手工验收步骤；未执行项写明原因、风险与补偿。 -->
