"""milestone 2

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-25 11:43:06.615195

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "cases",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("building_id", sa.BigInteger(), nullable=False),
        sa.Column("sentence", sa.String(), nullable=False),
        sa.Column("values", sa.ARRAY(sa.String()), nullable=False),
        sa.Column("key_nouns", sa.ARRAY(sa.String()), nullable=False),
        sa.Column("seed", sa.BigInteger(), nullable=False),
        sa.Column("night", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("asked_id", sa.BigInteger(), nullable=True),
        sa.Column("asked_night", sa.Integer(), nullable=True),
        sa.Column("created", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("closed", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("state IN ('telling', 'day', 'night', 'closed')", name="case_state"),
        sa.CheckConstraint("night BETWEEN 0 AND 5", name="case_night_range"),
        sa.ForeignKeyConstraint(["asked_id"], ["characters.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["building_id"], ["buildings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_cases_building_id"), "cases", ["building_id"], unique=False)
    op.create_index(
        "one_running_case", "cases", ["building_id"], unique=True, postgresql_where=sa.text("state <> 'closed'")
    )
    op.create_table(
        "accusations",
        sa.Column("case_id", sa.BigInteger(), nullable=False),
        sa.Column("accused_id", sa.BigInteger(), nullable=False),
        sa.Column("correct", sa.Boolean(), nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["accused_id"], ["characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("case_id"),
    )
    op.create_table(
        "hints",
        sa.Column("case_id", sa.BigInteger(), nullable=False),
        sa.Column("character_id", sa.BigInteger(), nullable=False),
        sa.Column("message_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["character_id"], ["characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("case_id", "character_id"),
    )
    op.create_table(
        "nights",
        sa.Column("case_id", sa.BigInteger(), nullable=False),
        sa.Column("night", sa.Integer(), nullable=False),
        sa.Column("planned", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("night BETWEEN 1 AND 5", name="night_range"),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("case_id", "night"),
    )
    op.create_table(
        "tellings",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("case_id", sa.BigInteger(), nullable=False),
        sa.Column("night", sa.Integer(), nullable=False),
        sa.Column("teller_id", sa.BigInteger(), nullable=True),
        sa.Column("hearer_id", sa.BigInteger(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("parent_id", sa.BigInteger(), nullable=True),
        sa.Column("changed", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "(night = 0) = (teller_id IS NULL) AND (night = 0) = (parent_id IS NULL)", name="only_the_user_tells_first"
        ),
        sa.CheckConstraint("version BETWEEN 0 AND 3", name="version_range"),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["hearer_id"], ["characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["parent_id", "case_id", "teller_id"],
            ["tellings.id", "tellings.case_id", "tellings.hearer_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["teller_id"], ["characters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id", "hearer_id"),
        sa.UniqueConstraint("id", "case_id", "hearer_id"),
    )
    op.create_table(
        "visits",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("case_id", sa.BigInteger(), nullable=False),
        sa.Column("night", sa.Integer(), nullable=False),
        sa.Column("guest_id", sa.BigInteger(), nullable=False),
        sa.Column("host_id", sa.BigInteger(), nullable=False),
        sa.Column("lines", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["case_id", "night"], ["nights.case_id", "nights.night"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["guest_id"], ["characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["host_id"], ["characters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id", "night", "guest_id"),
        sa.UniqueConstraint("case_id", "night", "host_id"),
    )
    # Buildings made in milestone 1 have no courtyard yet.
    op.execute("""
        WITH made AS (
            INSERT INTO rooms (building_id, kind) SELECT id, 'courtyard' FROM buildings RETURNING id, building_id
        )
        INSERT INTO room_members (room_id, character_id, summary, summary_upto, summary_stale, extracted_upto, epoch)
        SELECT made.id, characters.id, '', 0, false, 0, 0 FROM made JOIN characters USING (building_id)
    """)


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM rooms WHERE kind = 'courtyard'")
    op.drop_table("visits")
    op.drop_table("tellings")
    op.drop_table("nights")
    op.drop_table("hints")
    op.drop_table("accusations")
    op.drop_index("one_running_case", table_name="cases", postgresql_where=sa.text("state <> 'closed'"))
    op.drop_index(op.f("ix_cases_building_id"), table_name="cases")
    op.drop_table("cases")
