"""票号生成与校验测试。"""

from __future__ import annotations

import re

from src.ticket import generate_ticket_no, is_valid_ticket_no


def test_generate_ticket_no_is_12_upper_alnum():
    for _ in range(50):
        no = generate_ticket_no()
        assert re.fullmatch(r"[A-Z0-9]{12}", no) is not None
        assert is_valid_ticket_no(no)


def test_generate_ticket_no_is_unique_in_batch():
    batch = {generate_ticket_no() for _ in range(200)}
    assert len(batch) == 200


def test_is_valid_ticket_no_rejects_bad_values():
    assert not is_valid_ticket_no("abc123456789")  # 小写
    assert not is_valid_ticket_no("ABC12345678")  # 11 位
    assert not is_valid_ticket_no("ABC1234567890")  # 13 位
    assert not is_valid_ticket_no("ABC-12345678")  # 含连字符
    assert not is_valid_ticket_no(None)
    assert not is_valid_ticket_no(123456789012)
