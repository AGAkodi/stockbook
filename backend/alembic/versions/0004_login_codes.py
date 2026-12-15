"""login_codes: one-time sign-in codes for the owner dashboard, sent through the bot.

Only a hash of each code is stored. Rows also drive the per-phone rate limits.

Revision ID: 0004_login_codes
Revises: 0003_reconciliation_alerted_at
Create Date: 2026-12-15
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004_login_codes"
down_revision: str | None = "0003_reconciliation_alerted_at"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        create table login_codes (
          id uuid primary key default gen_random_uuid(),
          staff_id uuid not null references staff(id) on delete cascade,
          code_hash text not null,
          created_at timestamptz not null default now(),
          expires_at timestamptz not null,
          attempts int not null default 0,
          used_at timestamptz
        )
        """
    )
    op.execute("create index login_codes_staff_created on login_codes (staff_id, created_at)")


def downgrade() -> None:
    op.execute("drop table login_codes")
