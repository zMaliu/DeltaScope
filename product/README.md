# 产品设计工作区（product/）

> 面向产品经理、产品设计、交互/视觉与需要理解业务规则的研发、测试。
> 这里是产品决策与业务规则的唯一归档区；工程实现细节放在 `docs/` 与各代码工作区 README。

## 1. 工作区结构

```text
product/
├── README.md               # 本文件：产品工作区导航、维护规范
├── product-design.md       # 产品设计与业务规则 v2.0（总纲，当前唯一正式主文档）
├── development-status.xlsx # 开发状态表（144 项功能说明 + 模块总览 + 下一周工作分工）
├── modules/                # 8 份模块详细设计工作稿 + 索引（定位/场景/页面结构/功能详解/验收标准）
│   ├── README.md
│   └── supermath-ai.md · weekly-practice.md · knowledge-commons.md · interactive-study.md
│       learning-archive.md · identity-access.md · learning-content.md · media-upload.md
└── reference/              # 原始材料分级归档（公开脱敏素材 / 本地私有原件 ignored）
    ├── README.md
    ├── presentation/media/ # 已脱敏的公开原型/概念设计素材（跟踪）
    └── private/            # 个人/团队材料原件【ignored，仅本地保留，不入库】
```

## 2. 当前产品主文档

### [产品设计与业务规则 v2.0](product-design.md)

- **定位**：AI 时代面向高校数学及相关理工课程学习场景的微信小程序；SuperMath AI 为全局智能中枢，连接周题精练、智库共研、交互研习三个核心场景。
- **核心闭环**：练习/提问/引导 → 记录 → 诊断 → 补强 → 再练；数据回流个人错题库、学习档案与公共知识库。
- **当前包含**：修订说明、产品定位、总体框架、角色/课程/数据范围、SuperMath AI 规则（含验证状态模型）、三场景详细规则、学习档案/错题库/学情、公共支撑规则、非功能与 AI 质量、目标与 MVP 差距、迭代路线、20 项待确认问题（附录 A）。
- **引用方法**：产品、设计、前端、后端、AI 工程、测试按章节引用；正文中的【待确认 Qxx】在确认前不作为既定验收需求。

### 文档状态标签

| 标签 | 含义 | 使用要求 |
|---|---|---|
| 【已实现】 | 当前仓库已有对应接口/页面 | 可直接作为现状与回归测试依据 |
| 【目标规则】 | 已纳入新版产品设计、需要进入迭代 | 拆解任务/排期时引用，不可宣称已上线 |
| 【待确认 Qxx】 | 方向明确但口径未定 | 先向产品负责人确认，再转为正式条款；不要自行补默认验收 |

### 开发状态台账（Excel）

[development-status.xlsx](development-status.xlsx) 是项目开发状态的标准台账，供产品、研发、测试、运营共同维护：

- `使用说明`：状态定义、18 个字段字典、新增功能/模块/枚举的扩展规范；
- `模块总览`：8 个产品模块的功能总数、已实现/部分实现/接口骨架/开发中/待开发/待确认数量与已实现占比（COUNTIF/COUNTIFS 自动汇总；v1.1 基线：51 已实现、1 部分实现、2 接口骨架、35 待开发、55 待确认，合计 144）；
- `功能清单`：主数据表（Excel 表格 `FeatureStatus`，144 项功能，状态下拉、条件格式、冻结表头、扩展至 1000 行统计）；
- `迭代计划`：阶段 0～3 路线、范围、关键交付、目标与当前状态；
- `字典`：状态下拉命名范围来源，可扩充模块/状态/阶段/优先级；
- `变更记录`：台账版本与修订说明。

**VS Code 查看方式**：VS Code 原生不支持直接读取 `.xlsx` 二进制格式，需安装表格查看插件（已在本机安装 `GrapeCity.gc-excelviewer` / Spreadsheet Viewer）。安装或更新插件后重新加载窗口，然后：

1. 在资源管理器中右键 `product/development-status.xlsx` → **Open Preview**；或
2. 打开文件后按 `Shift + Cmd/Ctrl + V`；或
3. 点击编辑器右上角的打开方式 → **Reopen Editor With... → Excel Editor / Spreadsheet Viewer**。

无需在仓库中维护 Markdown/CSV 等重复副本，唯一台账就是该 xlsx 文件；也可以直接用 Excel/WPS/Numbers 打开。xlsx 已做兼容性处理（仅保留表格级筛选器、`fullCalcOnLoad=1` 自动重算）。

