"""show when a backup model answered

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-25

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("model_calls", sa.Column("backup_for", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("model_calls", "backup_for")
