## 变更说明

<!-- 说明背景、实现了什么、关联 Issue/需求。 -->

## 所属模块

- [ ] backend/app/core
- [ ] identity_access（身份、课程与权限）
- [ ] weekly_practice（周题精练）
- [ ] knowledge_commons（智库共研）
- [ ] learning_content（学习内容与知识图谱）
- [ ] learning_archive（学习档案与学情洞察）
- [ ] media_upload（图片上传与访问）
- [ ] supermath_ai（接口骨架/目标实现）
- [ ] interactive_study（接口骨架/目标实现）
- [ ] frontend core/services/presenters/pages
- [ ] 产品设计（product/）
- [ ] 文档 / 工程配置 / 目录 README

## 自检清单

- [ ] 改动限制在所属模块内；跨模块只通过 `public.py` 公开接口调用
- [ ] 请求/响应使用明确的 Pydantic Schema，保持统一 `{code, message, data}` 契约
- [ ] 数据库变更附带 Alembic 迁移（upgrade + downgrade）
- [ ] 事务边界位于 service，repository 不自行 commit
- [ ] 前端页面不直接调用 `wx.request/wx.uploadFile`、不直接读写登录缓存
- [ ] 已补充或更新单元测试/契约测试/集成测试
- [ ] 本地通过 `ruff`、`black --check`、`mypy`、`pytest`、`eslint`、`prettier`、`node --test`
- [ ] 同步更新了产品设计（product/）、接口契约、架构文档或对应目录 README（如适用）

## 验证记录

<!-- 粘贴关键命令输出或说明未执行项的原因。 -->
