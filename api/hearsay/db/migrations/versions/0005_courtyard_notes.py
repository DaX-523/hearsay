"""what each character keeps from the courtyard, as single notes

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-27

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("room_members", sa.Column("notes", JSONB(), nullable=False, server_default="[]"))
    # The old summaries of the courtyard mixed up who said what to whom, and nobody could see them. They go, and the
    # job that runs each minute writes notes from the messages instead.
    op.execute(
        """UPDATE room_members SET summary = '', summary_stale = summary_upto > 0
           FROM rooms WHERE rooms.id = room_members.room_id AND rooms.kind = 'courtyard'"""
    )


def downgrade() -> None:
    op.drop_column("room_members", "notes")
