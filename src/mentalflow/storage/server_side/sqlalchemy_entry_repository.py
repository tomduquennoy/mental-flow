"""Stockage SQLAlchemy : SQLite sur l'ordinateur (phases 1-2) ou Postgres en ligne (phase 3), même code."""

from __future__ import annotations

import threading
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import Select, delete, func, inspect, select, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session, sessionmaker

from mentalflow.shared.domain.models.mood_model import (
    Criterion,
    CriterionKind,
    CriterionValue,
    EmotionTag,
    Entry,
    EntryKind,
    EntrySource,
    Instrument,
    MajorChange,
    Quadrant,
    QuestionnaireResponse,
    TrackingLevel,
    TrackingModule,
    User,
    UserSettings,
)
from mentalflow.storage.domain.interfaces.base_entry_repository import BaseEntryRepository
from mentalflow.storage.domain.models.storage_config import StorageConfig
from mentalflow.storage.server_side.sqlalchemy_engine import describe_database, is_remote, make_engine
from mentalflow.storage.server_side.sqlalchemy_tables import (
    Base,
    CriterionRow,
    EmotionWordRow,
    EntryEmotionRow,
    EntryRow,
    EntryValueRow,
    QuestionnaireResponseRow,
    UserCriterionRow,
    UserModuleRow,
    UserRow,
    UserSettingsRow,
)


def _to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("occurred_at doit porter un fuseau horaire")
    return value.astimezone(UTC)


def _from_db(value: datetime | None) -> datetime | None:
    """SQLite rend des dates naïves : on les remet en UTC."""
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _mine_or_common(column, user_id: UUID | None):
    return column.is_(None) if user_id is None else (column == user_id) | column.is_(None)


