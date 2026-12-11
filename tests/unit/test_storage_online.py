"""Phase 3 : adresses de base, base injoignable, verrou de l'API de Supabase, mémoire des lectures."""

from __future__ import annotations

import os
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import event, text

from mentalflow.initializer import build_repository
from mentalflow.shared.domain.models.columns_model import DEFAULT_CRITERIA
from mentalflow.shared.domain.models.mood_model import (
    DEFAULT_EMOTION_WORDS,
    CriterionValue,
    EmotionTag,
    Entry,
    TrackingLevel,
    UserSettings,
)
from mentalflow.storage.domain.models.storage_config import StorageConfig
from mentalflow.storage.domain.models.storage_errors import StorageUnavailableError
from mentalflow.storage.server_side.cached_entry_repository import ENTRIES, CachedEntryRepository
from mentalflow.storage.server_side.sqlalchemy_engine import (
    describe_database,
    is_remote,
    make_engine,
    normalize_database_url,
)
from mentalflow.storage.server_side.sqlalchemy_entry_repository import SqlAlchemyEntryRepository
from tests.conftest import POSTGRES_ENV

SUPABASE = "postgresql://postgres.abcdefgh:s3cret-Pass@aws-1-eu-west-3.pooler.supabase.com:5432/postgres"


# ---------- adresses ----------
def test_address_copied_from_supabase_gets_the_driver_and_encryption() -> None:
    url = normalize_database_url(SUPABASE)
    assert url.startswith("postgresql+psycopg://postgres.abcdefgh:s3cret-Pass@aws-1-eu-west-3.pooler")
    assert url.endswith("?sslmode=require")
    assert normalize_database_url("postgres://u:p@db.example.org/x?sslmode=verify-full").endswith("sslmode=verify-full")
    assert "sslmode" not in normalize_database_url("postgresql://postgres@localhost:5432/test")
    assert normalize_database_url("sqlite:////tmp/a.db") == "sqlite:////tmp/a.db"


def test_description_never_shows_the_password() -> None:
    assert describe_database(SUPABASE) == "base Postgres « postgres » sur aws-1-eu-west-3.pooler.supabase.com"
    assert "s3cret" not in describe_database(SUPABASE)
    assert describe_database("sqlite:////tmp/notes.db") == "fichier SQLite /tmp/notes.db"
    assert is_remote(SUPABASE) and not is_remote("postgresql://postgres@localhost/x")
    assert not is_remote("sqlite:////tmp/notes.db")


def test_remote_engine_is_ready_for_a_pooler_without_connecting() -> None:
    engine = make_engine(SUPABASE)  # aucune connexion n'est ouverte ici
    assert engine.dialect.name == "postgresql" and engine.dialect.driver == "psycopg"
    assert engine.url.query["sslmode"] == "require"
    assert engine.pool._pre_ping  # connexion coupée pendant une veille : refaite sans erreur
    engine.dispose()


@pytest.mark.parametrize(
    "url",
    ["n'importe quoi", "postgresql://postgres:p@ss@word@host.example.org:5432/postgres"],
)
def test_unreadable_address_is_explained_without_the_password(url: str) -> None:
    repository = SqlAlchemyEntryRepository(StorageConfig(database_url=url))  # démarre quand même
    with pytest.raises(StorageUnavailableError) as raised:
        repository.ensure_schema()
    assert "MENTALFLOW_DATABASE_URL" in str(raised.value)
    assert "word" not in str(raised.value)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        # exemple du README recopié sans le nom du serveur : le pilote dirait seulement « label empty »
        ("postgresql://postgres.abcd:Zebre42Lune@aws-....pooler.supabase.com:5432/postgres", "« aws-....pooler"),
        ("postgresql://postgres.abcd:Zebre42Lune@.pooler.supabase.com:5432/postgres", "n'est pas valide"),
        (
            "postgresql://postgres.abcd:[YOUR-PASSWORD]@aws-0-eu-west-3.pooler.supabase.com:5432/postgres",
            "mot de passe",
        ),
        ("postgresql://postgres.REFERENCE-DU-PROJET:Zebre42Lune@SERVEUR.pooler.supabase.com:5432/postgres", "exemple"),
    ],
)
def test_address_left_as_an_example_is_explained_before_connecting(url: str, expected: str) -> None:
    repository = SqlAlchemyEntryRepository(StorageConfig(database_url=url))  # démarre quand même
    with pytest.raises(StorageUnavailableError) as raised:
        repository.ensure_schema()
    message = str(raised.value)
    assert expected in message and "Session pooler" in message and "Reboot app" in message
    assert "Zebre42Lune" not in message


def test_real_supabase_address_passes_the_checks() -> None:
    url = "postgresql://postgres.abcdefghijklmnop:Zebre42Lune@aws-0-eu-west-3.pooler.supabase.com:5432/postgres"
    assert is_remote(url) and "sslmode=require" in normalize_database_url(url)
    assert is_remote("sqlite:///SERVEUR.db") is False  # un fichier peut s'appeler comme il veut


def test_unreachable_database_raises_a_clear_error() -> None:
    repository = SqlAlchemyEntryRepository(StorageConfig(database_url="postgresql://postgres:secret@localhost:1/x"))
    with pytest.raises(StorageUnavailableError, match="ne répond pas") as raised:
        repository.ensure_schema()
    assert "secret" not in str(raised.value)
    repository.close()


