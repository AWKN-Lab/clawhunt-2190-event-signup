"""迁移测试（逐条对照平台 AC 1）。

用 Alembic 命令行 API 对一块临时 SQLite 库做：
upgrade head -> downgrade -1 -> upgrade head，
再跑 `alembic check`，要求输出无新的迁移操作。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

ROOT = Path(__file__).resolve().parent.parent


def _cfg(db_path: Path) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", "sqlite:///%s" % db_path)
    return cfg


def _tables(db_path: Path) -> set:
    engine = create_engine("sqlite:///%s" % db_path)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_alembic_upgrade_downgrade_upgrade(tmp_path):
    """AC1 前半：upgrade head、downgrade -1、再 upgrade head 均成功。"""
    db = tmp_path / "mig.db"
    cfg = _cfg(db)
    command.upgrade(cfg, "head")
    after_up = _tables(db)
    assert {"event_signups", "event_tickets", "event_checkins"} <= after_up
    command.downgrade(cfg, "-1")
    after_down = _tables(db)
    assert "event_signups" not in after_down
    assert "event_tickets" not in after_down
    assert "event_checkins" not in after_down
    command.upgrade(cfg, "head")
    after_reup = _tables(db)
    assert {"event_signups", "event_tickets", "event_checkins"} <= after_reup


def test_alembic_check_no_new_operations(tmp_path):
    """AC1 后半：alembic check 输出无新的迁移操作。"""
    db = tmp_path / "check.db"
    cfg = _cfg(db)
    command.upgrade(cfg, "head")
    env = dict(os.environ)
    env["DATABASE_URL"] = "sqlite:///%s" % db
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "check"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "No new upgrade operations detected" in proc.stdout + proc.stderr