class SqlAlchemyEntryRepository(BaseEntryRepository):
    def __init__(self, config: StorageConfig, engine: Engine | None = None) -> None:
        super().__init__(config)
        self._engine_instance = engine
        self._session_factory: sessionmaker[Session] | None = None
        self._lock = threading.Lock()

    @property
    def _engine(self) -> Engine:
        """Moteur créé au premier usage : une adresse fausse ou une base en pause n'empêchent pas de démarrer
        l'appli (la page d'aide et les numéros restent affichables)."""
        with self._lock:
            if self._engine_instance is None:
                self._engine_instance = make_engine(self._config.database_url, echo=self._config.echo_sql)
            return self._engine_instance

    @property
    def _sessions(self) -> sessionmaker[Session]:
        if self._session_factory is None:
            self._session_factory = sessionmaker(self._engine, expire_on_commit=False)
        return self._session_factory

    def close(self) -> None:
        if self._engine_instance is not None:
            self._engine_instance.dispose()

    def describe(self) -> str:
        return describe_database(self._config.database_url)

    def is_remote(self) -> bool:
        return is_remote(self._config.database_url)

    # ---------- schéma, comptes, catalogues ----------
    def ensure_schema(self) -> None:
        if self._config.database_url.startswith("sqlite:///"):
            db_file = self._config.database_url.removeprefix("sqlite:///")
            if db_file and db_file != ":memory:":
                Path(db_file).parent.mkdir(parents=True, exist_ok=True)
        with self._engine.begin() as connection:
            existing = set(inspect(connection).get_table_names())
            missing = [table for table in Base.metadata.sorted_tables if table.name not in existing]
            if missing:  # une seule requête quand tout existe déjà (chaque requête compte avec une base en ligne)
                Base.metadata.create_all(connection, tables=missing)
            if connection.dialect.name == "postgresql":
                self._lock_public_api(connection)

    @staticmethod
    def _lock_public_api(connection: Connection) -> None:
        """Active la Row Level Security sur chaque table, sans aucune règle d'accès.

        Supabase publie par défaut une API web sur le schéma public. Sans règle, cette API ne lit ni n'écrit aucune
        ligne, même avec la clé publique du projet ; l'appli, propriétaire des tables, n'est pas concernée.
        """
        names = [table.name for table in Base.metadata.sorted_tables]
        unlocked = connection.scalars(
            text(
                "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = current_schema() AND c.relkind = 'r' AND NOT c.relrowsecurity "
                "AND c.relname = ANY(:names)"
            ),
            {"names": names},
        ).all()
        for name in unlocked:
            connection.execute(text(f'ALTER TABLE "{name}" ENABLE ROW LEVEL SECURITY'))

    def get_or_create_user(self, name: str, timezone: str) -> User:
        with self._sessions.begin() as session:
            row = session.scalar(select(UserRow).where(UserRow.name == name))
            if row is None:
                row = UserRow(name=name, timezone=timezone, created_at=datetime.now(UTC))
                session.add(row)
                session.flush()
            return User(id=row.id, name=row.name, timezone=row.timezone)

    def upsert_criteria(self, user_id: UUID | None, criteria: list[Criterion]) -> None:
        with self._sessions.begin() as session:
            existing = {
                (r.user_id, r.key)
                for r in session.scalars(select(CriterionRow).where(_mine_or_common(CriterionRow.user_id, user_id)))
            }
            for criterion in criteria:
                owner = user_id if criterion.is_personal else None
                if (owner, criterion.key) not in existing:
                    existing.add((owner, criterion.key))
                    session.add(
                        CriterionRow(
                            id=uuid4(),
                            user_id=owner,
                            key=criterion.key,
                            label=criterion.label,
                            kind=criterion.kind.value,
                            is_personal=criterion.is_personal,
                        )
                    )

    def list_criteria(self, user_id: UUID) -> list[Criterion]:
        with self._sessions() as session:
            rows = session.scalars(select(CriterionRow).where(_mine_or_common(CriterionRow.user_id, user_id))).all()
            return [
                Criterion(key=r.key, label=r.label, kind=CriterionKind(r.kind), is_personal=r.is_personal) for r in rows
            ]

    def upsert_emotion_words(self, user_id: UUID | None, words: dict[str, Quadrant | None]) -> None:
        with self._sessions.begin() as session:
            catalogue = _Catalogue(session)
            for word, quadrant in words.items():
                row = catalogue.word(user_id, word)
                # on ne modifie jamais le catalogue commun depuis un compte
                if quadrant is not None and row.user_id == user_id:
                    row.quadrant = quadrant.value

    def list_emotion_words(self, user_id: UUID) -> dict[str, Quadrant | None]:
        with self._sessions() as session:
            rows = session.scalars(
                select(EmotionWordRow)
                .where(_mine_or_common(EmotionWordRow.user_id, user_id))
                .order_by(EmotionWordRow.user_id.is_not(None), EmotionWordRow.word)
            ).all()
        return {r.word: Quadrant(r.quadrant) if r.quadrant else None for r in rows}

    # ---------- notes ----------
    def replace_entries(self, user_id: UUID, source: EntrySource, entries: list[Entry]) -> int:
        with self._sessions.begin() as session:
            old_ids = select(EntryRow.id).where(EntryRow.user_id == user_id, EntryRow.source == source.value)
            session.execute(delete(EntryValueRow).where(EntryValueRow.entry_id.in_(old_ids)))
            session.execute(delete(EntryEmotionRow).where(EntryEmotionRow.entry_id.in_(old_ids)))
            session.execute(delete(EntryRow).where(EntryRow.user_id == user_id, EntryRow.source == source.value))
            self._insert_entries(session, entries)
        return len(entries)

    def add_entries(self, entries: list[Entry]) -> int:
        with self._sessions.begin() as session:
            self._insert_entries(session, entries)
        return len(entries)

    def update_entry(self, entry: Entry) -> bool:
        with self._sessions.begin() as session:
            row = session.scalar(select(EntryRow).where(EntryRow.id == entry.id, EntryRow.user_id == entry.user_id))
            if row is None:
                return False
            self._fill_row(row, entry)
            session.execute(delete(EntryValueRow).where(EntryValueRow.entry_id == entry.id))
            session.execute(delete(EntryEmotionRow).where(EntryEmotionRow.entry_id == entry.id))
            children = self._children(_Catalogue(session), entry)
            session.flush()  # nouveaux critères ou mots d'abord
            session.add_all(children)
        return True

    def set_deleted(self, user_id: UUID, entry_id: UUID, deleted_at: datetime | None) -> bool:
        with self._sessions.begin() as session:
            row = session.scalar(select(EntryRow).where(EntryRow.id == entry_id, EntryRow.user_id == user_id))
            if row is None:
                return False
            row.deleted_at = None if deleted_at is None else _to_utc(deleted_at)
        return True

    def get_entry(self, user_id: UUID, entry_id: UUID, include_deleted: bool = False) -> Entry | None:
        query = select(EntryRow).where(EntryRow.id == entry_id, EntryRow.user_id == user_id)
        if not include_deleted:
            query = query.where(EntryRow.deleted_at.is_(None))
        entries = self._load(user_id, query)
        return entries[0] if entries else None

    def list_entries(self, user_id: UUID, start: date | None = None, end: date | None = None) -> list[Entry]:
        query = select(EntryRow).where(EntryRow.user_id == user_id, EntryRow.deleted_at.is_(None))
        if start is not None:
            query = query.where(EntryRow.local_date >= start)
        if end is not None:
            query = query.where(EntryRow.local_date <= end)
        return self._load(user_id, query.order_by(EntryRow.occurred_at))

    def count_entries(self, user_id: UUID, source: EntrySource | None = None) -> int:
        query = (
            select(func.count()).select_from(EntryRow).where(EntryRow.user_id == user_id, EntryRow.deleted_at.is_(None))
        )
        if source is not None:
            query = query.where(EntryRow.source == source.value)
        with self._sessions() as session:
            return int(session.scalar(query) or 0)

    # ---------- questionnaires ----------
    def replace_questionnaires(self, user_id: UUID, source: EntrySource, responses: list[QuestionnaireResponse]) -> int:
        with self._sessions.begin() as session:
            session.execute(
                delete(QuestionnaireResponseRow).where(
                    QuestionnaireResponseRow.user_id == user_id, QuestionnaireResponseRow.source == source.value
                )
            )
            self._insert_questionnaires(session, responses)
        return len(responses)

    def add_questionnaires(self, responses: list[QuestionnaireResponse]) -> int:
        with self._sessions.begin() as session:
            self._insert_questionnaires(session, responses)
        return len(responses)

    def list_questionnaires(self, user_id: UUID) -> list[QuestionnaireResponse]:
        with self._sessions() as session:
            rows = session.scalars(
                select(QuestionnaireResponseRow)
                .where(QuestionnaireResponseRow.user_id == user_id)
                .order_by(QuestionnaireResponseRow.answered_on, QuestionnaireResponseRow.item_index)
            ).all()
        grouped: dict[UUID, list[QuestionnaireResponseRow]] = defaultdict(list)
        for row in rows:
            grouped[row.response_id].append(row)
        responses = [
            QuestionnaireResponse(
                id=rid,
                user_id=items[0].user_id,
                instrument=Instrument(items[0].instrument),
                answered_on=items[0].answered_on,
                items=[r.value for r in sorted(items, key=lambda r: r.item_index)],
                source=EntrySource(items[0].source),
            )
            for rid, items in grouped.items()
        ]
        return sorted(responses, key=lambda r: r.answered_on)

    # ---------- réglages ----------
    def get_settings(self, user_id: UUID) -> UserSettings | None:
        with self._sessions() as session:
            row = session.get(UserSettingsRow, user_id)
            if row is None:
                return None
            known = {m.value for m in TrackingModule}
            modules = [
                TrackingModule(key)
                for key in session.scalars(select(UserModuleRow.module_key).where(UserModuleRow.user_id == user_id))
                if key in known  # un bloc inconnu (version plus récente) est ignoré
            ]
            criteria_keys = session.scalars(
                select(CriterionRow.key)
                .join(UserCriterionRow, UserCriterionRow.criterion_id == CriterionRow.id)
                .where(UserCriterionRow.user_id == user_id)
                .order_by(UserCriterionRow.position)
            ).all()
            return UserSettings(
                user_id=user_id,
                level=TrackingLevel(row.tracking_level),
                modules=frozenset(modules),
                criteria_keys=list(criteria_keys),
                onboarded_at=_from_db(row.onboarded_at),
            )

    def save_settings(self, settings: UserSettings) -> None:
        user_id = settings.user_id
        with self._sessions.begin() as session:
            row = session.get(UserSettingsRow, user_id)
            if row is None:
                row = UserSettingsRow(user_id=user_id)
                session.add(row)
            row.tracking_level = settings.level.value
            row.onboarded_at = None if settings.onboarded_at is None else _to_utc(settings.onboarded_at)
            row.updated_at = datetime.now(UTC)
            session.execute(delete(UserModuleRow).where(UserModuleRow.user_id == user_id))
            session.execute(delete(UserCriterionRow).where(UserCriterionRow.user_id == user_id))
            session.flush()
            for module in sorted(settings.modules):
                session.add(UserModuleRow(user_id=user_id, module_key=module.value))
            by_key = self._criteria_by_key(session, user_id)
            position = 0
            for key in dict.fromkeys(settings.criteria_keys):  # sans doublon, dans l'ordre
                if key in by_key:
                    session.add(UserCriterionRow(user_id=user_id, criterion_id=by_key[key].id, position=position))
                    position += 1

    # ---------- interne ----------
    @staticmethod
    def _criteria_by_key(session: Session, user_id: UUID) -> dict[str, CriterionRow]:
        rows = session.scalars(select(CriterionRow).where(_mine_or_common(CriterionRow.user_id, user_id))).all()
        by_key: dict[str, CriterionRow] = {}
        for row in sorted(rows, key=lambda r: r.user_id is not None):  # un critère personnel l'emporte
            by_key[row.key] = row
        return by_key

    def _load(self, user_id: UUID, query: Select) -> list[Entry]:
        """Notes de la requête, avec leurs critères et leurs émotions (requêtes groupées, sans liste d'identifiants)."""
        with self._sessions() as session:
            rows: Sequence[EntryRow] = session.scalars(query).all()
            if not rows:
                return []
            ids = query.with_only_columns(EntryRow.id).order_by(None)
            values: dict[UUID, list[CriterionValue]] = defaultdict(list)
            for entry_id, key, value_num, value_text in session.execute(
                select(EntryValueRow.entry_id, CriterionRow.key, EntryValueRow.value_num, EntryValueRow.value_text)
                .join(CriterionRow, CriterionRow.id == EntryValueRow.criterion_id)
                .where(EntryValueRow.entry_id.in_(ids), _mine_or_common(CriterionRow.user_id, user_id))
            ):
                values[entry_id].append(CriterionValue(criterion_key=key, value_num=value_num, value_text=value_text))
            emotions: dict[UUID, list[tuple[int, EmotionTag]]] = defaultdict(list)
            for entry_id, rank, intensity, word, quadrant in session.execute(
                select(
                    EntryEmotionRow.entry_id,
                    EntryEmotionRow.rank,
                    EntryEmotionRow.intensity,
                    EmotionWordRow.word,
                    EmotionWordRow.quadrant,
                )
                .join(EmotionWordRow, EmotionWordRow.id == EntryEmotionRow.emotion_word_id)
                .where(EntryEmotionRow.entry_id.in_(ids), _mine_or_common(EmotionWordRow.user_id, user_id))
            ):
                tag = EmotionTag(word=word, intensity=intensity, quadrant=Quadrant(quadrant) if quadrant else None)
                emotions[entry_id].append((rank, tag))
            return [
                self._to_entry(r, values[r.id], [t for _, t in sorted(emotions[r.id], key=lambda x: x[0])])
                for r in rows
            ]

    @staticmethod
    def _fill_row(row: EntryRow, entry: Entry) -> None:
        """Champs modifiables d'une note (la source, la date de création et la suppression ne bougent pas)."""
        change = entry.major_change or MajorChange()
        row.occurred_at = _to_utc(entry.occurred_at)
        row.local_date = entry.local_date
        row.kind = entry.kind.value
        row.mood = entry.mood
        row.energy = entry.energy
        row.tension = entry.tension
        row.note = entry.note
        row.is_major_change = entry.is_major_change
        row.trigger_category = change.trigger_category
        row.situation = change.situation
        row.thought = change.thought
        row.reaction = change.reaction
        row.what_helped = change.what_helped
        row.recorded_late = entry.recorded_late

    def _insert_entries(self, session: Session, entries: list[Entry]) -> None:
        """Écriture groupée : catalogue lu une fois, puis trois envois (nouveaux critères ou mots, notes, détails)."""
        now = datetime.now(UTC)
        catalogue = _Catalogue(session)
        rows: list[EntryRow] = []
        children: list[EntryValueRow | EntryEmotionRow] = []
        for entry in entries:
            row = EntryRow(
                id=entry.id,
                user_id=entry.user_id,
                source=entry.source.value,
                created_at=_to_utc(entry.created_at) if entry.created_at else now,
                deleted_at=None if entry.deleted_at is None else _to_utc(entry.deleted_at),
            )
            self._fill_row(row, entry)
            rows.append(row)
            children.extend(self._children(catalogue, entry))
        session.flush()  # nouveaux critères et mots
        session.add_all(rows)
        session.flush()  # notes, avant leurs détails (clés étrangères)
        session.add_all(children)

    @staticmethod
    def _children(catalogue: _Catalogue, entry: Entry) -> list[EntryValueRow | EntryEmotionRow]:
        """Lignes des critères et des émotions d'une note (un critère ou un mot inconnu est créé pour le compte)."""
        rows: list[EntryValueRow | EntryEmotionRow] = [
            EntryValueRow(
                entry_id=entry.id,
                criterion_id=catalogue.criterion(entry.user_id, value.criterion_key).id,
                value_num=value.value_num,
                value_text=value.value_text,
            )
            for value in entry.criteria
        ]
        for rank, tag in enumerate(entry.emotions, start=1):
            word = catalogue.word(entry.user_id, tag.word)
            if tag.quadrant is not None and word.quadrant is None and word.user_id == entry.user_id:
                word.quadrant = tag.quadrant.value
            rows.append(EntryEmotionRow(entry_id=entry.id, emotion_word_id=word.id, intensity=tag.intensity, rank=rank))
        return rows

    @staticmethod
    def _insert_questionnaires(session: Session, responses: list[QuestionnaireResponse]) -> None:
        for response in responses:
            for index, value in enumerate(response.items, start=1):
                session.add(
                    QuestionnaireResponseRow(
                        response_id=response.id,
                        user_id=response.user_id,
                        instrument=response.instrument.value,
                        answered_on=response.answered_on,
                        item_index=index,
                        value=value,
                        source=response.source.value,
                    )
                )

    @staticmethod
    def _to_entry(row: EntryRow, values: list[CriterionValue], emotions: list[EmotionTag]) -> Entry:
        change = MajorChange(
            trigger_category=row.trigger_category,
            situation=row.situation,
            thought=row.thought,
            reaction=row.reaction,
            what_helped=row.what_helped,
        )
        has_change = any(v is not None for v in change.model_dump().values())
        return Entry(
            id=row.id,
            user_id=row.user_id,
            occurred_at=_from_db(row.occurred_at),
            local_date=row.local_date,
            kind=EntryKind(row.kind),
            mood=row.mood,
            energy=row.energy,
            tension=row.tension,
            note=row.note,
            is_major_change=row.is_major_change,
            major_change=change if has_change else None,
            emotions=emotions,
            criteria=values,
            recorded_late=row.recorded_late,
            source=EntrySource(row.source),
            created_at=_from_db(row.created_at),
            deleted_at=_from_db(row.deleted_at),
        )