@pytest.mark.skipif(not os.environ.get(POSTGRES_ENV), reason="Postgres de test non configuré")
def test_postgres_tables_are_closed_to_the_public_api(database_url: str) -> None:
    repository = SqlAlchemyEntryRepository(StorageConfig(database_url=database_url))
    repository.ensure_schema()
    repository.ensure_schema()  # deuxième démarrage : rien à refaire
    with make_engine(database_url).connect() as connection:
        flags = connection.execute(
            text("SELECT relname, relrowsecurity FROM pg_class WHERE relname = ANY(:n)"),
            {"n": ["entries", "users", "user_settings", "entry_values"]},
        ).all()
    assert len(flags) == 4 and all(enabled for _, enabled in flags)
    repository.close()


# ---------- mémoire des lectures ----------
@pytest.fixture
def counted(database_url: str):
    """Stockage SQLAlchemy dont on compte les requêtes, derrière la mémoire des lectures (horloge réglable)."""
    inner = SqlAlchemyEntryRepository(StorageConfig(database_url=database_url))
    inner.ensure_schema()
    inner.upsert_criteria(None, list(DEFAULT_CRITERIA))
    inner.upsert_emotion_words(None, dict(DEFAULT_EMOTION_WORDS))
    queries = {"n": 0}
    event.listen(inner._engine, "before_cursor_execute", lambda *a, **k: queries.__setitem__("n", queries["n"] + 1))
    clock = {"t": 1000.0}
    cache = CachedEntryRepository(inner._config, inner, ttl_seconds=300, clock=lambda: clock["t"])
    yield cache, queries, clock
    cache.close()


def _note(user_id, day: date, mood: int = 5, **fields) -> Entry:
    return Entry(
        user_id=user_id,
        occurred_at=datetime(day.year, day.month, day.day, 12, tzinfo=UTC),
        local_date=day,
        mood=mood,
        energy=5,
        **fields,
    )


def test_reads_are_served_from_memory_until_a_write(counted) -> None:
    cache, queries, _ = counted
    user = cache.get_or_create_user("moi", "Europe/Paris")
    day = date(2026, 12, 1)
    cache.add_entries([_note(user.id, day)])
    assert len(cache.list_entries(user.id)) == 1
    queries["n"] = 0
    assert len(cache.list_entries(user.id)) == 1
    cache.list_criteria(user.id)
    cache.list_criteria(user.id)
    assert cache.get_or_create_user("moi", "Europe/Paris") == user
    reads_after_first = queries["n"]
    cache.list_criteria(user.id)
    assert queries["n"] == reads_after_first  # déjà en mémoire

    cache.add_entries([_note(user.id, day + timedelta(days=1), emotions=[EmotionTag(word="nouveau-mot")])])
    assert len(cache.list_entries(user.id)) == 2  # l'écriture a effacé la mémoire des notes
    assert "nouveau-mot" in cache.list_emotion_words(user.id)  # ... et celle du catalogue


def test_a_write_only_forgets_its_own_topic(counted) -> None:
    cache, queries, _ = counted
    user = cache.get_or_create_user("moi", "Europe/Paris")
    note = _note(user.id, date(2026, 12, 1), criteria=[CriterionValue(criterion_key="sport_min", value_num=30)])
    cache.add_entries([note])
    cache.list_entries(user.id)
    cache.list_criteria(user.id)
    cache.save_settings(UserSettings.from_preset(user.id, TrackingLevel.LIGHT))
    queries["n"] = 0
    cache.list_entries(user.id)
    cache.list_criteria(user.id)
    assert queries["n"] == 0  # des réglages enregistrés n'effacent ni les notes ni le catalogue
    cache.set_deleted(user.id, note.id, datetime.now(UTC))
    assert cache.list_entries(user.id) == []
    assert queries["n"] > 0


def test_memory_expires_for_writes_made_elsewhere(counted) -> None:
    cache, _, clock = counted
    user = cache.get_or_create_user("moi", "Europe/Paris")
    assert cache.list_entries(user.id) == []
    cache._inner.add_entries([_note(user.id, date(2026, 12, 1))])  # comme une commande lancée depuis l'ordinateur
    assert cache.list_entries(user.id) == []  # pas encore vue
    clock["t"] += 301
    assert len(cache.list_entries(user.id)) == 1


def test_returned_lists_can_be_changed_without_touching_the_memory(counted) -> None:
    cache, _, _ = counted
    user = cache.get_or_create_user("moi", "Europe/Paris")
    cache.add_entries([_note(user.id, date(2026, 12, 1))])
    cache.list_entries(user.id).clear()
    cache.list_emotion_words(user.id).clear()
    assert len(cache.list_entries(user.id)) == 1
    assert cache.list_emotion_words(user.id)


def test_a_read_racing_a_write_is_not_kept(counted) -> None:
    cache, _, _ = counted

    def load_then_someone_writes() -> list[str]:
        cache.forget(ENTRIES)  # une écriture arrive pendant la lecture
        return ["ancien"]

    assert cache._read(ENTRIES, "k", load_then_someone_writes) == ["ancien"]
    assert cache._read(ENTRIES, "k", lambda: ["frais"]) == ["frais"]


def test_memory_is_used_for_online_databases_only(tmp_path) -> None:
    local = build_repository(StorageConfig(database_url=f"sqlite:///{tmp_path / 'a.db'}"))
    online = build_repository(StorageConfig(database_url=SUPABASE))
    forced = build_repository(StorageConfig(database_url=f"sqlite:///{tmp_path / 'a.db'}", cache_seconds=60))
    off = build_repository(StorageConfig(database_url=SUPABASE, cache_seconds=0))
    assert type(local) is SqlAlchemyEntryRepository and type(off) is SqlAlchemyEntryRepository
    assert type(online) is CachedEntryRepository and type(forced) is CachedEntryRepository
    assert online.is_remote() and "s3cret" not in online.describe()
