#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""变异自证：证明测试真能抓住回归，不是恒绿。

A 相：原样跑 pytest 全过。
B 相：依次注入 3 个变异（每次只改一处，跑完立即恢复并核对 SHA256）：
  M1 部分唯一索引谓词改成只拦 cancelled，预期
     test_duplicate_confirmed_signup_rejected 失败；
  M2 删掉 EventCheckin.signup_id 的 unique，预期
     test_checkin_second_insert_fails 失败；
  M3 关掉 form_snapshot 联系方式键校验，预期
     test_form_snapshot_contact_keys_rejected 失败。
任一相不符合预期即 exit 1；全部符合打印 MUTATION CHECK: PASS。
用法：python3 scripts/mutation_check.py [pytest解释器]
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "src" / "models.py"

MUTANTS = [
    (
        "M1-partial-index-predicate",
        '    "status IN (\'pending_review\', \'confirmed\', \'waitlisted\')"',
        '    "status IN (\'cancelled\')"  # MUTATED: active statuses no longer guarded',
        ["tests/test_models.py::test_duplicate_confirmed_signup_rejected"],
    ),
    (
        "M2-checkin-signup-unique",
        "        Uuid, ForeignKey(\"event_signups.id\"), nullable=False, unique=True\n    )\n    ticket_id",
        "        Uuid, ForeignKey(\"event_signups.id\"), nullable=False\n    )  # MUTATED: unique removed\n    ticket_id",
        ["tests/test_models.py::test_checkin_second_insert_fails"],
    ),
    (
        "M3-contact-keys-validator",
        "            if bad:\n                raise ValueError(",
        "            if bad:\n                pass  # MUTATED: contact keys no longer rejected\n            if False:\n                raise ValueError(",
        ["tests/test_models.py::test_form_snapshot_contact_keys_rejected"],
    ),
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(py: str, args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [py, "-m", "pytest", "-q", *args],
        cwd=ROOT, capture_output=True, text=True, timeout=600,
    )


def main() -> int:
    py = sys.argv[1] if len(sys.argv) > 1 else sys.executable
    original = TARGET.read_text(encoding="utf-8")
    sha_before = sha(TARGET)

    a = run(py, ["tests/"])
    last = a.stdout.strip().splitlines()[-1] if a.stdout.strip() else ""
    print("A-phase:", last)
    if a.returncode != 0:
        print("MUTATION CHECK: FAIL (A phase did not pass)")
        print(a.stdout[-2000:], a.stderr[-2000:])
        return 1

    caught = 0
    for name, anchor, mutated, tests in MUTANTS:
        assert anchor in original, f"mutation anchor not found: {name}"
        TARGET.write_text(original.replace(anchor, mutated, 1), encoding="utf-8")
        try:
            b = run(py, tests)
        finally:
            TARGET.write_text(original, encoding="utf-8")
        ok = b.returncode != 0 and sha(TARGET) == sha_before
        print(f"{name}: returncode={b.returncode} restored_sha_ok={sha(TARGET) == sha_before}")
        if not ok:
            print(f"MUTATION CHECK: FAIL ({name} not caught or file not restored)")
            print(b.stdout[-2000:], b.stderr[-2000:])
            return 1
        caught += 1

    c = run(py, ["tests/"])
    last = c.stdout.strip().splitlines()[-1] if c.stdout.strip() else ""
    print("C-phase:", last)
    if c.returncode != 0 or sha(TARGET) != sha_before:
        print("MUTATION CHECK: FAIL (C phase did not pass or file changed)")
        return 1

    print(f"MUTATION CHECK: PASS (mutants caught {caught}/3)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
