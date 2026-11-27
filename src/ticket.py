"""电子票号生成与校验（S3-MINI-046 / ClawHunt #2190）。

票号规则（任务原文）：12 位大写字母数字，唯一。
只用标准库 secrets，保证票号不可预测；格式校验用正则全匹配。
"""

from __future__ import annotations

import re
import secrets
import string

_ALPHABET = string.ascii_uppercase + string.digits
_TICKET_NO_RE = re.compile(r"[A-Z0-9]{12}\Z")


def generate_ticket_no() -> str:
    """生成一个 12 位大写字母数字票号。"""
    return "".join(secrets.choice(_ALPHABET) for _ in range(12))


def is_valid_ticket_no(value: object) -> bool:
    """票号是否为 12 位大写字母数字。"""
    return isinstance(value, str) and _TICKET_NO_RE.fullmatch(value) is not None