class _Catalogue:
    """Critères et mots d'émotion visibles par un compte, lus une seule fois pendant une écriture.

    Un critère ou un mot inconnu est créé (critère personnel de type nombre, mot personnel) avec son identifiant
    tout de suite : les notes peuvent alors s'écrire d'un bloc au lieu d'une requête par note.
    """

    def __init__(self, session: Session) -> None:
        self._session = session
        self._criteria: dict[UUID | None, dict[str, CriterionRow]] = {}
        self._words: dict[UUID | None, dict[str, EmotionWordRow]] = {}

    def _criteria_of(self, user_id: UUID | None) -> dict[str, CriterionRow]:
        if user_id not in self._criteria:
            rows = self._session.scalars(select(CriterionRow).where(_mine_or_common(CriterionRow.user_id, user_id)))
            # un critère personnel l'emporte sur le critère commun du même nom
            self._criteria[user_id] = {r.key: r for r in sorted(rows, key=lambda r: r.user_id is not None)}
        return self._criteria[user_id]

    def _words_of(self, user_id: UUID | None) -> dict[str, EmotionWordRow]:
        if user_id not in self._words:
            rows = self._session.scalars(select(EmotionWordRow).where(_mine_or_common(EmotionWordRow.user_id, user_id)))
            # pour les mots, c'est le mot commun qui l'emporte
            self._words[user_id] = {r.word: r for r in sorted(rows, key=lambda r: r.user_id is None)}
        return self._words[user_id]

    def criterion(self, user_id: UUID, key: str) -> CriterionRow:
        criteria = self._criteria_of(user_id)
        row = criteria.get(key)
        if row is None:  # critère inconnu : créé comme critère personnel
            row = CriterionRow(
                id=uuid4(),
                user_id=user_id,
                key=key,
                label=key,
                kind=CriterionKind.NUMBER.value,
                is_personal=True,
            )
            self._session.add(row)
            criteria[key] = row
        return row

    def word(self, user_id: UUID | None, word: str) -> EmotionWordRow:
        words = self._words_of(user_id)
        word = word.strip().lower()
        row = words.get(word)
        if row is None:
            row = EmotionWordRow(id=uuid4(), user_id=user_id, word=word)
            self._session.add(row)
            words[word] = row
        return row
