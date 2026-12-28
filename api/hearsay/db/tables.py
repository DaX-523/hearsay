"""All tables. Everything about a user hangs off `users`, except `model_calls` and LangGraph's own checkpoints."""

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    ARRAY,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from hearsay.config import EMBEDDING_SIZE


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True), list[str]: ARRAY(String), dict: JSONB}


def pk():
    return mapped_column(BigInteger, Identity(always=True), primary_key=True)


def child_of(target: str, **kw):
    """A foreign key that goes when its parent goes, so deleting a user deletes everything."""
    return mapped_column(ForeignKey(target, ondelete="CASCADE"), **kw)


def now():
    return mapped_column(server_default=func.now())


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created: Mapped[datetime] = now()
    age_confirmed: Mapped[bool]
    closed_reason: Mapped[str | None]  # "under_18" ends all chat
    settings: Mapped[dict] = mapped_column(default=dict)


class Building(Base):
    __tablename__ = "buildings"
    id: Mapped[int] = pk()
    user_id: Mapped[uuid.UUID] = child_of("users.id", unique=True)
    name: Mapped[str]


class Character(Base):
    __tablename__ = "characters"
    __table_args__ = (
        *(CheckConstraint(f"{t} BETWEEN 0 AND 10", name=f"{t}_range") for t in ("gossip", "loyalty", "honesty")),
        UniqueConstraint("building_id", "curtain", name="one_curtain_each"),
        UniqueConstraint("building_id", "flat", name="one_flat_each"),
    )
    id: Mapped[int] = pk()
    building_id: Mapped[int] = child_of("buildings.id", index=True)
    name: Mapped[str]
    flat: Mapped[str]
    curtain: Mapped[str]  # its pattern, which is how you know someone everywhere
    about: Mapped[str]
    style: Mapped[str]
    samples: Mapped[list[str]]
    safe_line: Mapped[str]
    gossip: Mapped[int]
    loyalty: Mapped[int]
    honesty: Mapped[int]


class Closeness(Base):
    __tablename__ = "closeness"
    __table_args__ = (
        CheckConstraint("a_id < b_id", name="one_row_per_pair"),
        CheckConstraint("value BETWEEN 3 AND 9", name="value_range"),
    )
    a_id: Mapped[int] = child_of("characters.id", primary_key=True)
    b_id: Mapped[int] = child_of("characters.id", primary_key=True)
    value: Mapped[int]


class WorldNote(Base):
    __tablename__ = "world_notes"
    id: Mapped[int] = pk()
    building_id: Mapped[int] = child_of("buildings.id", index=True)
    text: Mapped[str]
    triggers: Mapped[list[str]]


class Room(Base):
    __tablename__ = "rooms"
    id: Mapped[int] = pk()
    building_id: Mapped[int] = child_of("buildings.id", index=True)
    kind: Mapped[str]  # "private": one character. "courtyard": the whole cast, but only some are there each time


class RoomMember(Base):
    """One character's own place in a room: what they have taken in, and what they keep of it. That is a summary in a
    private room, and single notes in the courtyard."""

    __tablename__ = "room_members"
    room_id: Mapped[int] = child_of("rooms.id", primary_key=True)
    character_id: Mapped[int] = child_of("characters.id", primary_key=True, index=True)
    summary: Mapped[str] = mapped_column(default="")
    notes: Mapped[list[dict]] = mapped_column(JSONB, default=list, server_default="[]")  # [{"text", "message_ids"}]
    summary_upto: Mapped[int] = mapped_column(
        BigInteger, default=0
    )  # the summary or the notes cover messages up to here
    summary_stale: Mapped[bool] = mapped_column(default=False)
    extracted_upto: Mapped[int] = mapped_column(BigInteger, default=0)  # memories were taken up to here
    epoch: Mapped[int] = mapped_column(default=0)  # goes up by one at every "Forget this"


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (Index("messages_by_room", "room_id", "id"),)
    id: Mapped[int] = pk()
    room_id: Mapped[int] = child_of("rooms.id")
    sender: Mapped[str]  # "user", "character" or "app"
    character_id: Mapped[int | None] = child_of("characters.id")
    text: Mapped[str]
    present: Mapped[list[int]] = mapped_column(ARRAY(BigInteger))  # ids of the characters who were there
    app_only: Mapped[bool] = mapped_column(default=False)  # safety messages: never in a prompt or a memory
    created: Mapped[datetime] = now()


class ForgottenMessage(Base):
    """This character must never be shown this message again."""

    __tablename__ = "forgotten_messages"
    character_id: Mapped[int] = child_of("characters.id", primary_key=True)
    message_id: Mapped[int] = child_of("messages.id", primary_key=True, index=True)


class Memory(Base):
    __tablename__ = "memories"
    id: Mapped[int] = pk()
    character_id: Mapped[int] = child_of("characters.id", index=True)
    text: Mapped[str]
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_SIZE))
    importance: Mapped[int]
    source_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger))
    updated: Mapped[datetime] = now()


