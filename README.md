# clawhunt-2190-event-signup

ClawHunt #2190（S3-MINI-046）：会员空间平台 · 活动报名域数据表——报名、电子票、签到模型与迁移。最小可验证样品：SQLAlchemy 2 模型 + Alembic 迁移 + 约束单元测试。

## 运行与测试

```bash
bash setup.sh   # 建 .venv、装依赖、跑 pytest、跑变异自证、核验 MANIFEST
```

要求 Python >= 3.11。setup.sh 全部通过后输出 `SELFTEST: PASS`。

单项复跑：

```bash
.venv/bin/python -m pytest -q tests/                                   # 全部测试
.venv/bin/python scripts/mutation_check.py .venv/bin/python             # 变异自证
DATABASE_URL=sqlite:///./event_signup.db .venv/bin/alembic upgrade head
DATABASE_URL=sqlite:///./event_signup.db .venv/bin/alembic downgrade -1
DATABASE_URL=sqlite:///./event_signup.db .venv/bin/alembic upgrade head
DATABASE_URL=sqlite:///./event_signup.db .venv/bin/alembic check       # 无新的迁移操作
```

## 三张表

| 表 | 用途 | 关键约束 |
|---|---|---|
| `event_signups` | 活动报名 | 部分唯一索引 `(event_id, member_id)`，仅当 `status` 为 pending_review / confirmed / waitlisted 且未软删除时生效；索引 `(event_id, status, waitlist_seq)` |
| `event_tickets` | 电子票 | `signup_id` 唯一（一报名一票）；`ticket_no` 12 位大写字母数字，唯一；`token_version` 作废重签时 +1 |
| `event_checkins` | 签到 | `signup_id` 唯一（一人一次签到）；`method` 仅 qr（扫码）/ manual（手动补签） |

三张表均含 7 个统一字段：`id`（UUID）、`org_id`、`site_id`、`created_at`、`created_by`、`updated_at`、`deleted_at`（软删除）。

状态枚举：`pending_review` 待审核 / `confirmed` 已报名 / `waitlisted` 候补中 / `rejected` 未通过 / `cancelled` 已取消。已取消或未通过的报名不占名额，再次报名可以成功。

`form_snapshot` 是报名时的姓名、企业、职位与自定义问题答案快照，不存任何联系方式：模型层校验拒绝含 `phone`、`email`、`wechat` 键的快照。

## events 表对接点

活动主表 `events` 由工作台活动管理侧维护，本单只建 `event_id` 外键引用。对方迁移尚未合入时，本样品用 `src/models.py` 里的最小桩表 `events`（仅 `id` 主键）先行，集成时删掉桩表、改指真实 `events` 表即可，模型与迁移其余部分不用动。

## 依赖其他工单的接口

依赖 S2-IAM（身份、角色与数据范围）、S2-CRM（CRM 核心对象）。本单不直接调这两个工单的接口：报名只存 `member_id` / `company_id` 外键引用，测试用虚构 UUID，不依赖真实身份与 CRM 数据。

## 生产库说明

生产目标库为 PostgreSQL 16；本样品用 SQLite 跑通同一套模型与同一套 Alembic 迁移（本地无 PostgreSQL 服务时可验证全部验收标准）。PostgreSQL 专属渲染只在两处，且已在迁移脚本里写明：`form_snapshot` 用 `JSONB` 变体；部分唯一索引的 `postgresql_where` 与 `sqlite_where` 是同一谓词。迁移脚本由 `alembic revision --autogenerate` 生成、人工审阅后提交（审阅点：索引谓词、JSONB 变体、downgrade 可逆；审阅修了一处 autogenerate 缺漏：补 `from sqlalchemy import Text`，否则 `postgresql.JSONB(astext_type=Text())` 运行时 NameError）。

## 验收标准对照

- AC1：`tests/test_migration.py`——upgrade head、downgrade -1、再 upgrade head 均成功，`alembic check` 输出无新的迁移操作。
- AC2：`tests/test_models.py::test_duplicate_confirmed_signup_rejected`（第二条 confirmed 报名触发唯一约束错误）、`test_resignup_after_cancel_allowed`（已取消后再次报名成功）。
- AC3：`tests/test_models.py::test_checkin_second_insert_fails`（同一 signup_id 二次签到插入失败）。
- AC4：`tests/test_models.py::test_common_fields_on_all_three_tables`（三张表均含 7 个统一字段）、`test_form_snapshot_sample_has_no_contact_keys`（测试样例不含 phone、email、wechat 键）。

## 数据说明

只用虚构的测试数据（示例人名、企业名均为虚构），不含真实个人信息、企业信息与客户名称。

## 文件清单

- `src/models.py`：3 个模型 + 7 个统一字段 + 状态枚举约束 + 部分唯一索引
- `src/ticket.py`：12 位大写字母数字票号生成与校验
- `alembic/`：迁移环境与迁移脚本（含 downgrade）
- `tests/`：模型、票号、迁移三组测试
- `scripts/mutation_check.py`：变异自证（3 个变异均须被测试抓住）
- `evidence/`：pytest 与变异自证的实跑日志
- `MANIFEST`：仓内文件 SHA256 清单（不含 MANIFEST 自身与自测输出日志 `evidence/selftest-setup-sh-20261127.log`——后者是自测的输出文件，写入即改变自身哈希，无法列入清单自证）
