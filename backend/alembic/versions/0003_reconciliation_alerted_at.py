"""reconciliations.alerted_at: when the owner was told about this period (null = not yet).

Revision ID: 0003_reconciliation_alerted_at
Revises: 0002_pending_replies
Create Date: 2026-12-13
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003_reconciliation_alerted_at"
down_revision: str | None = "0002_pending_replies"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("alter table reconciliations add column alerted_at timestamptz")
    op.execute("alter table reconciliations add column status text")


def downgrade() -> None:
    op.execute("alter table reconciliations drop column status")
    op.execute("alter table reconciliations drop column alerted_at")
