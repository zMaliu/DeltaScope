# ADR-0001：采用模块化单体

- 状态：已采纳
- 日期：2026-12-22
- 相关：架构设计、backend/app/modules、backend/app/container.py

## 背景

产品首批上线约 100 DAU、约 5 人团队，近期没有独立伸缩或独立部署的团队边界；业务涵盖身份权限、每周一题、社区、学习内容、学情洞察与媒体能力。

## 决策

采用 Flask 单一部署单元与单个 MySQL 实例的模块化单体：`identity、weekly_practice、knowledge_commons、learning、learning_archive、media`，由 `core` 提供技术基座。（2026-12-23 按产品模块对齐后模块目录为 `identity_access、weekly_practice、knowledge_commons、learning_content、learning_archive、media_upload`，新增 `supermath_ai`（已实现用户/官方双通道 AI API 驱动入口与 OpenAI 兼容 Chat）与 `interactive_study` 接口骨架。）模块间同步调用 `public.py` 暴露的 Protocol；不引入消息队列、事件总线、微服务网关或服务拆分。

## 后果

- 正面：边界清晰、同进程低延迟、事务简单、部署与测试成本低；容量增长时可优先纵向扩单机或增加缓存/对象存储。
- 代价：模块边界由代码规范和架构测试（`backend/tests/test_architecture.py`）约束；跨模块读模型通过应用层组合而非跨模块 SQL JOIN，存在少量多次查询；当真实负载或团队边界出现时再评估拆分。
