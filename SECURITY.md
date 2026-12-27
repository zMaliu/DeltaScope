# 安全策略（Security Policy）

## 报告漏洞

请**不要**在公开 Issue 中披露未修复漏洞或个人信息。优先使用 GitHub 仓库 **Security → Report a vulnerability**（Private vulnerability reporting）；如该功能暂不可用，请联系仓库维护者 `@zMaliu` 并仅提供最小复现信息。

收到报告后，维护者会先确认影响范围、评估严重度，并在修复发布后再公开披露；请勿对外传播未修复细节。

## 支持范围

当前为 `main` 分支及最新 release tag；旧版本不单独维护安全补丁。

## 安全基线（当前已落实）

- 用户 AI API Key 使用 Fernet 加密存储、仅返回掩码，不写入日志/外部响应；官方 AI Key 只存服务端环境变量；
- OpenAI 兼容调用默认要求 HTTPS，拒绝解析到内网/回环/保留地址的 Base URL、禁止重定向并限制响应大小；可信本地模型需显式配置 `AI_ALLOW_PRIVATE_BASE_URL`/`AI_TRUSTED_HOSTS`；
- `.env`、`.venv/`、`backend/uploads/`、`product/reference/private/` 等敏感/运行文件已列入 `.gitignore`；
- 公开仓库不提交真实密钥/Token/个人材料；CI 含依赖/安全扫描配置（Dependabot/CodeQL）与治理检查。

## 处理原则

1. 不将真实密钥、学生个人信息、上传文件、数据库导出提交到仓库；
2. 发现泄露立即旋转相关密钥、清理仓库与历史、保留审计记录；
3. 依赖/扫描高危项在下一迭代内修复并回归；
4. 不在 Issue/PR/日志中粘贴敏感数据；示例使用占位符。
