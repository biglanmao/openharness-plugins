# openharness-plugins

懒先生的 OpenHarness 插件集合。

每个插件独立放在 `plugins/<名称>/` 下，各自带一份 `plugin.json` 与 `README.md`，可以
整包装，也可以只挑需要的装。仓库提供统一的安装、更新与卸载脚本；插件本身只依赖
OpenHarness 提供的运行时。

## 插件

| 插件 | 类型 | 能力 |
| --- | --- | --- |
| [`ask_image`](plugins/ask_image/README.md) | 工具 | 就图片内容回答一个具体问题，适合读取报错、按钮文案、表格等定向信息 |
| [`email`](plugins/email/README.md) | 工具 + 命令 + hook | 通过 SMTP 发送文本与文件附件，附配置向导、`/email:email` 命令和邮件外发安全拦截 |

每个插件的用法、配置与注意事项见各自的 README：

- [ask_image](plugins/ask_image/README.md)
- [email](plugins/email/README.md)

## 环境要求

- 已安装 [OpenHarness](https://github.com/HKUDS/OpenHarness)，命令行里能运行 `oh`（或 `openharness`）
- `git`（克隆本仓库）
- Python 3.10+（插件代码使用了 `str | None` 等新语法，生命周期脚本也依赖 `python3`）
- `bash` 与 `tar`（仅安装/更新/卸载脚本需要）

## 安装

下面是从「只拿到一个 git 地址」到插件被 OpenHarness 加载的完整流程。

### 1. 克隆仓库

```bash
git clone https://github.com/biglanmao/openharness-plugins.git
cd openharness-plugins
```

用 SSH 也可以：`git clone git@github.com:biglanmao/openharness-plugins.git`。
已经下载过源码的话，直接 `cd` 进仓库目录，从下一步开始。

### 2. 查看仓库里有哪些插件

```bash
./scripts/install.sh --list
```

会列出每个插件的名称、版本和一句话说明，供下面的 `--only` 使用。

### 3. 安装插件

装全部插件（默认安装到用户级插件根 `~/.openharness/plugins`）：

```bash
./scripts/install.sh
```

或者只装需要的插件（名称可逗号分隔，也可重复 `--only`）：

```bash
./scripts/install.sh --only ask_image
./scripts/install.sh --only ask_image,email
```

常用选项：

```bash
./scripts/install.sh --link               # 软链接安装，改仓库代码立即生效（开发用）
./scripts/install.sh --force              # 覆盖已有的本仓库插件
./scripts/install.sh --user               # 安装到用户级插件根（默认）
./scripts/install.sh --project            # 安装到当前项目 .openharness/plugins
./scripts/install.sh --ohmo               # 安装到 ohmo 工作区插件根
./scripts/install.sh /custom/plugins      # 安装到自定义插件根目录
```

安装脚本会遍历 `plugins/*/plugin.json` 发现插件并复制到
`<插件根>/<插件名>`，同时排除 `.git`、`.venv`、`__pycache__` 等目录。已有同名但缺少本仓库
来源标识的目录会被视为外部插件，即使 `--force` 也拒绝覆盖。

各范围的目标路径：

| 选项 | 目标目录 |
| --- | --- |
| `--user`（默认） | `${OPENHARNESS_CONFIG_DIR:-$HOME/.openharness}/plugins/<插件名>` |
| `--project` | 当前目录的 `.openharness/plugins/<插件名>` |
| `--ohmo` | `${OHMO_WORKSPACE:-$HOME/.ohmo}/plugins/<插件名>` |
| 位置参数 | 你传入的插件根目录 |

`--project` 安装到当前目录的 `.openharness/plugins`，需在
`${OPENHARNESS_CONFIG_DIR:-$HOME/.openharness}/settings.json` 中开启
`allow_project_plugins` 后才会加载：

```json
{
  "allow_project_plugins": true
}
```

### 4. 验证安装

```bash
oh
```

在 `oh` 中运行：

```text
/plugin            # 列表里应出现已安装的插件，如 ask_image 0.1.0、email 0.2.0
/reload-plugins    # 修改插件或重新安装后重新加载
```

插件各自的 SMTP 配置、工具用法与注意事项见上方插件列表里的 README 链接。

### 手动安装（可选）

不使用脚本时，也可以把插件目录直接复制到插件根：

```bash
mkdir -p "${OPENHARNESS_CONFIG_DIR:-$HOME/.openharness}/plugins"
cp -R plugins/ask_image "${OPENHARNESS_CONFIG_DIR:-$HOME/.openharness}/plugins/"
```

或在 `oh` 中执行 `/plugin install /path/to/openharness-plugins/plugins/ask_image`。
脚本会额外校验清单、支持按名称挑选并过滤缓存目录，日常更推荐用脚本。

## 更新与卸载

```bash
./scripts/update.sh                       # 把已安装的插件更新为当前 checkout
./scripts/update.sh --only ask_image
./scripts/update.sh --dry-run             # 只打印将要更新什么
./scripts/update.sh --user|--project|--ohmo

./scripts/uninstall.sh --list             # 查看安装状态
./scripts/uninstall.sh --only ask_image   # 只卸载指定插件
./scripts/uninstall.sh --dry-run          # 演练，不实际删除
./scripts/uninstall.sh --user|--project|--ohmo
./scripts/uninstall.sh                    # 卸载本仓库安装的全部插件
```

约定：

- 只操作「`plugin.json` 的 `name` 与目录名一致，且带本仓库来源标识
  `source: openharness-plugins`」的目标（旧版安装缺少 `source` 时兼容
  `author.name = biglanmao`）。
- 同名但缺少来源标识的目录视为外部插件，即使 `install.sh --force` 也拒绝覆盖。
- 软链接安装只删除链接本身，不会动仓库文件。
- 卸载不会删除 `~/.openharness/email.json` 等用户配置或审计日志。
- 生命周期脚本保持通用；插件差异只通过 `plugin.json` 字段表达，不要在脚本里写死
  插件名。

## 目录结构

```text
.
├── plugins/
│   ├── ask_image/
│   │   ├── README.md
│   │   ├── plugin.json
│   │   └── tools/ask_image.py
│   └── email/
│       ├── README.md
│       ├── plugin.json
│       ├── hooks.json
│       ├── hooks/email_hook.py
│       ├── policies/default.json
│       ├── tools/send_email.py
│       ├── lib/mailer.py
│       ├── lib/email_guard.py
│       ├── scripts/email-config.py
│       ├── commands/email.md
│       └── examples/email.example.json
├── scripts/
│   ├── common.sh
│   ├── install.sh
│   ├── update.sh
│   └── uninstall.sh
└── tests/
    ├── test_email_guard.py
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
2. 新建 `plugins/<名称>/README.md`，记录该插件的用法、配置与注意事项；根 README 只做
   集合总览并链接到各插件 README。
3. 按需添加 `tools/`、`commands/`、`skills/` 等扩展目录，并在清单里声明。
4. 同步更新 `tests/test_plugin_layout.py`，然后跑一遍上面的测试。

清单里的可选安装提示字段（由生命周期脚本读取，无需改脚本）：

- `install_hint`：安装完成后打印的提示；
- `uninstall_hint`：卸载完成后打印的提示；
- `hook_root_env`：带 hook 的插件在非默认安装位置提示使用的环境变量名。

安装、卸载与测试都依赖「目录名 == `plugin.json` 的 `name`」与同一仓库 `source` 一致
这两条约定，新增插件时不要破坏它们。

## 许可

[MIT](LICENSE)
