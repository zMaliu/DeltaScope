# 工程文档中心（docs/）

> 面向研发、测试、运维与架构评审；产品定位/业务规则请从 [产品工作区](../product/README.md) 进入，原始汇报材料在 [product/reference/](../product/reference/README.md)。
> 项目总览、角色入口与完整目录树见根 [README](../README.md)。

## 1. 文档地图

| 文档 | 内容 | 主要读者 | 维护时机 |
|---|---|---|---|
| [产品设计与业务规则](../product/product-design.md)（产品区） | 产品定位、角色权限、三场景规则、验证状态、目标与 MVP 差距、待确认清单 | 产品、设计、前后端、测试、AI 工程 | 产品规则变更时由产品负责人/协作研发更新 |
| [产品模块详细设计](../product/modules/README.md)（产品区，8 份工作稿） | 各模块定位、场景、页面结构、功能详解（流程+规则）与验收标准 | 产品、设计、前后端、测试 | 模块规则变化或 Qxx 确认后同步 |
| [开发状态总表（Excel）](../product/development-status.xlsx) | 8 个产品模块 / 144 项功能开发状态、模块统计公式、迭代计划、字典与变更记录；VS Code 通过 Spreadsheet Viewer 插件预览（见 product/README） | 产品、研发、测试、运营 | 每轮迭代评审/PR合入/状态变化时 |
| [架构设计](architecture.md) | 模块化单体、模块边界、依赖规则、数据所有权、前后端分层、已知边界 | 全体研发 | 架构边界/依赖/技术选型变化时 |
| [接口契约](api-contract.md) | 认证、响应包、错误码、全部 REST 接口与 DTO 字段 | 前后端研发、测试 | 接口新增/修改时与代码、前端 service 同步 |
| [SuperMath AI 与三场景联动实现说明](supermath-ai-integration.md) | 已实现的 AI 编排/审计、错题归档、知识卡作者确认、交互研习三阶段、迁移 0004、环境变量与微信开发者工具验证记录 | 全体研发、测试 | 联动接口/流程/范围变化时同步 |
| [协作规范](collaboration.md) | **协作要求唯一维护入口**：分支模型（`main`/`gzh`/`cwm`）、仓库权限现状、成员 PR 流程、审核合并规则、后续协作要求与变更记录 | 全体成员、维护者 | 协作流程/权限/分支规则变化时 |
| [项目计划与需求治理](project-plan.md) | 单人维护版 DoR/DoD、需求全生命周期闭环、里程碑、WIP 限制、风险/决策登记、周复盘模板 | 维护者、协作者 | 每周复盘/需求或风险变化时 |
| [质量保证与量化门禁](quality-gates.md) | required checks、后端/前端覆盖率门槛、静态检查、依赖/安全扫描、质量指标 | 全体研发、测试 | 门禁/阈值/工具链变更时 |
| [发布与运维管理](release-and-operations.md) | 环境/版本策略、发布前 Go/No-Go、发布/回滚、备份恢复、监控告警、SLO、应急预案、发布记录 | 维护者、运维 | 发布流程/运维配置变化时 |
| [项目度量与配置管理](project-metrics.md) | 指标口径、配置基线、变更控制、复盘节奏、自动采集 [快照](project-metrics-snapshot.md) | 维护者 | 每次复盘/配置基线变化时 |
| [开发规范](development-guide.md) | 环境变量、编码规范、新增接口/模块/页面流程、Git 协作、DoD | 全体研发 | 规范/工具链/流程变更时 |
| [测试策略](testing.md) | 测试金字塔、测试文件分工、本地与 CI 执行、发布前验收清单 | 全体研发、测试 | 测试分层/命令/验收项变化时 |
| [部署与运维](deployment.md) | Docker/手动启动、迁移、管理员初始化、生产配置、备份与排障 | 运维、后端研发 | 部署拓扑/环境变量/发布流程变化时 |
| [架构决策记录（ADR）](adr/README.md) | ADR-0001 ～ ADR-0004：模块化单体、显式 Settings/UoW、Alembic/投影、前端 core/services/session | 架构师、核心研发 | 每次架构决策新增 ADR 并登记索引 |

## 2. 各工作区 README（先读对应角色入口）

