#!/usr/bin/env bash
# 把本仓库 plugins/ 下的插件安装到插件根目录。
#
# 仓库按插件拆分：每个插件自成一包（plugins/<名称>），可以整包装，也可以只挑其中几个装。
# 脚本保持通用，不要在此写死插件名。
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=common.sh
. "$HERE/common.sh"

usage() {
  cat <<'EOF'
用法：
  ./scripts/install.sh                      # 复制安装 plugins/ 下的全部插件
  ./scripts/install.sh --list               # 列出仓库里的插件，不安装
  ./scripts/install.sh --only <插件名>      # 只安装指定插件；可逗号分隔或重复 --only
  ./scripts/install.sh --all                # 显式安装全部（默认；会重置 --only）
  ./scripts/install.sh --link               # 软链接（开发用，修改立即生效）
  ./scripts/install.sh --force              # 覆盖已有安装
  ./scripts/install.sh --user               # 安装到用户级插件根（默认）
  ./scripts/install.sh --project            # 安装到当前项目的 .openharness/plugins
  ./scripts/install.sh --ohmo               # 安装到 ohmo 工作区插件根
  ./scripts/install.sh /custom/plugins      # 安装到自定义插件根目录

默认目标（--user）：${OPENHARNESS_CONFIG_DIR:-$HOME/.openharness}/plugins/<插件名>
EOF
}

FORCE=0
LINK=0
LIST_ONLY=0
SCOPE=""
SELECT=""
POSITIONAL=()

while [ "$#" -gt 0 ]; do
  case "$1" in
    --force) FORCE=1; shift ;;
    --link) LINK=1; shift ;;
    --user) SCOPE="user"; shift ;;
    --project) SCOPE="project"; shift ;;
    --ohmo) SCOPE="ohmo"; shift ;;
    --all) SELECT=""; shift ;;
    --only)
      if [ "$#" -lt 2 ] || [ -z "$2" ]; then
        echo "--only 需要一个插件名，例如 --only <插件名> 或 --only <插件名>,<插件名>" >&2
        exit 1
      fi
      # 允许多次 --only，累加成逗号分隔的列表。
      if [ -z "$SELECT" ]; then SELECT="$2"; else SELECT="$SELECT,$2"; fi
      shift 2
      ;;
    --only=*)
      if [ -z "$SELECT" ]; then SELECT="${1#--only=}"; else SELECT="$SELECT,${1#--only=}"; fi
      shift
      ;;
    --list) LIST_ONLY=1; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "未知参数：$1" >&2; usage >&2; exit 1 ;;
    *) POSITIONAL+=("$1"); shift ;;
  esac
done

SRC="$(cd "$HERE/.." && pwd)"
SRC_PLUGINS="$SRC/plugins"
DEST_ROOT="$(resolve_plugins_root "$SCOPE" "${POSITIONAL[0]:-}")"

discover_plugins "$SRC_PLUGINS"

if [ "$LIST_ONLY" -eq 1 ]; then
  echo "可安装插件（$SRC_PLUGINS）："
  for i in "${!PLUGIN_NAMES[@]}"; do
    printf '  %-12s %-8s %s\n' "${PLUGIN_NAMES[$i]}" "${PLUGIN_VERSIONS[$i]}" "${PLUGIN_DESCRIPTIONS[$i]}"
  done
  exit 0
fi

select_plugins "$SELECT"

# 先整体检查冲突，避免装到一半失败。
# 同名但来源标识不匹配的目标视为外部插件：即使 --force 也拒绝覆盖。
CONFLICTS=()
FOREIGN=()
for name in "${PLUGIN_NAMES[@]}"; do
  dest="$DEST_ROOT/$name"
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    if is_our_plugin "$dest" "$name"; then
      CONFLICTS+=("$name")
    else
      FOREIGN+=("$name")
    fi
  fi
done
if [ "${#FOREIGN[@]}" -gt 0 ]; then
  for name in "${FOREIGN[@]}"; do
    echo "拒绝覆盖 $DEST_ROOT/$name：缺少本仓库插件来源标识（plugin.json name 须为 $name 且 source=$PLUGIN_SOURCE_MARKER，或旧版 author.name=$LEGACY_AUTHOR_NAME）。" >&2
  done
  exit 1
