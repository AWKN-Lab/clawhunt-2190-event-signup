"""活动报名域数据表模型（S3-MINI-046 / ClawHunt #2190）。

三张业务表：event_signups（报名）、event_tickets（电子票）、event_checkins（签到）。
全部含 7 个统一字段：id(UUID)、org_id、site_id、created_at、created_by、
updated_at、deleted_at（软删除）。

生产目标库为 PostgreSQL 16；本样品用 SQLite 跑通同一套模型与同一套
Alembic 迁移（本地无 PostgreSQL 服务时可验证全部验收标准）。
PostgreSQL 专属渲染只在两处：
  - form_snapshot：通用 JSON 类型带 postgresql JSONB 变体；
  - 部分唯一索引：postgresql_where 与 sqlite_where 各写一份同一谓词。
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)
from typing import Optional

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, validates
from sqlalchemy.types import JSON, DateTime, Uuid

COMMON_FIELDS = (
    "id",
    "org_id",
    "site_id",
    "created_at",
    "created_by",
    "updated_at",
    "deleted_at",
)

# 有效报名状态：只有这三种状态的报名才占一个名额。rejected（未通过）与
# cancelled（已取消）不在谓词里，所以已取消后再次报名可以成功。
ACTIVE_SIGNUP_STATUSES = ("pending_review", "confirmed", "waitlisted")
ALL_SIGNUP_STATUSES = ACTIVE_SIGNUP_STATUSES + ("rejected", "cancelled")
CHECKIN_METHODS = ("qr", "manual")

# form_snapshot 是报名时的姓名、企业、职位与自定义问题答案快照，
# 不存任何联系方式：这三个键一律拒绝写入（AC4）。
CONTACT_KEYS = ("phone", "email", "wechat")

_ACTIVE_WHERE = (
    "status IN ('pending_review', 'confirmed', 'waitlisted')"
    " AND deleted_at IS NULL"
)


class Base(DeclarativeBase):
    pass


class CommonMixin:
    """7 个统一字段（任务统一技术约定）。"""

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    created_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class Event(Base):
    """最小桩表：活动主表 events 由工作台活动管理侧维护。

    本单只建 event_id 外键引用；对方迁移尚未合入时先用本桩表，
    对接点见 README「events 表对接点」一节。
    """

    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


class EventSignup(Base, CommonMixin):
    """活动报名。"""

    __tablename__ = "event_signups"
    __table_args__ = (
        # 部分唯一索引：同一会员对同一活动只能有一条有效报名。
        Index(
            "uq_event_signups_member_active",
            "event_id",
            "member_id",
            unique=True,
            postgresql_where=text(_ACTIVE_WHERE),
            sqlite_where=text(_ACTIVE_WHERE),
        ),
        Index(
            "ix_event_signups_event_status_waitlist",
            "event_id",
            "status",
            "waitlist_seq",
        ),
        CheckConstraint(
            "status IN ('pending_review', 'confirmed', 'waitlisted',"
            " 'rejected', 'cancelled')",
            name="ck_event_signups_status",
        ),
    )

    event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("events.id"), nullable=False
    )
    member_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    company_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending_review"
    )
    waitlist_seq: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    form_snapshot: Mapped[dict] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"), nullable=False, default=dict
    )
    review_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancel_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    promoted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    @validates("form_snapshot")
    def _reject_contact_keys(self, key, value):
        if value:
            bad = sorted(set(value) & set(CONTACT_KEYS))
            if bad:
                raise ValueError(
                    "form_snapshot must not contain contact keys: %s" % (bad,)
                )
        return value


class EventTicket(Base, CommonMixin):
    """电子票：一张报名对应一票，票号 12 位大写字母数字，唯一。"""

    __tablename__ = "event_tickets"

    signup_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("event_signups.id"), nullable=False, unique=True
    )
    ticket_no: Mapped[str] = mapped_column(String(12), nullable=False, unique=True)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class EventCheckin(Base, CommonMixin):
    """签到：一人一次签到，signup_id 唯一。"""

    __tablename__ = "event_checkins"
    __table_args__ = (
        CheckConstraint(
            "method IN ('qr', 'manual')", name="ck_event_checkins_method"
        ),
    )

    event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("events.id"), nullable=False
    )
    signup_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("event_signups.id"), nullable=False, unique=True
    )
    ticket_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("event_tickets.id"), nullable=True
    )
    method: Mapped[str] = mapped_column(String(10), nullable=False, default="qr")
    operator_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    checked_in_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    device_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