**维护规则**：功能状态以代码与测试实际状态为准；每轮迭代评审、每次 PR 合入后更新对应行与“最近更新”；产品目标规则以 `product-design.md` 与 `modules/*.md` 为准，本表跟踪开发落地进度。

## 3. 模块详细设计（8 份工作稿）

`product/modules/` 已按“模块定位—场景—页面大概结构—功能详解（流程框架+详解）—验收标准”生成 8 份模块详细设计工作稿；总规则仍以 [产品设计与业务规则](product-design.md) 为准，详情与对应代码现状见 [模块文档索引](modules/README.md)：

| 模块文档 | 产品模块 | 对应代码（现状） | 文档状态 |
|---|---|---|---|
| [supermath-ai.md](modules/supermath-ai.md) | SuperMath AI 智能中枢 | `backend/app/modules/supermath_ai/`（AI Provider 配置/加密/Chat 已实现）；`pages/user/ai-settings` | 工作稿（API 驱动入口已实现，编排等为目标） |
| [weekly-practice.md](modules/weekly-practice.md) | 周题精练 | `backend/app/modules/weekly_practice`；学生/教师周题页面 | 工作稿（MVP 部分已实现） |
| [knowledge-commons.md](modules/knowledge-commons.md) | 智库共研 | `backend/app/modules/knowledge_commons`（当前只有帖子） | 工作稿（MVP 仅帖子） |
| [interactive-study.md](modules/interactive-study.md) | 交互研习 | `backend/app/modules/interactive_study/` 接口骨架（501），业务未实现；暂无页面 | 工作稿（全为目标规则） |
| [learning-archive.md](modules/learning-archive.md) | 个人学习档案 / 学情洞察 | `backend/app/modules/learning_archive`（当前计数/看板/排行） | 工作稿（MVP 仅部分） |
| [identity-access.md](modules/identity-access.md) | 身份、课程与权限 | `backend/app/modules/identity_access`（当前无课程/教学班） | 工作稿（MVP 账号角色已实现） |
| [learning-content.md](modules/learning-content.md) | 学习内容与知识图谱 | `backend/app/modules/learning_content` | 工作稿（MVP 目录/节点已实现） |
| [media-upload.md](modules/media-upload.md) | 图片上传与访问 | `backend/app/modules/media_upload`、`frontend/miniprogram/services/media-upload.js` | 工作稿（MVP 上传/读取已实现） |

> 说明：模块文档为**工作稿（待评审）**，不替代总纲；依赖 Qxx 的待确认条款在确认前不作为开发验收依据。代码模块名与产品场景名的完整对照见根 [README](../README.md#22-产品名称与代码模块对照)。

## 4. 维护与更新规范

1. **总纲先行**：定位、跨模块流程、角色与数据边界、验证状态模型只在 `product-design.md` 维护；模块文档只展开本模块细节并回链总纲对应章节，避免复制后分叉。
2. **确认流程**：对待确认问题，按编号收集结论 → 更新正文对应条款、去掉待确认标签 → 若影响接口/数据模型/页面，同步更新 `docs/api-contract.md`、`docs/architecture.md`、相关模块/前端 README 与测试。
3. **原型与规则一致**：PPT/原型仅作参考，若与主文档冲突（如笼统的“关键步骤已检查”），以主文档的验证状态规则为准并在设计稿修正；发现新材料冲突时记录到待确认清单。
4. **原始材料分级**：含姓名/学号/电话/邮箱/证件号/学院班级/指导教师/成员名单等个人信息或办公文档元数据的原件只放 ignored `reference/private/`，不得入库/公开/链接；仅脱敏素材可放 `reference/presentation/media/`。新的调研、访谈、竞品、试点反馈先脱敏再入库，并登记来源/日期/结论摘要；详见 [reference/README.md](reference/README.md)。
5. **文件命名**：模块文档用全小写短横线英文名，例如 `weekly-practice.md`；新增或改名时同步更新 [模块文档索引](modules/README.md)、本文件与根 README。
6. **变更记录**：主文档与各模块文档底部维护版本表；每次影响业务规则/范围/口径的修订都要更新版本、日期与说明。

## 5. 相关入口

- [根 README：项目总览与角色入口](../README.md)
- [模块文档索引与模板](modules/README.md)
- [原始材料说明](reference/README.md)
- [接口契约](../docs/api-contract.md)（产品规则冻结后的技术契约）
- [架构设计](../docs/architecture.md)（研发实现边界）
