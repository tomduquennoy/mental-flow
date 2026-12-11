"""Lectures gardées en mémoire devant un autre stockage, pour une base en ligne.

Avec Streamlit, chaque clic relance toute la page, donc toutes ses lectures. Les serveurs de Streamlit Community Cloud
sont aux États-Unis : si la base est en Europe, chaque requête fait un aller-retour transatlantique. Ce stockage
garde le résultat des lectures et l'oublie dès qu'une écriture touche le même sujet (notes, catalogue, réglages...).

Une écriture faite par un autre programme (une commande lancée depuis ton ordinateur vers la base en ligne) n'est pas
vue tout de suite : chaque lecture gardée expire après `ttl_seconds`.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Hashable
from datetime import date, datetime
from typing import TypeVar
from uuid import UUID

from mentalflow.shared.domain.models.mood_model import (
    Criterion,
    Entry,
    EntrySource,
    Quadrant,
    QuestionnaireResponse,
    User,
    UserSettings,
)
from mentalflow.storage.domain.interfaces.base_entry_repository import BaseEntryRepository
from mentalflow.storage.domain.models.storage_config import StorageConfig

T = TypeVar("T")

USERS, CATALOGUE, ENTRIES, QUESTIONNAIRES, SETTINGS = "users", "catalogue", "entries", "questionnaires", "settings"
ALL_TOPICS = (USERS, CATALOGUE, ENTRIES, QUESTIONNAIRES, SETTINGS)


class CachedEntryRepository(BaseEntryRepository):
    """Même contrat que le stockage enveloppé. Les objets rendus sont partagés : ne pas les modifier."""

    def __init__(
        self,
        config: StorageConfig,
        inner: BaseEntryRepository,
        ttl_seconds: float = 300.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(config)
        self._inner = inner
        self._ttl = ttl_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._values: dict[tuple[str, Hashable], tuple[float, int, object]] = {}
        self._generations = dict.fromkeys(ALL_TOPICS, 0)

    # ---------- mécanique ----------
    def _read(self, topic: str, key: Hashable, load: Callable[[], T]) -> T:
        with self._lock:
            generation = self._generations[topic]
            hit = self._values.get((topic, key))
            if hit is not None and hit[1] == generation and self._clock() - hit[0] < self._ttl:
                return _copy(hit[2])  # type: ignore[return-value]
        value = load()
        with self._lock:
            if self._generations[topic] == generation:  # aucune écriture pendant la lecture
                self._values[(topic, key)] = (self._clock(), generation, value)
        return _copy(value)

    def _write(self, topics: tuple[str, ...], action: Callable[[], T]) -> T:
        try:
            return action()
        finally:  # même si l'écriture échoue en route : on relira la base
            self.forget(*topics)

    def forget(self, *topics: str) -> None:
        """Oublie les lectures gardées (tous les sujets si aucun n'est donné)."""
        topics = topics or ALL_TOPICS
        with self._lock:
            for topic in topics:
                self._generations[topic] += 1
            self._values = {k: v for k, v in self._values.items() if k[0] not in topics}

    def close(self) -> None:
        self.forget()
        self._inner.close()

    def describe(self) -> str:
        return self._inner.describe()

    def is_remote(self) -> bool:
        return self._inner.is_remote()

    # ---------- schéma, comptes, catalogues ----------
    def ensure_schema(self) -> None:
        self._write(ALL_TOPICS, self._inner.ensure_schema)

    def get_or_create_user(self, name: str, timezone: str) -> User:
        return self._read(USERS, (name, timezone), lambda: self._inner.get_or_create_user(name, timezone))

    def upsert_criteria(self, user_id: UUID | None, criteria: list[Criterion]) -> None:
        self._write((CATALOGUE, SETTINGS), lambda: self._inner.upsert_criteria(user_id, criteria))

    def list_criteria(self, user_id: UUID) -> list[Criterion]:
        return self._read(CATALOGUE, ("criteria", user_id), lambda: self._inner.list_criteria(user_id))

    def upsert_emotion_words(self, user_id: UUID | None, words: dict[str, Quadrant | None]) -> None:
        self._write((CATALOGUE,), lambda: self._inner.upsert_emotion_words(user_id, words))

    def list_emotion_words(self, user_id: UUID) -> dict[str, Quadrant | None]:
        return self._read(CATALOGUE, ("words", user_id), lambda: self._inner.list_emotion_words(user_id))

    # ---------- notes (une note peut créer un critère ou un mot : le catalogue est oublié aussi) ----------
    def replace_entries(self, user_id: UUID, source: EntrySource, entries: list[Entry]) -> int:
        return self._write((ENTRIES, CATALOGUE), lambda: self._inner.replace_entries(user_id, source, entries))

    def add_entries(self, entries: list[Entry]) -> int:
        return self._write((ENTRIES, CATALOGUE), lambda: self._inner.add_entries(entries))

    def update_entry(self, entry: Entry) -> bool:
        return self._write((ENTRIES, CATALOGUE), lambda: self._inner.update_entry(entry))

    def set_deleted(self, user_id: UUID, entry_id: UUID, deleted_at: datetime | None) -> bool:
        return self._write((ENTRIES,), lambda: self._inner.set_deleted(user_id, entry_id, deleted_at))

    def get_entry(self, user_id: UUID, entry_id: UUID, include_deleted: bool = False) -> Entry | None:
        return self._read(
            ENTRIES,
            ("entry", user_id, entry_id, include_deleted),
            lambda: self._inner.get_entry(user_id, entry_id, include_deleted),
        )

    def list_entries(self, user_id: UUID, start: date | None = None, end: date | None = None) -> list[Entry]:
        return self._read(ENTRIES, ("list", user_id, start, end), lambda: self._inner.list_entries(user_id, start, end))

    def count_entries(self, user_id: UUID, source: EntrySource | None = None) -> int:
        return self._read(ENTRIES, ("count", user_id, source), lambda: self._inner.count_entries(user_id, source))

    # ---------- questionnaires ----------
    def replace_questionnaires(self, user_id: UUID, source: EntrySource, responses: list[QuestionnaireResponse]) -> int:
        return self._write((QUESTIONNAIRES,), lambda: self._inner.replace_questionnaires(user_id, source, responses))

    def add_questionnaires(self, responses: list[QuestionnaireResponse]) -> int:
        return self._write((QUESTIONNAIRES,), lambda: self._inner.add_questionnaires(responses))

    def list_questionnaires(self, user_id: UUID) -> list[QuestionnaireResponse]:
        return self._read(QUESTIONNAIRES, user_id, lambda: self._inner.list_questionnaires(user_id))

    # ---------- réglages ----------
    def get_settings(self, user_id: UUID) -> UserSettings | None:
        return self._read(SETTINGS, user_id, lambda: self._inner.get_settings(user_id))

    def save_settings(self, settings: UserSettings) -> None:
        self._write((SETTINGS,), lambda: self._inner.save_settings(settings))


def _copy(value: T) -> T:
    """Nouvelle liste ou nouveau dictionnaire à chaque lecture : trier ou compléter le résultat ne touche pas la mémoire."""
    if isinstance(value, list):
        return list(value)  # type: ignore[return-value]
    if isinstance(value, dict):
        return dict(value)  # type: ignore[return-value]
    return value
