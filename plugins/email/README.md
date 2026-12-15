# email

OpenHarness 插件：提供 `send_email` 工具，通过 SMTP 发送文本与文件附件，并附带 SMTP 配置
向导、斜杠命令 `/email:email` 与邮件外发安全保护。

## 使用

```text
send_email(
  to=["you@example.com"],
  subject="构建完成",
  body="部署已结束，日志见附件。",
  attachments=["build.log"]
)
```

## 配置

推荐用向导配置（授权码隐藏输入、文件权限 600）：

```bash
# 仓库内直接运行
python3 plugins/email/scripts/email-config.py setup

# 安装后
python3 ~/.openharness/plugins/email/scripts/email-config.py setup
```

向导支持 `qq`、`163`、`126`、`gmail`、`outlook` 与自定义 SMTP 预设，也支持：

```bash
python3 plugins/email/scripts/email-config.py show
python3 plugins/email/scripts/email-config.py test
python3 plugins/email/scripts/email-config.py test --send-to you@example.com
```

配置文件默认写入 `${OPENHARNESS_CONFIG_DIR:-$HOME/.openharness}/email.json`。
环境变量优先级高于配置文件：

| 变量 | 作用 |
| --- | --- |
| `OPENHARNESS_GUARD_EMAIL_CONFIG` | 指定配置文件路径 |
| `OPENHARNESS_GUARD_SMTP_HOST` | SMTP 主机 |
| `OPENHARNESS_GUARD_SMTP_PORT` | 端口，默认随加密方式：465 / 587 / 25 |
| `OPENHARNESS_GUARD_SMTP_SECURITY` | `ssl`、`starttls` 或 `none` |
| `OPENHARNESS_GUARD_SMTP_USER` | 登录用户名 |
| `OPENHARNESS_GUARD_SMTP_PASSWORD` | 授权码或应用专用密码 |
| `OPENHARNESS_GUARD_SMTP_FROM` | 发件人地址 |
| `OPENHARNESS_GUARD_SMTP_TIMEOUT` | 连接超时秒数，默认 30 |
| `OPENHARNESS_GUARD_EMAIL_ALLOWLIST` | 收件人白名单，如 `a@b.com,@corp.com`；留空不限制 |
| `OPENHARNESS_GUARD_EMAIL_MAX_BYTES` | 附件总大小上限，默认 20 MiB |

示例配置见 `examples/email.example.json`。

## 安全保护

插件自带 `pre_tool_use` hook（`hooks/email_hook.py` + `policies/default.json`），在工具
调用前拦截三类敏感行为：

- 通过 `send_email` 发送 `.env`、SSH 私钥、云凭证等敏感附件（`email-sensitive-attachment`）
- 在邮件正文中包含私钥内容（`private-key-material`）
- 在 `bash` 命令中展开或打印 `OPENHARNESS_GUARD_SMTP_PASSWORD`（`leak-smtp-secret`）

规则按工具名和指定字段匹配，不依赖其他插件；规则文件可用 `OPENHARNESS_EMAIL_POLICY`
覆盖，模式可用环境变量 `OPENHARNESS_EMAIL_GUARD_MODE` 设为 `off`、`audit` 或 `enforce`。
hook 在非默认安装位置时可用 `OPENHARNESS_EMAIL_ROOT` 指定插件目录或插件根。

## 安装

在仓库根运行：

```bash
./scripts/install.sh --only email
```

安装后启动 `oh`，运行 `/plugin` 或 `/reload-plugins` 确认已加载；配置 SMTP 后可运行
`/email:email status` 验证。
