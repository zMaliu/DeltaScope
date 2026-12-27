# 产品原始材料（分级归档）

> 本目录原为仓库根目录的 `teamdocx/`，2026-12-23 迁入产品工作区。材料只用于追溯产品想法来源，**不代表当前实现状态或验收条款**。
> 自 2026-12-27 起按隐私级别分为「可公开素材」与「本地私有原件」两类；私有原件已加入根 `.gitignore` 并从 Git 历史移除。

## 1. 可公开素材（仓库跟踪）

| 路径 | 内容 | 使用方式 |
|---|---|---|
| `presentation/media/mvp-*.png`、`wechat-ui-concept-*-v2.jpg`、`cover-wave.jpg` | 已脱敏的 MVP 界面/概念设计图与封面素材；不含成员姓名、学号、电话、证件号等个人信息 | 产品/设计参考；图片中示例不代表已实现 |
| `presentation/media/gdut-official-red.png` | 公开学校标识素材，仅用于原型展示 | 不作为官方背书或对外授权依据 |
| `README.md` | 本说明 | 维护材料分级与使用约定 |

## 2. 本地私有原件（不入库、已忽略）

以下材料含团队成员姓名、学院/专业/班级、联系电话、指导教师等个人信息或原始办赛/汇报文档元数据；统一放在 `product/reference/private/`，**仅保存在维护者本地，不提交、不公开、不作为文档链接目标**：

| 本地路径（ignored） | 原内容 | 处理 |
|---|---|---|
| `private/recommendation-form.docx` | 2026 年“数智新技艺”作品推荐表（含姓名/学院/专业/班级/电话/队长/指导老师） | 仅本地申报参考 |
| `private/yiban-registration-form.docx` | 第十一届易班技术创新大会报名表（含团队成员/指导教师/电话等） | 仅本地活动归档 |
| `private/presentation/deltascope-mvp-presentation.pptx` | 团队汇报 PPT 原件（含成员/指导教师信息与元数据） | 仅本地演示；公开文档只引用提炼后的规则 |
| `private/presentation/deltascope-mvp-presentation.pptd` + `private/presentation/pages/` | 上述演示的可编辑源文件（含团队信息） | 仅本地维护原件 |

`product/reference/private/` 及历史原文件名均已写入根目录 `.gitignore`。如原件被误放到可公开目录，CI 的 `scripts/check-governance.py` 会失败。

## 3. 使用约定

1. **只读归档**：不直接修改原件；更新演示/申报材料时保留原版另存新文件并在本说明登记（仅登记脱敏后的名称与用途，不写个人信息）。
2. **新增材料分级**：含姓名、学号、电话、邮箱、证件号、学院/班级、指导教师、成员名单或办公文档个人元数据的材料一律放入 `product/reference/private/`；只有确认不含个人信息的图片/素材才可入库。
3. **目标优先级**：产品规则以 [../product-design.md](../product-design.md) 为准；原始材料中未确认的内容（如 3D 可视化 Q12、知识卡责任 Q10、Lean 范围 Q11）不得直接进入开发排期。
4. **已知差异**：推荐表提到“3D 可视化”，PPT 与主文档将其列为待确认；PPT 原型的“关键步骤已检查”笼统文案已在主文档 4.4 节要求拆分为 AI 自查 / Lean 已检查 / 未验证。
5. **调研材料**：调研问卷、访谈、竞品分析、课堂试点反馈等先脱敏（去姓名/联系方式/原始答卷标识）后再入库到 `research/` 或 `pilot/`，并在此登记来源、日期与结论摘要；未脱敏原件放 `private/`。
