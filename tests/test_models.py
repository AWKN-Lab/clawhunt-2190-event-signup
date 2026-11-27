"""模型与约束单元测试（逐条对照平台 AC 2、AC 3、AC 4）。"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from src.models import (
    ALL_SIGNUP_STATUSES,
    COMMON_FIELDS,
    EventCheckin,
    EventSignup,
    EventTicket,
)
from src.ticket import generate_ticket_no
from tests.conftest import new_ids


def _signup(session, event, member_id, status="confirmed", **kw):
    org_id, site_id = new_ids()
    s = EventSignup(
        event_id=event.id,
        member_id=member_id,
        company_id=uuid.uuid4(),
        status=status,
        org_id=org_id,
        site_id=site_id,
        form_snapshot={"name": "张三", "company": "示例公司", "title": "产品经理"},
        **kw,
    )
    session.add(s)
    return s


def test_common_fields_on_all_three_tables():
    """AC4 前半：三张表均含 7 个统一字段。"""
    for model in (EventSignup, EventTicket, EventCheckin):
        cols = set(model.__table__.columns.keys())
        assert set(COMMON_FIELDS) <= cols, model.__tablename__
        assert len(COMMON_FIELDS) == 7


def test_signup_defaults_pending_review():
    from src.models import Event

    assert EventSignup.__table__.c.status.default.arg == "pending_review"


def test_duplicate_confirmed_signup_rejected(session, event):
    """AC2 前半：同一会员对同一活动插入第二条 confirmed 报名触发唯一约束错误。"""
    member_id = uuid.uuid4()
    _signup(session, event, member_id, status="confirmed")
    session.commit()
    _signup(session, event, member_id, status="confirmed")
    with pytest.raises(IntegrityError):
        session.commit()


def test_duplicate_pending_review_signup_rejected(session, event):
    member_id = uuid.uuid4()
    _signup(session, event, member_id, status="pending_review")
    session.commit()
    _signup(session, event, member_id, status="waitlisted")
    with pytest.raises(IntegrityError):
        session.commit()


def test_resignup_after_cancel_allowed(session, event):
    """AC2 后半：已取消后再次报名可以成功。"""
    member_id = uuid.uuid4()
    first = _signup(session, event, member_id, status="confirmed")
    session.commit()
    first.status = "cancelled"
    session.commit()
    second = _signup(session, event, member_id, status="confirmed")
    session.commit()
    assert second.id != first.id


def test_resignup_after_rejected_allowed(session, event):
    member_id = uuid.uuid4()
    first = _signup(session, event, member_id, status="pending_review")
    session.commit()
    first.status = "rejected"
    session.commit()
    second = _signup(session, event, member_id, status="confirmed")
    session.commit()
    assert second.id != first.id


def test_all_signup_statuses_defined():
    assert set(ALL_SIGNUP_STATUSES) == {
        "pending_review",
        "confirmed",
        "waitlisted",
        "rejected",
        "cancelled",
    }


def _ticket(session, event, signup, ticket_no=None):
    org_id, site_id = new_ids()
    t = EventTicket(
        signup_id=signup.id,
        ticket_no=ticket_no or generate_ticket_no(),
        org_id=org_id,
        site_id=site_id,
    )
    session.add(t)
    return t


def test_ticket_no_unique(session, event):
    member_id = uuid.uuid4()
    s1 = _signup(session, event, member_id, status="confirmed")
    s2 = _signup(session, event, uuid.uuid4(), status="confirmed")
    session.commit()
    no = generate_ticket_no()
    _ticket(session, event, s1, ticket_no=no)
    session.commit()
    _ticket(session, event, s2, ticket_no=no)
    with pytest.raises(IntegrityError):
        session.commit()


def test_ticket_signup_unique(session, event):
    s = _signup(session, event, uuid.uuid4(), status="confirmed")
    session.commit()
    _ticket(session, event, s)
    session.commit()
    _ticket(session, event, s)
    with pytest.raises(IntegrityError):
        session.commit()


def test_ticket_token_version_default_one(session, event):
    s = _signup(session, event, uuid.uuid4(), status="confirmed")
    session.commit()
    t = _ticket(session, event, s)
    session.commit()
    assert t.token_version == 1
    assert t.issued_at is not None
    assert t.revoked_at is None


def _checkin(session, event, signup, ticket=None):
    org_id, site_id = new_ids()
    c = EventCheckin(
        event_id=event.id,
        signup_id=signup.id,
        ticket_id=ticket.id if ticket else None,
        method="qr",
        org_id=org_id,
        site_id=site_id,
    )
    session.add(c)
    return c


def test_checkin_second_insert_fails(session, event):
    """AC3：event_checkins 对同一 signup_id 二次插入失败。"""
    s = _signup(session, event, uuid.uuid4(), status="confirmed")
    session.commit()
    _checkin(session, event, s)
    session.commit()
    _checkin(session, event, s)
    with pytest.raises(IntegrityError):
        session.commit()


def test_checkin_manual_method_allowed(session, event):
    s = _signup(session, event, uuid.uuid4(), status="confirmed")
    session.commit()
    org_id, site_id = new_ids()
    c = EventCheckin(
        event_id=event.id,
        signup_id=s.id,
        method="manual",
        operator_id="op-001",
        org_id=org_id,
        site_id=site_id,
    )
    session.add(c)
    session.commit()
    assert c.method == "manual"


def test_checkin_invalid_method_rejected(session, event):
    s = _signup(session, event, uuid.uuid4(), status="confirmed")
    session.commit()
    org_id, site_id = new_ids()
    c = EventCheckin(
        event_id=event.id,
        signup_id=s.id,
        method="face",
        org_id=org_id,
        site_id=site_id,
    )
    session.add(c)
    with pytest.raises(IntegrityError):
        session.commit()


def test_form_snapshot_sample_has_no_contact_keys(session, event):
    """AC4 后半：form_snapshot 测试样例中不含 phone、email、wechat 键。"""
    s = _signup(session, event, uuid.uuid4(), status="confirmed")
    session.commit()
    assert "phone" not in s.form_snapshot
    assert "email" not in s.form_snapshot
    assert "wechat" not in s.form_snapshot
    assert s.form_snapshot["name"] == "张三"


def test_form_snapshot_contact_keys_rejected(session, event):
    org_id, site_id = new_ids()
    with pytest.raises(ValueError, match="contact keys"):
        EventSignup(
            event_id=event.id,
            member_id=uuid.uuid4(),
            status="pending_review",
            org_id=org_id,
            site_id=site_id,
            form_snapshot={"name": "张三", "phone": "13800000000"},
        )


def test_soft_delete_fields_default_null(session, event):
    s = _signup(session, event, uuid.uuid4(), status="confirmed")
    session.commit()
    assert s.deleted_at is None
    assert s.created_at is not None
    assert s.updated_at is not None