fi
if [ "${#CONFLICTS[@]}" -gt 0 ] && [ "$FORCE" -ne 1 ]; then
  echo "以下插件已存在于 $DEST_ROOT：${CONFLICTS[*]}" >&2
  echo "如需覆盖，请运行：$0 --force（软链接请用 --force --link）" >&2
  exit 1
fi

mkdir -p "$DEST_ROOT"

if [ "$LINK" -eq 1 ] && { [ "$(uname -s)" = "Windows_NT" ] || [[ "${OS:-}" == Windows_NT ]]; }; then
  echo "Windows 下软链接可能需要开发者模式或管理员权限；失败时请改用复制安装。" >&2
fi

for i in "${!PLUGIN_DIRS[@]}"; do
  dir="${PLUGIN_DIRS[$i]}"
  name="${PLUGIN_NAMES[$i]}"
  dest="$DEST_ROOT/$name"

  if [ -e "$dest" ] || [ -L "$dest" ]; then
    rm -rf "$dest"
  fi

  if [ "$LINK" -eq 1 ]; then
    ln -s "$dir" "$dest"
    echo "已创建软链接：$dest -> $dir"
  else
    mkdir -p "$dest"
    tar -C "$dir" \
      --exclude=.git \
      --exclude=.venv \
      --exclude=__pycache__ \
      --exclude='*.pyc' \
      --exclude=.pytest_cache \
      -cf - . | tar -C "$dest" -xf -
    # 安装后的脚本需要可执行位；tar 已保留权限，这里兜底。
    find "$dest" -type f \( -name '*.py' -o -name '*.sh' \) \
      -path '*/scripts/*' -exec chmod +x {} + 2>/dev/null || true
    find "$dest/hooks" -type f -name '*.py' -exec chmod +x {} + 2>/dev/null || true
    echo "已复制 $name 到 $dest"
  fi
done

echo
echo "已安装插件：${PLUGIN_NAMES[*]}（$DEST_ROOT）"
echo "未安装的插件不会加载；需要更多插件时重跑本脚本并加 --only <名称>。"
echo "下一步："
DEFAULT_USER_ROOT="$(default_plugins_root)"
OHMO_ROOT="$(ohmo_plugins_root)"
if [ "$LINK" -eq 0 ] && [ "$DEST_ROOT" != "$DEFAULT_USER_ROOT" ] && [ "$DEST_ROOT" != "$OHMO_ROOT" ]; then
  for i in "${!PLUGIN_DIRS[@]}"; do
    hook_root_env="$(plugin_manifest_field "${PLUGIN_DIRS[$i]}/plugin.json" hook_root_env)"
    [ -n "$hook_root_env" ] || continue
    echo "  * 非默认安装位置，${PLUGIN_NAMES[$i]} 的 hook 需要显式指路：export $hook_root_env=\"$DEST_ROOT/${PLUGIN_NAMES[$i]}\""
  done
fi
PROJECT_ROOT="$(project_plugins_root)"
if [ "$DEST_ROOT" = "$PROJECT_ROOT" ]; then
  echo "  * 已安装到当前项目的 .openharness/plugins；需在 ${OPENHARNESS_CONFIG_DIR:-$HOME/.openharness}/settings.json 开启 allow_project_plugins 后才会加载"
elif [ "$DEST_ROOT" = "$OHMO_ROOT" ]; then
  echo "  * 已安装到 ohmo 工作区，启动 ohmo 即可加载（运行 /plugin 查看）"
else
  echo "  * 启动 oh，运行 /plugin 或 /reload-plugins 确认已加载"
fi
if [ "$LINK" -eq 0 ]; then
  echo "  * 开发时可用 ./scripts/install.sh --link 软链接安装，改代码后无需重装"
fi
for i in "${!PLUGIN_DIRS[@]}"; do
  hint="$(plugin_manifest_field "${PLUGIN_DIRS[$i]}/plugin.json" install_hint)"
  if [ -n "$hint" ]; then
    echo "  * ${PLUGIN_NAMES[$i]}：$hint"
  fi
done
