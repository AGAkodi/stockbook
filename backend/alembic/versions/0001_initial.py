"""Initial schema: TODO.md section 4, including the lines marked `-- added`.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE_SQL = """
create table shops (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  owner_phone text not null unique,
  channels text[] default '{}',
  created_at timestamptz default now()
);

create table staff (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  phone text not null,
  name text,
  role text default 'staff',
  telegram_user_id bigint unique,
  unique (shop_id, phone)
);

create table items (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  name text not null,
  category text,
  unit text default 'unit',
  units_per_pack int default 1,
  selling_price numeric(12,2),
  cost_price numeric(12,2),
  aliases text[] default '{}'
);

create table stock_events (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  item_id uuid references items(id),
  type text not null,
  quantity numeric(12,2) not null,
  source text not null,
  confidence real default 1.0,
  source_ref text,
  confirmed boolean default false,
  unit_cost numeric(12,2),
  ts timestamptz not null default now()
);

create table money_events (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  amount numeric(14,2) not null,
  direction text not null,
  channel text,
  counterparty text,
  narration text,
  class text,
  confidence real default 1.0,
  source_ref text,
  confirmed boolean default false,
  ts timestamptz not null,
  constraint money_events_dedupe
    unique nulls not distinct (shop_id, channel, ts, amount, narration)
);

create table cash_counts (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  date date not null,
  amount numeric(14,2) not null,
  reported_by uuid references staff(id),
  source_ref text,
  unique (shop_id, date)
);

create table reconciliations (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  period_start timestamptz not null,
  period_end timestamptz not null,
  expected_sales numeric(14,2),
  recorded_money numeric(14,2),
  leakage numeric(14,2),
  band numeric(14,2),
  by_category jsonb,
  by_day jsonb,
  by_item jsonb,
  created_at timestamptz default now()
);

create table messages (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id),
  direction text,
  channel text,
  sender text,
  kind text,
  body text,
  media_ref text,
  external_id text unique,
  created_at timestamptz default now()
);

create index stock_events_shop_ts on stock_events (shop_id, ts);
create index money_events_shop_ts on money_events (shop_id, ts);
create index messages_shop_created on messages (shop_id, created_at);
"""

DOWNGRADE_SQL = """
drop table if exists messages;
drop table if exists reconciliations;
drop table if exists cash_counts;
drop table if exists money_events;
drop table if exists stock_events;
drop table if exists items;
drop table if exists staff;
drop table if exists shops;
"""


def _run(sql: str) -> None:
    # asyncpg runs one statement per call, so send them one at a time.
    for statement in sql.split(";"):
        if statement.strip():
            op.execute(statement)


def upgrade() -> None:
    _run(UPGRADE_SQL)


def downgrade() -> None:
    _run(DOWNGRADE_SQL)
