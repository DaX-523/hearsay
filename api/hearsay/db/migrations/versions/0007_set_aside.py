"""calls to a model whose real cost is not known yet

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-28

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("model_calls", sa.Column("settled", sa.Boolean(), server_default="true", nullable=False))


def downgrade() -> None:
    op.drop_column("model_calls", "settled")
