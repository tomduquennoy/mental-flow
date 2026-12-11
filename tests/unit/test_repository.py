"""Stockage SQLAlchemy : aller-retour fidèle, remplacement par source, isolation entre comptes."""

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from mentalflow.shared.domain.models.columns_model import DEFAULT_CRITERIA
from mentalflow.shared.domain.models.mood_model import (
    DEFAULT_EMOTION_WORDS,
    CriterionValue,
    EmotionTag,
    EntrySource,
    MajorChange,
    Quadrant,
    QuestionnaireResponse,
)
from mentalflow.storage.domain.models.storage_config import StorageConfig
from mentalflow.storage.server_side.sqlalchemy_entry_repository import SqlAlchemyEntryRepository

D1, D2, D3 = date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)


@pytest.fixture
def repository(tmp_path: Path):
    repo = SqlAlchemyEntryRepository(StorageConfig(database_url=f"sqlite:///{tmp_path / 'repo.db'}"))
    repo.ensure_schema()
    repo.upsert_criteria(None, list(DEFAULT_CRITERIA))
    repo.upsert_emotion_words(None, dict(DEFAULT_EMOTION_WORDS))
    yield repo
    repo.close()


@pytest.fixture
def user(repository):
    return repository.get_or_create_user("moi", "Europe/Paris")


def test_user_is_created_once(repository, user) -> None:
    assert repository.get_or_create_user("moi", "Europe/Paris").id == user.id


def test_entry_round_trip(repository, user, make_entry) -> None:
    entry = make_entry(
        D1,
        1,
        30,
        mood=4,
        energy=3,
        user=user.id,
        note="Nuit agitée",
        recorded_late=True,
        is_major_change=True,
        major_change=MajorChange(trigger_category="santé", thought="Je n'y arriverai pas"),
        emotions=[EmotionTag(word="anxiété", intensity=7), EmotionTag(word="mot perso", intensity=3)],
        criteria=[
            CriterionValue(criterion_key="sleep_quality", value_num=3),
            CriterionValue(criterion_key="sleep_bedtime", value_num=23.5, value_text="23:30"),
            CriterionValue(criterion_key="critere_inconnu", value_num=2),
        ],
        source=EntrySource.SPREADSHEET,
    )
    repository.replace_entries(user.id, EntrySource.SPREADSHEET, [entry])
    [stored] = repository.list_entries(user.id)
    assert stored.occurred_at == datetime(2026, 12, 2, 0, 30, tzinfo=UTC)
    assert stored.local_date == D1
    assert (stored.mood, stored.energy, stored.tension) == (4, 3, None)
    assert stored.major_change == entry.major_change
    assert stored.recorded_late is True
    assert [(e.word, e.intensity) for e in stored.emotions] == [("anxiété", 7), ("mot perso", 3)]
    assert stored.emotions[0].quadrant is Quadrant.UNPLEASANT_HIGH
    assert {v.criterion_key: (v.value_num, v.value_text) for v in stored.criteria} == {
        "sleep_quality": (3, None),
        "sleep_bedtime": (23.5, "23:30"),
        "critere_inconnu": (2, None),
    }
    personal = [c for c in repository.list_criteria(user.id) if c.is_personal]
    assert [c.key for c in personal] == ["critere_inconnu"]


def test_replace_only_touches_the_same_source(repository, user, make_entry) -> None:
    sheet_a = make_entry(D1, mood=5, user=user.id, source=EntrySource.SPREADSHEET)
    sheet_b = make_entry(D2, mood=6, user=user.id, source=EntrySource.SPREADSHEET)
    app_note = make_entry(D2, 20, mood=7, user=user.id, source=EntrySource.APP)
    repository.replace_entries(user.id, EntrySource.SPREADSHEET, [sheet_a, sheet_b])
    repository.add_entries([app_note])
    repository.replace_entries(
        user.id, EntrySource.SPREADSHEET, [make_entry(D3, mood=8, user=user.id, source=EntrySource.SPREADSHEET)]
    )
    assert sorted((e.local_date, e.mood) for e in repository.list_entries(user.id)) == [(D2, 7), (D3, 8)]


def test_accounts_are_isolated_and_filters_apply(repository, user, make_entry) -> None:
    other = repository.get_or_create_user("simulation", "Europe/Paris")
    repository.add_entries([make_entry(D1, user=user.id), make_entry(D3, user=user.id), make_entry(D2, user=other.id)])
    assert [e.local_date for e in repository.list_entries(user.id)] == [D1, D3]
    assert [e.local_date for e in repository.list_entries(user.id, start=D2)] == [D3]
    assert [e.local_date for e in repository.list_entries(user.id, end=D2)] == [D1]
    assert [e.local_date for e in repository.list_entries(other.id)] == [D2]


def test_soft_deleted_notes_are_hidden(repository, user, make_entry) -> None:
    repository.add_entries([make_entry(D1, user=user.id, deleted_at=datetime(2026, 12, 2, tzinfo=UTC))])
    assert repository.list_entries(user.id) == []


def test_common_emotion_catalogue_is_never_changed_by_an_account(repository, user, make_entry) -> None:
    repository.upsert_emotion_words(user.id, {"joie": Quadrant.PLEASANT_LOW, "nostalgie": Quadrant.UNPLEASANT_LOW})
    repository.add_entries(
        [make_entry(D1, user=user.id, emotions=[EmotionTag(word="joie"), EmotionTag(word="nostalgie")])]
    )
    [stored] = repository.list_entries(user.id)
    assert [e.quadrant for e in stored.emotions] == [Quadrant.PLEASANT_HIGH, Quadrant.UNPLEASANT_LOW]


def test_questionnaire_round_trip_keeps_missing_items(repository, user) -> None:
    response = QuestionnaireResponse(
        user_id=user.id, answered_on=D1, items=[3, None, 4, 5, 2], source=EntrySource.SPREADSHEET
    )
    repository.replace_questionnaires(user.id, EntrySource.SPREADSHEET, [response])
    [stored] = repository.list_questionnaires(user.id)
    assert (stored.id, stored.items, stored.answered_on) == (response.id, [3, None, 4, 5, 2], D1)
