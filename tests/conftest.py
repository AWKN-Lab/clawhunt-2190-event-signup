"""pytest 夹具：每测一张全新的内存 SQLite 库。"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.models import Base, Event  # noqa: E402


@pytest.fixture()
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sess = Session(engine)
    try:
        yield sess
    finally:
        sess.close()
        engine.dispose()


@pytest.fixture()
def event(session):
    ev = Event(id=uuid.uuid4())
    session.add(ev)
    session.commit()
    return ev


def new_ids():
    return uuid.uuid4(), uuid.uuid4()
