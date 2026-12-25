"""Tables for milestone 1. The case tables arrive with milestone 2."""

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import ARRAY, BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Index, String, func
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
    __table_args__ = tuple(
        CheckConstraint(f"{t} BETWEEN 0 AND 10", name=f"{t}_range") for t in ("gossip", "loyalty", "honesty")
    )
    id: Mapped[int] = pk()
    building_id: Mapped[int] = child_of("buildings.id", index=True)
    name: Mapped[str]
    flat: Mapped[str]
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
    kind: Mapped[str]  # "private" now, "courtyard" in milestone 2


class RoomMember(Base):
    """One character's own place in a room: what they have taken in, and their summary of it."""

    __tablename__ = "room_members"
    room_id: Mapped[int] = child_of("rooms.id", primary_key=True)
    character_id: Mapped[int] = child_of("characters.id", primary_key=True, index=True)
    summary: Mapped[str] = mapped_column(default="")
    summary_upto: Mapped[int] = mapped_column(BigInteger, default=0)  # the summary covers messages up to here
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


class ModelCall(Base):
    """What each call cost. It has no user id, so deleting a user cannot reset the daily limit."""

    __tablename__ = "model_calls"
    id: Mapped[int] = pk()
    role: Mapped[str]
    model: Mapped[str]  # the one that answered
    backup_for: Mapped[str | None]  # the one we asked for, when another one answered
    tokens_in: Mapped[int]
    tokens_out: Mapped[int]
    cost: Mapped[float]
    seconds: Mapped[float]
    created: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
