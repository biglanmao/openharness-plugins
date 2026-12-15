"""install.sh / uninstall.sh / update.sh 的端到端测试。

装到临时插件根后跑真实脚本，验证结果落在磁盘上。
需要 bash 与 tar（安装脚本自身依赖），缺失时整类跳过。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALL = ROOT / "scripts" / "install.sh"
UNINSTALL = ROOT / "scripts" / "uninstall.sh"
UPDATE = ROOT / "scripts" / "update.sh"
BASH = shutil.which("bash")
TAR = shutil.which("tar")


@unittest.skipUnless(BASH and TAR, "生命周期脚本需要 bash 与 tar")
class LifecycleScriptTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.dest = self.root / "plugins"

    # --- helpers -----------------------------------------------------

    def run_script(
        self, script: Path, *args: str, cwd: Path | None = None
    ) -> subprocess.CompletedProcess:
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("OPENHARNESS_") and key != "OHMO_WORKSPACE"
        }
        env["HOME"] = str(self.root / "home")
        return subprocess.run(
            [BASH, str(script), *args],
            cwd=cwd or ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )

    def install(self, *args: str) -> subprocess.CompletedProcess:
        return self.run_script(INSTALL, *args, str(self.dest))

    def uninstall(self, *args: str) -> subprocess.CompletedProcess:
        return self.run_script(UNINSTALL, *args, str(self.dest))

    def update(self, *args: str) -> subprocess.CompletedProcess:
        return self.run_script(UPDATE, *args, str(self.dest))

    # --- install -----------------------------------------------------

    def test_install_only_selected_plugins(self) -> None:
        result = self.install("--only", "ask_image")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.dest / "ask_image" / "plugin.json").is_file())
        self.assertFalse(
            (self.dest / "guard-email").exists(),
            "--only ask_image 不应该顺带装上 guard-email",
        )

    def test_install_marks_scripts_executable(self) -> None:
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        script = self.dest / "guard-email" / "scripts" / "guard-config.py"
        self.assertTrue(os.access(script, os.X_OK), f"{script} 缺少可执行位")

    def test_existing_install_requires_force(self) -> None:
        first = self.install("--only", "ask_image")
        self.assertEqual(first.returncode, 0, first.stderr)

        second = self.install("--only", "ask_image")
        self.assertEqual(second.returncode, 1)
        self.assertIn("已存在", second.stderr)

        forced = self.install("--force", "--only", "ask_image")
        self.assertEqual(forced.returncode, 0, forced.stderr)

    def test_list_reports_every_plugin(self) -> None:
        result = self.install("--list")
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("ask_image", "guard-email"):
            self.assertIn(name, result.stdout)

    def test_force_refuses_foreign_same_name_plugin(self) -> None:
        """同名但不是本仓库的插件，即使 --force 也不能覆盖。"""
        foreign = self.dest / "ask_image"
        foreign.mkdir(parents=True)
        (foreign / "plugin.json").write_text(
            json.dumps({"name": "ask_image", "version": "9.9.9"}), encoding="utf-8"
        )
        keep = foreign / "KEEP"
        keep.write_text("do not touch", encoding="utf-8")

        result = self.install("--force", "--only", "ask_image")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("拒绝覆盖", result.stderr)
        self.assertTrue(keep.is_file())

    @unittest.skipIf(os.name == "nt", "Windows 下软链接需要额外权限")
    def test_link_install_works(self) -> None:
        result = self.install("--link", "--only", "ask_image")

        self.assertEqual(result.returncode, 0, result.stderr)
        installed = self.dest / "ask_image"
        self.assertTrue(installed.is_symlink())
        self.assertEqual(installed.resolve(), (ROOT / "plugins" / "ask_image").resolve())

    def test_user_scope_installs_under_home(self) -> None:
        result = self.run_script(INSTALL, "--user", "--only", "ask_image")

        self.assertEqual(result.returncode, 0, result.stderr)
        installed = self.root / "home" / ".openharness" / "plugins" / "ask_image" / "plugin.json"
        self.assertTrue(installed.is_file())

    def test_project_scope_installs_in_current_project(self) -> None:
        result = self.run_script(
            INSTALL, "--project", "--only", "ask_image", cwd=self.root
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        installed = self.root / ".openharness" / "plugins" / "ask_image" / "plugin.json"
        self.assertTrue(installed.is_file())
        self.assertIn("allow_project_plugins", result.stdout)

    def test_ohmo_scope_installs_in_workspace(self) -> None:
        result = self.run_script(INSTALL, "--ohmo", "--only", "ask_image")

        self.assertEqual(result.returncode, 0, result.stderr)
        installed = self.root / "home" / ".ohmo" / "plugins" / "ask_image" / "plugin.json"
        self.assertTrue(installed.is_file())

    def test_scope_conflicts_with_custom_root(self) -> None:
        result = self.run_script(
            INSTALL, "--project", "--only", "ask_image", str(self.dest)
        )

        self.assertEqual(result.returncode, 1)
        self.assertIn("不能同时指定", result.stderr)

    # --- uninstall ---------------------------------------------------

    def test_uninstall_removes_only_selected_plugin(self) -> None:
        self.install("--only", "ask_image,guard-email")
        result = self.uninstall("--only", "ask_image")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.dest / "ask_image").exists())
        self.assertTrue((self.dest / "guard-email" / "plugin.json").is_file())

    def test_uninstall_all_plugins(self) -> None:
        self.install("--only", "ask_image,guard-email")
        result = self.uninstall()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([p.name for p in self.dest.iterdir()], [])

    def test_uninstall_dry_run_keeps_files(self) -> None:
        self.install("--only", "ask_image")
        result = self.uninstall("--dry-run", "--only", "ask_image")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("演练模式", result.stdout)
        self.assertTrue((self.dest / "ask_image" / "plugin.json").is_file())

    def test_uninstall_skips_foreign_directory(self) -> None:
        foreign = self.dest / "ask_image"
        foreign.mkdir(parents=True)
        (foreign / "plugin.json").write_text(
            json.dumps({"name": "not-ask-image", "version": "9.9.9"}), encoding="utf-8"
        )

        result = self.uninstall("--only", "ask_image")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("不是本仓库的插件", result.stderr)
        self.assertTrue((foreign / "plugin.json").is_file())

    def test_uninstall_skips_same_name_foreign_plugin(self) -> None:
        """同名但缺少本仓库来源标识的目录不能删。"""
        foreign = self.dest / "ask_image"
        foreign.mkdir(parents=True)
        (foreign / "plugin.json").write_text(
            json.dumps({"name": "ask_image", "version": "9.9.9"}), encoding="utf-8"
        )

        result = self.uninstall("--only", "ask_image")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("不是本仓库的插件", result.stderr)
        self.assertTrue((foreign / "plugin.json").is_file())

    def test_uninstall_accepts_legacy_install_without_source(self) -> None:
        self.install("--only", "ask_image")
        manifest_path = self.dest / "ask_image" / "plugin.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest.pop("source")
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

        result = self.uninstall("--only", "ask_image")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.dest / "ask_image").exists())

    @unittest.skipIf(os.name == "nt", "Windows 下软链接需要额外权限")
    def test_uninstall_removes_symlink_but_keeps_repo(self) -> None:
        self.install("--link", "--only", "ask_image")
        self.assertTrue((self.dest / "ask_image").is_symlink())

        result = self.uninstall("--only", "ask_image")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.dest / "ask_image").exists())
        self.assertTrue((ROOT / "plugins" / "ask_image" / "plugin.json").is_file())

    def test_uninstall_list_reports_state(self) -> None:
        self.install("--only", "ask_image")
        result = self.uninstall("--list")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ask_image", result.stdout)
        self.assertIn("复制", result.stdout)
        self.assertIn("未安装", result.stdout)  # guard-email 没装

    # --- update ------------------------------------------------------

    def test_update_reinstalls_copy_install(self) -> None:
        self.install("--only", "ask_image")
        marker = self.dest / "ask_image" / "MARKER"
        marker.write_text("stale", encoding="utf-8")

        result = self.update()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("更新 ask_image", result.stdout)
        self.assertFalse(marker.exists(), "重装应清掉旧文件")

    def test_update_does_not_install_missing_plugins(self) -> None:
        self.install("--only", "ask_image")

        result = self.update()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("未安装", result.stdout)
        self.assertFalse((self.dest / "guard-email").exists())

    @unittest.skipIf(os.name == "nt", "Windows 下软链接需要额外权限")
    def test_update_skips_symlink_install(self) -> None:
        self.install("--link", "--only", "ask_image")

        result = self.update()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("软链接安装", result.stdout)
        self.assertTrue((self.dest / "ask_image").is_symlink())

    def test_update_dry_run_changes_nothing(self) -> None:
        self.install("--only", "ask_image")
        marker = self.dest / "ask_image" / "MARKER"
        marker.write_text("stale", encoding="utf-8")

        result = self.update("--dry-run")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("演练模式", result.stdout)
        self.assertTrue(marker.exists())

    def test_update_skips_same_name_foreign_plugin(self) -> None:
        foreign = self.dest / "ask_image"
        foreign.mkdir(parents=True)
        (foreign / "plugin.json").write_text(
            json.dumps({"name": "ask_image", "version": "9.9.9"}), encoding="utf-8"
        )

        result = self.update("--only", "ask_image")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("跳过", result.stderr)
        self.assertEqual(
            json.loads((foreign / "plugin.json").read_text(encoding="utf-8"))["version"],
            "9.9.9",
        )

    def test_update_migrates_legacy_install_without_source(self) -> None:
        """旧版安装没有 source 字段，但 author.name 匹配时仍可更新并补上 source。"""
        self.install("--only", "ask_image")
        manifest_path = self.dest / "ask_image" / "plugin.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest.pop("source")
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

        result = self.update("--only", "ask_image")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("更新 ask_image", result.stdout)
        installed = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(installed["source"], "openharness-plugins")


if __name__ == "__main__":
    unittest.main()
