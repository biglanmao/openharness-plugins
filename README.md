# oh-plugins

懒先生的 OpenHarness 插件集合。

每个插件独立放在 `plugins/<名称>/` 下，各自带一份 `plugin.json`，可以整包装，也可以
只挑需要的装。仓库提供统一的安装、更新与卸载脚本；插件本身只依赖 OpenHarness
提供的运行时。

## 插件

| 插件 | 类型 | 能力 |
| --- | --- | --- |
| [`ask_image`](plugins/ask_image/) | 工具 | 就图片内容回答一个具体问题，适合读取报错、按钮文案、表格等定向信息 |
| [`guard-email`](plugins/guard-email/) | 工具 + 命令 | 通过 SMTP 发送文本与文件附件，附配置向导和 `/guard-email:email` 命令 |

### ask_image

继承内置 `image_to_text` 的图片加载、视觉模型调用与只读语义，只把
「描述这张图」换成「回答这个问题」。

```text
ask_image(
  image_path="screenshot.png",
  question="这个错误弹窗写了什么？",
  context="CI 失败日志截图，请按 JSON 输出 {error, line}"
)
```

参数：

- `image_path` / `image_data`：二选一，本地图片路径或 Base64 数据
- `question`：要回答的问题
- `context`：可选，补充背景或输出格式
- `media_type`、`max_tokens`：与 `image_to_text` 相同

需要先在 OpenHarness 设置里配置视觉模型：`vision.model` 与 `vision.api_key`。

### guard-email

提供 `send_email` 工具，并附带 SMTP 配置向导与斜杠命令 `/guard-email:email`。

```text
send_email(
  to=["you@example.com"],
  subject="构建完成",
  body="部署已结束，日志见附件。",
  attachments=["build.log"]
)
```

配置（推荐向导，授权码隐藏输入、文件权限 600）：

```bash
# 仓库内直接运行
python3 plugins/guard-email/scripts/guard-config.py setup

# 安装后
python3 ~/.openharness/plugins/guard-email/scripts/guard-config.py setup
```

向导支持 `qq`、`163`、`126`、`gmail`、`outlook` 与自定义 SMTP 预设，也支持：

```bash
python3 plugins/guard-email/scripts/guard-config.py show
python3 plugins/guard-email/scripts/guard-config.py test
python3 plugins/guard-email/scripts/guard-config.py test --send-to you@example.com
```

配置文件默认写入 `${OPENHARNESS_CONFIG_DIR:-$HOME/.openharness}/guard-email.json`。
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

> `guard-email` 可以单独使用。若同时安装了 `guard`，敏感附件与私钥外发会被 guard 的
> 策略拦截；未安装时没有这层保护。

## 环境要求

- OpenHarness
- Python 3.10+（插件代码使用了 `str | None` 等新语法）
- `bash` 与 `tar`（仅安装/更新/卸载脚本需要）

## 安装

```bash
./scripts/install.sh --list               # 查看仓库里的插件
./scripts/install.sh                      # 安装全部插件到 ~/.openharness/plugins
./scripts/install.sh --only ask_image     # 只安装一个插件（可逗号分隔）
./scripts/install.sh --link               # 软链接安装，改代码立即生效
./scripts/install.sh --force              # 覆盖已有安装
./scripts/install.sh /custom/plugins      # 安装到自定义插件根目录
```

安装完成后启动 `oh`，运行 `/plugin` 或 `/reload-plugins` 确认插件已加载。

## 更新与卸载

```bash
./scripts/update.sh                       # 把已安装的插件更新为当前 checkout
./scripts/update.sh --only ask_image
./scripts/update.sh --dry-run             # 只打印将要更新什么

./scripts/uninstall.sh --list             # 查看安装状态
./scripts/uninstall.sh --only ask_image   # 只卸载指定插件
./scripts/uninstall.sh --dry-run          # 演练，不实际删除
./scripts/uninstall.sh                    # 卸载本仓库安装的全部插件
```

约定：

- 只操作「`plugin.json` 的 `name` 与目录名一致，且带本仓库来源标识 `source: openharness-plugins`」
  的目标（旧版安装缺少 `source` 时兼容 `author.name = biglanmao`）。
- 同名但缺少来源标识的目录视为外部插件，即使 `install.sh --force` 也拒绝覆盖。
- 软链接安装只删除链接本身，不会动仓库文件。
- 卸载不会删除 `~/.openharness/guard-email.json` 等用户配置或审计日志。
- 生命周期脚本保持通用；插件差异只通过 `plugin.json` 字段表达，不要在脚本里写死
  插件名。

## 目录结构

```text
.
├── plugins/
│   ├── ask_image/
│   │   ├── plugin.json
│   │   └── tools/ask_image.py
│   └── guard-email/
│       ├── plugin.json
│       ├── tools/send_email.py
│       ├── lib/mailer.py
│       ├── scripts/guard-config.py
│       ├── commands/email.md
│       └── examples/guard-email.example.json
├── scripts/
│   ├── common.sh
│   ├── install.sh
│   ├── update.sh
│   └── uninstall.sh
└── tests/
    ├── test_plugin_layout.py
    └── test_lifecycle_scripts.py
```

## 开发

```bash
python3 -m unittest discover -s tests -v
```

新增插件：

1. 新建 `plugins/<名称>/plugin.json`，`name` 必须与目录名一致，并写入
   `"source": "openharness-plugins"`。
2. 按需添加 `tools/`、`commands/`、`skills/` 等扩展目录，并在清单里声明。
3. 同步更新 `tests/test_plugin_layout.py`，然后跑一遍上面的测试。

清单里的可选安装提示字段（由生命周期脚本读取，无需改脚本）：

- `install_hint`：安装完成后打印的提示；
- `uninstall_hint`：卸载完成后打印的提示；
- `hook_root_env`：带 hook 的插件在非默认安装位置提示使用的环境变量名。

安装、卸载与测试都依赖「目录名 == `plugin.json` 的 `name`」与同一仓库 `source` 一致
这两条约定，新增插件时不要破坏它们。

## 许可

[MIT](LICENSE)
