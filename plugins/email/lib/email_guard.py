"""邮件插件的轻量安全规则引擎：在工具调用前拦截敏感的邮件外发行为。

只依赖 Python 标准库，供 pre_tool_use hook 与测试导入。规则文件查找顺序：

1. 显式传入的 ``path``
2. 环境变量 ``OPENHARNESS_EMAIL_POLICY``
3. 插件内置的 ``policies/default.json``
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator, Mapping

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_POLICY_PATH = PLUGIN_ROOT / "policies" / "default.json"

VALID_MODES = ("off", "audit", "enforce")
DEFAULT_MODE = "enforce"

_COMPILED: dict[str, re.Pattern[str]] = {}


class PolicyError(RuntimeError):
    """规则文件缺失或格式错误。"""


@dataclass(frozen=True)
class Decision:
    """一次规则判定的结果。"""

    allowed: bool
    action: str
    tool_name: str
    rule_id: str | None = None
    reason: str = ""
    matched: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "action": self.action,
            "tool_name": self.tool_name,
            "rule_id": self.rule_id,
            "reason": self.reason,
            "matched": self.matched,
        }


def load_policy(path: str | Path | None = None) -> dict[str, Any]:
    """读取并校验规则文件。"""
    configured = path or os.environ.get("OPENHARNESS_EMAIL_POLICY") or DEFAULT_POLICY_PATH
    policy_path = Path(configured).expanduser()
    try:
        data = json.loads(policy_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PolicyError(f"无法读取规则文件 {policy_path}：{exc}") from exc
    _validate_policy(data, policy_path)
    return data


def _validate_policy(data: Any, path: Path) -> None:
    if not isinstance(data, dict):
        raise PolicyError(f"规则文件 {path} 顶层必须是对象")
    mode = data.get("mode", DEFAULT_MODE)
    if mode not in VALID_MODES:
        raise PolicyError(f"规则文件 {path} 的 mode 必须是 {VALID_MODES} 之一")
    rules = data.get("rules")
    if not isinstance(rules, list):
        raise PolicyError(f"规则文件 {path} 必须包含 rules 数组")
    for index, rule in enumerate(rules):
        if not isinstance(rule, dict):
            raise PolicyError(f"第 {index} 条规则必须是对象")
        for key in ("id", "regex"):
            if not isinstance(rule.get(key), str) or not rule[key].strip():
                raise PolicyError(f"第 {index} 条规则缺少字符串字段 {key}")
        action = rule.get("action", "deny")
        if action not in ("deny", "warn"):
            raise PolicyError(f"规则 {rule['id']} 的 action 必须是 deny 或 warn")
        try:
            re.compile(rule["regex"])
        except re.error as exc:
            raise PolicyError(f"规则 {rule['id']} 的正则无效：{exc}") from exc


def resolve_mode(policy: Mapping[str, Any] | None = None, mode: str | None = None) -> str:
    candidate = (
        mode
        or os.environ.get("OPENHARNESS_EMAIL_GUARD_MODE")
        or (policy or {}).get("mode")
        or DEFAULT_MODE
    )
    candidate = str(candidate).lower()
    return candidate if candidate in VALID_MODES else DEFAULT_MODE


def _compiled(pattern: str) -> re.Pattern[str]:
    regex = _COMPILED.get(pattern)
    if regex is None:
        regex = re.compile(pattern)
        _COMPILED[pattern] = regex
    return regex


def _iter_strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _iter_strings(item)
    elif isinstance(value, (list, tuple, set)):
        for item in value:
            yield from _iter_strings(item)
    elif isinstance(value, bool):
        yield "true" if value else "false"
    elif value is not None:
        yield str(value)


def _candidate_texts(rule: Mapping[str, Any], tool_input: Mapping[str, Any]) -> Iterator[str]:
    fields = rule.get("fields")
    if isinstance(fields, list) and fields:
        for field in fields:
            if field in tool_input:
                yield from _iter_strings(tool_input[field])
    else:
        yield from _iter_strings(tool_input)


def _tool_matches(rule: Mapping[str, Any], tool_name: str) -> bool:
    patterns = rule.get("tools") or ["*"]
    if not isinstance(patterns, list):
        patterns = [patterns]
    lowered = tool_name.lower()
    return any(fnmatch.fnmatchcase(lowered, str(pattern).lower()) for pattern in patterns)


def check(
    tool_name: str,
    tool_input: Mapping[str, Any] | None = None,
    policy: Mapping[str, Any] | None = None,
    *,
    mode: str | None = None,
) -> Decision:
    """按规则检查一次工具调用。"""
    policy = policy if policy is not None else load_policy()
    active_mode = resolve_mode(policy, mode)
    tool_name = str(tool_name or "")
    tool_input = tool_input if isinstance(tool_input, Mapping) else {}

    if active_mode == "off" or not tool_name:
        return Decision(allowed=True, action="allow", tool_name=tool_name)

    for rule in policy.get("rules", []):
        if not isinstance(rule, Mapping) or not _tool_matches(rule, tool_name):
            continue
        regex = _compiled(str(rule["regex"]))
        for text in _candidate_texts(rule, tool_input):
            variants = {text}
            if "\\" in text:
                variants.add(text.replace("\\", "/"))
            for variant in variants:
                match = regex.search(variant)
                if match is None:
                    continue
                rule_id = str(rule["id"])
                reason = str(rule.get("reason") or rule.get("description") or "命中邮件安全规则")
                matched = match.group(0)[:200]
                if rule.get("action", "deny") == "warn":
                    return Decision(True, "warn", tool_name, rule_id, reason, matched)
                if active_mode == "audit":
                    return Decision(True, "audit", tool_name, rule_id, reason, matched)
                return Decision(False, "deny", tool_name, rule_id, reason, matched)

    return Decision(allowed=True, action="allow", tool_name=tool_name)