| 工作区 | README | 内容 |
|---|---|---|
| 后端 | [backend/README.md](../backend/README.md) | 后端开发总入口：目录、分层、接口规范、事务、扩展流程、测试 |
| 后端 core | [backend/app/core/README.md](../backend/app/core/README.md) | 配置、Database/UnitOfWork、错误/HTTP、认证、令牌/密码、clock |
| 后端业务模块 | [backend/app/modules/README.md](../backend/app/modules/README.md) | 六个模块索引、依赖方向、强制规则、新增模块检查表；每个模块目录另有详细 README |
| 前端 | [frontend/README.md](../frontend/README.md) | 前端开发总入口：分层、页面/服务地图、导入联调、测试、已知边界 |
| 小程序 | [frontend/miniprogram/README.md](../frontend/miniprogram/README.md) | 微信开发者工具导入说明、目录速查、本地联调检查单 |
| 测试目录 | [backend/tests/README.md](../backend/tests/README.md) · [frontend/tests/README.md](../frontend/tests/README.md) | 测试文件分工、运行方式、编写约定 |
| 数据库 | [database/README.md](../database/README.md) · [backend/migrations/README.md](../backend/migrations/README.md) | schema 归属、迁移命令、新增迁移流程 |
| 产品 | [product/README.md](../product/README.md) | 产品工作区结构、状态标签、规划中的模块文档、维护规范 |

## 3. 文档分层与维护规则

1. **产品区 vs 工程区**：`product/` 记录“为什么/做什么/规则是什么”（包含【已实现】【目标规则】【待确认】）；`docs/` 记录“当前系统怎么实现/如何开发测试部署”。目标规则与当前实现冲突时，以产品目标规则作为演进方向，当前实现差距在各自文档/模块 README 的已知边界中说明。
2. **工程文档 vs 模块 README**：`docs/architecture.md` 描述跨模块总体结构与原则；`backend/app/modules/*/README.md`、`backend/README.md`、`frontend/README.md` 描述本工作区/模块的文件地图、接口、数据、流程、测试与边界，不重复总架构大段原文。
3. **代码与契约同步**：接口字段/错误包/路由变化必须同步 `docs/api-contract.md`、对应模块 README 与前端 README/service map；数据结构/迁移变化同步 `database/README.md` 与 `docs/architecture.md`；涉及产品范围/规则变化同步 `product/product-design.md` 与相应产品模块文档。
4. **ADR**：涉及架构边界、技术选型、持久化/事务模式变化时新增 `docs/adr/ADR-XXXX-短横线标题.md` 并更新 [adr/README.md](adr/README.md)（原 `docs/decisions/` 已于 2026-12-23 更名为 `docs/adr/`）。
5. **链接检查**：移动或重命名任何文档/目录时，同步更新本文件、根 README、`product/README.md` 以及代码内引用（如 `docs/product-design.md` 已迁至 `product/product-design.md`）。
6. **原始材料只读**：`product/reference/` 保留原始 PPT/PPTX/推荐表等，不把工程实现说明写入其中；`teamdocx/` 旧目录名已并入产品区。

## 4. 快速入口

- 根 [README](../README.md) · [参与开发](../CONTRIBUTING.md) · [协作规范（分支/权限/PR）](collaboration.md) · [项目计划](project-plan.md) · [质量门禁](quality-gates.md) · [发布运维](release-and-operations.md) · [项目度量](project-metrics.md) · [变更记录](../CHANGELOG.md)
- [产品工作区](../product/README.md) · [产品设计与业务规则](../product/product-design.md) · [产品模块文档索引](../product/modules/README.md)
- [后端开发说明](../backend/README.md) · [前端开发说明](../frontend/README.md) · [数据库说明](../database/README.md)
- [CI 配置](../.github/workflows/ci.yml) · [CodeQL](../.github/workflows/codeql.yml) · [PR 模板](../.github/pull_request_template.md) · [Issue 模板](../.github/ISSUE_TEMPLATE) · [安全策略](../SECURITY.md) · [许可证](../LICENSE)
- 文档校验：`npm run check:docs`（[scripts/check-docs.py](../scripts/check-docs.py)，检查本地链接与 Markdown 表格）
