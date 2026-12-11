"""Contrat du stockage des notes, critères, émotions, questionnaires et réglages."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime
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
from mentalflow.storage.domain.models.storage_config import StorageConfig


class BaseEntryRepository(ABC):
    def __init__(self, config: StorageConfig) -> None:
        self._config = config

    def close(self) -> None:
        """Libère les connexions. Par défaut, rien à faire."""
        return None

    def describe(self) -> str:
        """Où sont les notes, en une ligne, sans mot de passe."""
        return "stockage"

    def is_remote(self) -> bool:
        """Vrai pour une base en ligne (chaque requête passe par le réseau)."""
        return False

    @abstractmethod
    def ensure_schema(self) -> None:
        """Crée les tables manquantes (les tables existantes ne sont jamais modifiées)."""

    # ---------- comptes et catalogues ----------
    @abstractmethod
    def get_or_create_user(self, name: str, timezone: str) -> User: ...

    @abstractmethod
    def upsert_criteria(self, user_id: UUID | None, criteria: list[Criterion]) -> None:
        """user_id None = catalogue commun ; sinon critères personnels."""

    @abstractmethod
    def list_criteria(self, user_id: UUID) -> list[Criterion]:
        """Catalogue commun et critères personnels du compte."""

    @abstractmethod
    def upsert_emotion_words(self, user_id: UUID | None, words: dict[str, Quadrant | None]) -> None: ...

    @abstractmethod
    def list_emotion_words(self, user_id: UUID) -> dict[str, Quadrant | None]:
        """Mots communs et mots personnels du compte, avec leur quadrant s'il est connu."""

    # ---------- notes ----------
    @abstractmethod
    def replace_entries(self, user_id: UUID, source: EntrySource, entries: list[Entry]) -> int:
        """Remplace toutes les notes d'une source (le tableur reste maître de ses notes)."""

    @abstractmethod
    def add_entries(self, entries: list[Entry]) -> int: ...

    @abstractmethod
    def update_entry(self, entry: Entry) -> bool:
        """Modifie une note du compte (champs, critères, émotions). Faux si elle n'existe pas pour ce compte."""

    @abstractmethod
    def set_deleted(self, user_id: UUID, entry_id: UUID, deleted_at: datetime | None) -> bool:
        """Suppression douce (deleted_at) ou restauration (None)."""

    @abstractmethod
    def get_entry(self, user_id: UUID, entry_id: UUID, include_deleted: bool = False) -> Entry | None: ...

    @abstractmethod
    def list_entries(self, user_id: UUID, start: date | None = None, end: date | None = None) -> list[Entry]:
        """Notes non supprimées, triées par instant."""

    @abstractmethod
    def count_entries(self, user_id: UUID, source: EntrySource | None = None) -> int:
        """Nombre de notes non supprimées, toutes sources ou une seule."""

    # ---------- questionnaires ----------
    @abstractmethod
    def replace_questionnaires(
        self, user_id: UUID, source: EntrySource, responses: list[QuestionnaireResponse]
    ) -> int: ...

    @abstractmethod
    def add_questionnaires(self, responses: list[QuestionnaireResponse]) -> int: ...

    @abstractmethod
    def list_questionnaires(self, user_id: UUID) -> list[QuestionnaireResponse]: ...

    # ---------- réglages ----------
    @abstractmethod
    def get_settings(self, user_id: UUID) -> UserSettings | None:
        """None tant que le compte n'a rien choisi (premier lancement)."""

    @abstractmethod
    def save_settings(self, settings: UserSettings) -> None: ...
