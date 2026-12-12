"""pending_replies: the one open question StockBook is waiting on, per person.

Revision ID: 0002_pending_replies
Revises: 0001_initial
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_pending_replies"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        create table pending_replies (
          id uuid primary key default gen_random_uuid(),
          shop_id uuid references shops(id) on delete cascade,
          staff_id uuid not null unique references staff(id) on delete cascade,
          kind text not null,
          payload jsonb not null default '{}',
          created_at timestamptz default now()
        )
        """
    )


def downgrade() -> None:
    op.execute("drop table pending_replies")
