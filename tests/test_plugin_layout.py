"""插件集合布局测试：清单合法、目录自包含、插件名与目录名一致。"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGINS = ROOT / "plugins"
SOURCE_MARKER = "openharness-plugins"


def discover_plugins() -> list[Path]:
    """返回 plugins/ 下所有带 plugin.json 的插件目录。"""
    return sorted(path for path in PLUGINS.glob("*/plugin.json"))


class PluginCollectionTest(unittest.TestCase):
    def test_plugins_directory_exists(self) -> None:
        self.assertTrue(PLUGINS.is_dir(), "仓库根应为插件集合，插件放在 plugins/<名称>/")

    def test_every_plugin_has_valid_manifest(self) -> None:
        manifests = discover_plugins()
        self.assertTrue(manifests, "plugins/ 下没有任何插件")
        names = []
        for manifest_path in manifests:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            plugin_root = manifest_path.parent
            self.assertEqual(
                manifest["name"],
                plugin_root.name,
                f"{manifest_path} 的 name 必须与目录名一致（安装脚本依赖该约定）",
            )
            self.assertEqual(
                manifest.get("source"),
                SOURCE_MARKER,
                f"{plugin_root} 缺少本仓库来源标识 source",
            )
            self.assertTrue(manifest["version"], f"{plugin_root} 缺少 version")
            self.assertTrue(manifest["description"], f"{plugin_root} 缺少 description")
            for key in ("skills_dir", "tools_dir", "hooks_file", "mcp_file"):
                if key in manifest:
                    self.assertTrue(
                        (plugin_root / manifest[key]).exists(),
                        f"{plugin_root} 缺少 {manifest[key]}",
                    )
            names.append(manifest["name"])
        self.assertEqual(len(names), len(set(names)), "插件名称重复")

    def test_every_plugin_has_docs(self) -> None:
        """每个插件在自身目录下维护 README，根 README 只做集合总览。"""
        for manifest_path in discover_plugins():
            plugin_root = manifest_path.parent
            self.assertTrue(
                (plugin_root / "README.md").is_file(),
                f"{plugin_root.name} 缺少 README.md",
            )

    def test_root_readme_links_plugin_docs(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for manifest_path in discover_plugins():
            name = manifest_path.parent.name
            self.assertIn(f"plugins/{name}/README.md", readme)

    def test_each_plugin_is_self_contained(self) -> None:
        """插件必须能单独安装：清单里的路径不得指向插件目录之外。"""
        for manifest_path in discover_plugins():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            plugin_root = manifest_path.parent.resolve()
            for key in (
                "skills_dir",
                "tools_dir",
                "hooks_file",
                "mcp_file",
                "commands",
                "agents",
                "skills",
            ):
                value = manifest.get(key)
                if not isinstance(value, str):
                    continue
                target = (plugin_root / value).resolve()
                self.assertTrue(
                    str(target).startswith(str(plugin_root) + "/"),
                    f"{plugin_root.name}.{key}={value} 指向了插件目录之外",
                )
                if key.endswith("_dir") or not Path(value).suffix:
                    self.assertTrue(
                        target.is_dir(), f"{plugin_root.name} 缺少目录 {value}"
                    )
                else:
                    self.assertTrue(
                        target.is_file(), f"{plugin_root.name} 缺少文件 {value}"
                    )

    def test_repository_root_is_not_a_plugin(self) -> None:
        self.assertFalse(
            (ROOT / "plugin.json").exists(),
            "根目录不应有 plugin.json：仓库根是插件集合，不是单个插件",
        )


class PluginLayoutTest(unittest.TestCase):
    def test_email_plugin_layout(self) -> None:
        plugin = PLUGINS / "email"
        for relative in (
            "plugin.json",
            "hooks.json",
            "hooks/email_hook.py",
            "policies/default.json",
            "tools/send_email.py",
            "lib/mailer.py",
            "lib/email_guard.py",
            "scripts/email-config.py",
            "commands/email.md",
            "examples/email.example.json",
        ):
            self.assertTrue((plugin / relative).is_file(), f"email 缺少 {relative}")
        manifest = json.loads((plugin / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "email")
        self.assertEqual(manifest.get("tools_dir", "tools"), "tools")
        self.assertEqual(manifest.get("hooks_file"), "hooks.json")

    def test_ask_image_plugin_layout(self) -> None:
        plugin = PLUGINS / "ask_image"
        self.assertTrue((plugin / "tools" / "ask_image.py").is_file())
        manifest = json.loads((plugin / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "ask_image")
        self.assertEqual(manifest.get("tools_dir", "tools"), "tools")

    def test_ask_image_imports_module_not_tool_class(self) -> None:
        """加载器会实例化模块里的每个 BaseTool 子类，不能直接 import 父类工具。"""
        source = (PLUGINS / "ask_image" / "tools" / "ask_image.py").read_text(encoding="utf-8")
        self.assertIn("from openharness.tools import image_to_text_tool", source)
        self.assertNotIn("import ImageToTextTool", source)


if __name__ == "__main__":
    unittest.main()
