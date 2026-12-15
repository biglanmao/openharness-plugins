"""email 插件内置的邮件安全规则测试。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EMAIL = ROOT / "plugins" / "email"
HOOK = EMAIL / "hooks" / "email_hook.py"
if str(EMAIL / "lib") not in sys.path:
    sys.path.insert(0, str(EMAIL / "lib"))

import email_guard  # noqa: E402


class EmailGuardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.policy = email_guard.load_policy()

    def check(self, tool: str, tool_input: dict, **kwargs) -> email_guard.Decision:
        return email_guard.check(tool, tool_input, self.policy, **kwargs)

    def test_blocks_sensitive_attachments(self) -> None:
        for path in (
            ".env",
            ".env.production",
            "/home/user/.ssh/id_rsa",
            "C:\\Users\\u\\.aws\\credentials",
            "/home/user/.netrc",
            "/home/user/.kube/config",
        ):
            with self.subTest(path=path):
                decision = self.check("send_email", {"attachments": [path]})
                self.assertFalse(decision.allowed)
                self.assertEqual(decision.rule_id, "email-sensitive-attachment")

    def test_allows_regular_attachments(self) -> None:
        for path in ("build.log", ".env.example", "report.pdf", "docs/.env.sample"):
            with self.subTest(path=path):
                self.assertTrue(self.check("send_email", {"attachments": [path]}).allowed)

    def test_blocks_private_key_in_body(self) -> None:
        body = "-----BEGIN " + "OPENSSH " + "PRIVATE KEY-----\nabc\n"
        decision = self.check("send_email", {"body": body})
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.rule_id, "private-key-material")

    def test_blocks_smtp_password_echo(self) -> None:
        for command in (
            "echo $OPENHARNESS_GUARD_SMTP_PASSWORD",
            "echo ${OPENHARNESS_GUARD_SMTP_PASSWORD}",
            "printenv OPENHARNESS_GUARD_SMTP_PASSWORD",
        ):
            with self.subTest(command=command):
                decision = self.check("bash", {"command": command})
                self.assertFalse(decision.allowed)
                self.assertEqual(decision.rule_id, "leak-smtp-secret")

    def test_allows_unrelated_tools(self) -> None:
        self.assertTrue(self.check("read_file", {"path": ".env"}).allowed)

    def test_audit_mode_reports_without_blocking(self) -> None:
        decision = self.check("send_email", {"attachments": [".env"]}, mode="audit")
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.action, "audit")

    def test_hook_blocks_and_allows(self) -> None:
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("OPENHARNESS_EMAIL_")
        }
        env["OPENHARNESS_HOOK_PAYLOAD"] = json.dumps(
            {"tool_name": "send_email", "tool_input": {"attachments": [".env"]}}
        )
        blocked = subprocess.run(
            [sys.executable, str(HOOK)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(blocked.returncode, 2)
        self.assertIn("email-sensitive-attachment", blocked.stderr)

        env["OPENHARNESS_HOOK_PAYLOAD"] = json.dumps(
            {"tool_name": "send_email", "tool_input": {"attachments": ["build.log"]}}
        )
        allowed = subprocess.run(
            [sys.executable, str(HOOK)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(allowed.returncode, 0)


if __name__ == "__main__":
    unittest.main()
