#!/usr/bin/env bash
# install.sh / uninstall.sh / update.sh 共用的插件发现与路径工具。
# 调用方需先设置 SRC（仓库根）并启用 set -euo pipefail。
#
# 维护约定：脚本保持通用，仓库或插件的差异只通过
# plugins/<名称>/plugin.json 的字段表达，不要在脚本里写死插件名。

die() {
  echo "$*" >&2
  exit 1
}

# 读取 plugin.json 的某个字段；字符串会压成一行。
plugin_manifest_field() {
  python3 - "$1" "$2" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    manifest = json.load(handle)
value = manifest.get(sys.argv[2], "")
if isinstance(value, str):
    print(" ".join(value.split()))
elif isinstance(value, (list, tuple)):
    print(" ".join(str(item) for item in value))
else:
    print(value)
PY
}

# 兼容旧版安装（未写 source）时认可的维护者名称；两个仓库共用。
LEGACY_AUTHOR_NAME="biglanmao"
# 由 discover_plugins 根据 plugin.json 的 source 字段写入。
PLUGIN_SOURCE_MARKER=""

# 发现 <仓库>/plugins/* 并校验「目录名 == manifest.name」与来源标识一致。
# 结果写入 PLUGIN_DIRS / PLUGIN_NAMES / PLUGIN_VERSIONS / PLUGIN_DESCRIPTIONS，
# 以及全局 PLUGIN_SOURCE_MARKER。
discover_plugins() {
  local src_plugins="$1" dir name version description source marker=""
  PLUGIN_DIRS=()
  PLUGIN_NAMES=()
  PLUGIN_VERSIONS=()
  PLUGIN_DESCRIPTIONS=()
  [ -d "$src_plugins" ] || die "未找到 $src_plugins，请在插件集合仓库中运行该脚本。"
  for dir in "$src_plugins"/*/; do
    dir="${dir%/}"
    [ -f "$dir/plugin.json" ] || continue
    name="$(plugin_manifest_field "$dir/plugin.json" name)"
    version="$(plugin_manifest_field "$dir/plugin.json" version)"
    description="$(plugin_manifest_field "$dir/plugin.json" description)"
    source="$(plugin_manifest_field "$dir/plugin.json" source)"
    if [ "$name" != "$(basename "$dir")" ]; then
      die "$dir/plugin.json 的 name=$name 与目录名不一致，请修正后再试。"
    fi
    if [ -z "$source" ]; then
      die "$dir/plugin.json 缺少 source 来源标识，请在清单中补齐后再试。"
    fi
    if [ -z "$marker" ]; then
      marker="$source"
    elif [ "$marker" != "$source" ]; then
      die "$dir/plugin.json 的 source=$source 与同仓库其它插件（$marker）不一致，请统一后再试。"
    fi
    PLUGIN_DIRS+=("$dir")
    PLUGIN_NAMES+=("$name")
    PLUGIN_VERSIONS+=("$version")
    PLUGIN_DESCRIPTIONS+=("$description")
  done
  [ "${#PLUGIN_DIRS[@]}" -gt 0 ] || die "$src_plugins 下没有找到任何 plugin.json。"
  PLUGIN_SOURCE_MARKER="$marker"
}

# 按逗号分隔的名称过滤 PLUGIN_* 数组；未知名直接失败，避免「以为处理了其实没处理」。
select_plugins() {
  local select="$1" wanted found i
  local selected_dirs=() selected_names=() selected_versions=() selected_descriptions=()
  [ -n "$select" ] || return 0
  IFS=',' read -r -a WANTED <<< "$select"
  for wanted in "${WANTED[@]}"; do
    wanted="$(printf '%s' "$wanted" | tr -d '[:space:]')"
    [ -n "$wanted" ] || continue
    found=0
    for i in "${!PLUGIN_NAMES[@]}"; do
      if [ "${PLUGIN_NAMES[$i]}" = "$wanted" ]; then
        selected_dirs+=("${PLUGIN_DIRS[$i]}")
        selected_names+=("${PLUGIN_NAMES[$i]}")
        selected_versions+=("${PLUGIN_VERSIONS[$i]}")
        selected_descriptions+=("${PLUGIN_DESCRIPTIONS[$i]}")
        found=1
        break
      fi
    done
    [ "$found" -eq 1 ] || die "未找到插件：$wanted（可用：${PLUGIN_NAMES[*]}）"
  done
  [ "${#selected_names[@]}" -gt 0 ] || die "--only 没有解析出任何插件名：$select"
  PLUGIN_DIRS=("${selected_dirs[@]}")
  PLUGIN_NAMES=("${selected_names[@]}")
  PLUGIN_VERSIONS=("${selected_versions[@]}")
  PLUGIN_DESCRIPTIONS=("${selected_descriptions[@]}")
}

default_plugins_root() {
  echo "${OPENHARNESS_CONFIG_DIR:-$HOME/.openharness}/plugins"
}

project_plugins_root() {
  echo "$PWD/.openharness/plugins"
}

ohmo_plugins_root() {
  echo "${OHMO_WORKSPACE:-$HOME/.ohmo}/plugins"
}

# 把 --user / --project / --ohmo（scope）或位置参数（positional）解析为插件根目录。
resolve_plugins_root() {
  local scope="$1" positional="$2"
  if [ -n "$scope" ] && [ -n "$positional" ]; then
    die "不能同时指定 --user/--project/--ohmo 与自定义插件根目录：$positional"
  fi
  case "$scope" in
    "") echo "${positional:-$(default_plugins_root)}" ;;
    user) echo "$(default_plugins_root)" ;;
    project) echo "$(project_plugins_root)" ;;
    ohmo) echo "$(ohmo_plugins_root)" ;;
    *) die "未知安装范围：$scope" ;;
  esac
}

# 判断目录是否是本仓库的插件：目录名 == manifest.name，且带本仓库来源标识。
# 兼容旧版安装（未写 source，但 author.name 是本仓库维护者）。
is_our_plugin() {
  local dir="$1" expected="$2"
  [ -f "$dir/plugin.json" ] || return 1
  [ -n "$PLUGIN_SOURCE_MARKER" ] || return 1
  python3 - "$dir/plugin.json" "$expected" "$PLUGIN_SOURCE_MARKER" "$LEGACY_AUTHOR_NAME" <<'PY'
import json
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        manifest = json.load(handle)
except Exception:
    sys.exit(1)

if not isinstance(manifest, dict) or manifest.get("name") != sys.argv[2]:
    sys.exit(1)

if "source" in manifest:
    sys.exit(0 if manifest.get("source") == sys.argv[3] else 1)

author = manifest.get("author")
if isinstance(author, dict) and author.get("name") == sys.argv[4]:
    sys.exit(0)
sys.exit(1)
PY
}