class Case(Base):
    """One secret, 5 nights, one accusation."""

    __tablename__ = "cases"
    __table_args__ = (
        Index("one_running_case", "building_id", unique=True, postgresql_where=text("state <> 'closed'")),
        CheckConstraint("night BETWEEN 0 AND 5", name="case_night_range"),
        CheckConstraint("state IN ('telling', 'day', 'night', 'closed')", name="case_state"),
    )
    id: Mapped[int] = pk()
    building_id: Mapped[int] = child_of("buildings.id", index=True)
    sentence: Mapped[str]
    values: Mapped[list[str]]  # the real detail first, then the 3 false ones
    key_nouns: Mapped[list[str]]
    seed: Mapped[int] = mapped_column(BigInteger)
    night: Mapped[int] = mapped_column(default=0)  # the last night that has passed
    state: Mapped[str] = mapped_column(default="telling")
    # The one straight question. Empty until it is used.
    asked_id: Mapped[int | None] = mapped_column(ForeignKey("characters.id", ondelete="SET NULL"))
    asked_night: Mapped[int | None]
    answer_id: Mapped[int | None] = mapped_column(ForeignKey("messages.id", ondelete="SET NULL"))  # what they said
    created: Mapped[datetime] = now()
    closed: Mapped[datetime | None]


class CaseNight(Base):
    """One row for each night that was planned, so a night can never be planned twice."""

    __tablename__ = "nights"
    __table_args__ = (CheckConstraint("night BETWEEN 1 AND 5", name="night_range"),)
    case_id: Mapped[int] = child_of("cases.id", primary_key=True)
    night: Mapped[int] = mapped_column(primary_key=True)
    planned: Mapped[datetime] = now()
    finished: Mapped[datetime | None]


class CaseVisit(Base):
    __tablename__ = "visits"
    __table_args__ = (
        ForeignKeyConstraint(["case_id", "night"], ["nights.case_id", "nights.night"], ondelete="CASCADE"),
        UniqueConstraint("case_id", "night", "guest_id"),
        UniqueConstraint("case_id", "night", "host_id"),
    )
    id: Mapped[int] = pk()
    case_id: Mapped[int] = mapped_column(BigInteger)
    night: Mapped[int]
    guest_id: Mapped[int] = child_of("characters.id")
    host_id: Mapped[int] = child_of("characters.id")
    lines: Mapped[list[dict] | None] = mapped_column(JSONB)  # [{"character_id": 1, "text": "..."}]


class CaseTelling(Base):
    """One person passing one version to another. Rows are only added, never edited.

    The database itself keeps two rules: nobody is told twice, and the parent of a telling is the one in which this
    teller heard it.
    """

    __tablename__ = "tellings"
    __table_args__ = (
        UniqueConstraint("case_id", "hearer_id"),
        UniqueConstraint("id", "case_id", "hearer_id"),
        ForeignKeyConstraint(
            ["parent_id", "case_id", "teller_id"],
            ["tellings.id", "tellings.case_id", "tellings.hearer_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "(night = 0) = (teller_id IS NULL) AND (night = 0) = (parent_id IS NULL)", name="only_the_user_tells_first"
        ),
        CheckConstraint("version BETWEEN 0 AND 3", name="version_range"),
    )
    id: Mapped[int] = pk()
    case_id: Mapped[int] = child_of("cases.id")
    night: Mapped[int]  # 0 is the user telling the sources
    teller_id: Mapped[int | None] = child_of("characters.id")  # empty: the user
    hearer_id: Mapped[int] = child_of("characters.id")
    version: Mapped[int]
    parent_id: Mapped[int | None] = mapped_column(BigInteger)
    changed: Mapped[bool] = mapped_column(default=False)


class Hint(Base):
    """This hearer has given their one hint, in this message."""

    __tablename__ = "hints"
    case_id: Mapped[int] = child_of("cases.id", primary_key=True)
    character_id: Mapped[int] = child_of("characters.id", primary_key=True)
    message_id: Mapped[int] = child_of("messages.id")


class Accusation(Base):
    __tablename__ = "accusations"
    case_id: Mapped[int] = child_of("cases.id", primary_key=True)  # one for each case
    accused_id: Mapped[int] = child_of("characters.id")
    correct: Mapped[bool]
    created: Mapped[datetime] = now()


class ModelCall(Base):
    """What each call cost. It has no user id, so deleting a user cannot reset the daily limit."""

    __tablename__ = "model_calls"
    id: Mapped[int] = pk()
    role: Mapped[str]
    model: Mapped[str]  # the one that answered
    backup_for: Mapped[str | None]  # the one we asked for, when another one answered
    tokens_in: Mapped[int]
    tokens_out: Mapped[int]
    cost: Mapped[float]  # until `settled`, the most that it can cost
    settled: Mapped[bool] = mapped_column(server_default="true")  # false: still running, or nobody knows how it ended
    seconds: Mapped[float]
    created: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
