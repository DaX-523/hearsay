"""a curtain for each character

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-25

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("characters", sa.Column("curtain", sa.String(), nullable=True))
    # Until now everyone lived in the default building, so the flat says who it is.
    op.execute(
        """UPDATE characters SET curtain = CASE flat WHEN '1A' THEN 'checks' WHEN '1B' THEN 'stripes'
           WHEN '2A' THEN 'staves' WHEN '3A' THEN 'dots' ELSE 'diamonds' END"""
    )
    op.alter_column("characters", "curtain", nullable=False)
    op.create_unique_constraint("one_curtain_each", "characters", ["building_id", "curtain"])
    op.create_unique_constraint("one_flat_each", "characters", ["building_id", "flat"])


def downgrade() -> None:
    op.drop_constraint("one_flat_each", "characters")
    op.drop_constraint("one_curtain_each", "characters")
    op.drop_column("characters", "curtain")
