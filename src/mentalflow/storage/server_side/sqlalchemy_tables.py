"""Tables SQLAlchemy. Types portables : SQLite en phases 1-2, Postgres (Supabase) ensuite.

user_id partout, identifiants UUID, valeurs manquantes stockées NULL.
"""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    timezone: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CriterionRow(Base):
    __tablename__ = "criteria"
    __table_args__ = (UniqueConstraint("user_id", "key"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)  # NULL = catalogue commun
    key: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(32))
    is_personal: Mapped[bool] = mapped_column(Boolean, default=False)


class EntryRow(Base):
    __tablename__ = "entries"
    __table_args__ = (
        CheckConstraint("mood BETWEEN 0 AND 10", name="ck_entries_mood"),
        CheckConstraint("energy BETWEEN 0 AND 10", name="ck_entries_energy"),
        CheckConstraint("tension IS NULL OR tension BETWEEN 0 AND 10", name="ck_entries_tension"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)  # UTC
    local_date: Mapped[date] = mapped_column(Date, index=True)
    kind: Mapped[str] = mapped_column(String(16))
    mood: Mapped[int] = mapped_column(Integer)
    energy: Mapped[int] = mapped_column(Integer)
    tension: Mapped[int | None] = mapped_column(Integer, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_major_change: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    trigger_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    situation: Mapped[str | None] = mapped_column(Text, nullable=True)
    thought: Mapped[str | None] = mapped_column(Text, nullable=True)
    reaction: Mapped[str | None] = mapped_column(Text, nullable=True)
    what_helped: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_late: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    source: Mapped[str] = mapped_column(String(16), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # suppression douce


class EntryValueRow(Base):
    __tablename__ = "entry_values"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    entry_id: Mapped[UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), index=True)
    criterion_id: Mapped[UUID] = mapped_column(ForeignKey("criteria.id"))
    value_num: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_text: Mapped[str | None] = mapped_column(Text, nullable=True)


class EmotionWordRow(Base):
    __tablename__ = "emotion_words"
    __table_args__ = (UniqueConstraint("user_id", "word"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)  # NULL = liste commune
    word: Mapped[str] = mapped_column(String(64))
    quadrant: Mapped[str | None] = mapped_column(String(32), nullable=True)


class EntryEmotionRow(Base):
    __tablename__ = "entry_emotions"
    __table_args__ = (CheckConstraint("intensity IS NULL OR intensity BETWEEN 0 AND 10", name="ck_emotion_intensity"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    entry_id: Mapped[UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), index=True)
    emotion_word_id: Mapped[UUID] = mapped_column(ForeignKey("emotion_words.id"))
    intensity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rank: Mapped[int] = mapped_column(Integer)


class QuestionnaireResponseRow(Base):
    """Format long : une ligne par item, pour accueillir d'autres questionnaires sans changer le schéma."""

    __tablename__ = "questionnaire_responses"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    response_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    instrument: Mapped[str] = mapped_column(String(32))
    answered_on: Mapped[date] = mapped_column(Date)
    item_index: Mapped[int] = mapped_column(Integer)
    value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(16))


# ---------- phase 2 : réglages de chaque compte (tables ajoutées, aucune table existante modifiée) ----------
class UserSettingsRow(Base):
    __tablename__ = "user_settings"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    tracking_level: Mapped[str] = mapped_column(String(16))
    onboarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class UserModuleRow(Base):
    """Blocs de saisie activés (tension, émotions, fiche TCC, critères du jour, WHO-5)."""

    __tablename__ = "user_modules"
    __table_args__ = (UniqueConstraint("user_id", "module_key"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    module_key: Mapped[str] = mapped_column(String(32))


class UserCriterionRow(Base):
    """Critères du jour choisis par le compte, dans l'ordre d'affichage."""

    __tablename__ = "user_criteria"
    __table_args__ = (UniqueConstraint("user_id", "criterion_id"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    criterion_id: Mapped[UUID] = mapped_column(ForeignKey("criteria.id"))
    position: Mapped[int] = mapped_column(Integer)
