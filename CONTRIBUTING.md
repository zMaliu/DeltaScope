# 参与开发

本项目是面向数学学习场景的微信小程序，后端为 Flask 模块化单体。开始前请先阅读：

- [架构设计](docs/architecture.md)
- [产品工作区说明](product/README.md) · [业务规则与产品设计](product/product-design.md) · [产品模块文档索引](product/modules/README.md)
- [接口契约](docs/api-contract.md)
- [协作规范（分支、权限与 PR 流程，后续协作要求统一放这里）](docs/collaboration.md)
- [项目计划与需求治理（单人维护版）](docs/project-plan.md)
- [质量保证与量化门禁](docs/quality-gates.md)
- [发布与运维管理](docs/release-and-operations.md)
- [项目度量与配置管理](docs/project-metrics.md)
- [安全策略](SECURITY.md) · [许可证](LICENSE)
- [开发规范](docs/development-guide.md)
- [测试策略](docs/testing.md)
- [部署与运维](docs/deployment.md)

## 本地开发最短路径

```bash
# 后端（Python 3.9+，推荐 3.11）
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
# 按 .env.example 填写本地 MySQL 与开发密钥（不要提交）
set -a; source .env; set +a   # 应用不自动读取 .env，手动启动前必须导出到当前 shell
python manage.py setup      # Alembic 迁移 + 创建首个管理员
python main.py

# 前端工具链（Node.js 22）
cd ..
npm ci
npm run lint:frontend
npm run format:frontend:check
npm run test:frontend:coverage
npm run check:docs
npm run check:governance
```

Docker 本地启动可直接在根目录执行 `docker compose up -d --build`，容器启动时会自动执行迁移与管理员初始化。

## 分支与提交

- 主分支保持可部署；功能开发与架构优化按模块拆分为小 PR。
- 提交信息推荐 Conventional Commits：`feat(weekly_practice): ...`、`fix(identity): ...`、`perf(knowledge_commons): ...`、`docs: ...`、`chore(ci): ...`。
- 禁止提交真实密钥、`.env`、生产数据与用户上传文件。

## 代码评审关注点

1. 是否放在正确的业务模块，是否出现跨模块直接导入 service/repository。
2. 是否通过 `public.py` 暴露最小必要跨模块能力。
3. 事务边界是否在 service，数据是否只由所属模块写入。
4. API 是否有请求和响应 DTO，错误是否走统一异常体系。
5. 新增页面是否直接访问网络层或会话缓存。
6. 是否包含可回归的测试与必要文档。

详细规范见 [开发指南](docs/development-guide.md)。
