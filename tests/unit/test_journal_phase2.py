"""Service du journal, phase 2 : saisie, modification et suppression de notes, WHO-5, réglages, tableau de bord."""

import io
import zipfile
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from mentalflow.journal.domain.interfaces.base_journal_service import JournalError
from mentalflow.journal.domain.models.journal_model import NoteDraft
from mentalflow.shared.domain.models.mood_model import (
    TRACKING_PRESETS,
    CriterionKind,
    CriterionValue,
    EmotionTag,
    EntrySource,
    MajorChange,
    Quadrant,
    TrackingLevel,
    TrackingModule,
    UserSettings,
)

PARIS = ZoneInfo("Europe/Paris")
NOW = datetime(2026, 12, 10, 18, 0, tzinfo=PARIS)  # jeudi 10 décembre, 18 h à Paris
TODAY = date(2026, 12, 10)


@pytest.fixture
def journal(journal_at):
    return journal_at(NOW)


@pytest.fixture
def user(journal):
    return journal.account()


def _draft(**fields) -> NoteDraft:
    return NoteDraft(**{"mood": 6, "energy": 5, **fields})


# ---------- notes ----------
def test_note_written_now_takes_the_device_time(journal, user) -> None:
    result = journal.add_note(user, _draft(note="  Bonne journée  "))
    entry = result.entry
    assert entry.occurred_at == NOW
    assert entry.local_date == TODAY
    assert (entry.source, entry.recorded_late, entry.note) == (EntrySource.APP, False, "Bonne journée")
    assert result.messages == []
    [stored] = journal.list_notes(user)
    assert stored.id == entry.id and stored.occurred_at == NOW


def test_note_after_midnight_counts_for_the_previous_day(journal_at) -> None:
    journal = journal_at(datetime(2026, 12, 11, 1, 30, tzinfo=PARIS))
    entry = journal.add_note(journal.account(), _draft()).entry
    assert entry.local_date == TODAY


def test_note_written_later_is_marked(journal, user) -> None:
    late = journal.add_note(user, _draft(occurred_at=NOW - timedelta(hours=3))).entry
    soon = journal.add_note(user, _draft(occurred_at=NOW - timedelta(minutes=30))).entry
    yesterday = journal.add_note(user, _draft(occurred_at=datetime(2026, 12, 9, 21, 0, tzinfo=PARIS))).entry
    assert (late.recorded_late, soon.recorded_late, yesterday.recorded_late) == (True, False, True)
    assert yesterday.local_date == date(2026, 12, 9)


def test_future_moment_is_refused(journal, user) -> None:
    with pytest.raises(JournalError, match="futur"):
        journal.add_note(user, _draft(occurred_at=NOW + timedelta(hours=1)))
    assert journal.list_notes(user) == []


def test_content_is_cleaned_never_invented(journal, user) -> None:
    draft = _draft(
        note="   ",
        emotions=[EmotionTag(word=" Joie ", intensity=7), EmotionTag(word="joie"), EmotionTag(word="nostalgie")],
        is_major_change=False,
        major_change=MajorChange(trigger_category="travail"),
        criteria=[
            CriterionValue(criterion_key="sleep_quality", value_num=7),
            CriterionValue(criterion_key="music", value_num=None, value_text="  "),
        ],
    )
    entry = journal.add_note(user, draft).entry
    assert entry.note is None
    assert [(e.word, e.intensity) for e in entry.emotions] == [("joie", 7), ("nostalgie", None)]
    assert entry.major_change is None
    assert [v.criterion_key for v in entry.criteria] == ["sleep_quality"]


def test_major_change_sheet(journal, user) -> None:
    draft = _draft(
        is_major_change=True,
        major_change=MajorChange(trigger_category="travail", situation=" Réunion ", thought="", reaction=None),
    )
    [stored] = [journal.get_note(user, journal.add_note(user, draft).entry.id)]
    assert stored.is_major_change is True
    assert stored.major_change == MajorChange(trigger_category="travail", situation="Réunion")


def test_personal_emotion_word_keeps_its_quadrant(journal, user) -> None:
    journal.add_note(user, _draft(emotions=[EmotionTag(word="nostalgie", quadrant=Quadrant.UNPLEASANT_LOW)]))
    words = journal.emotion_words(user)
    assert words["nostalgie"] is Quadrant.UNPLEASANT_LOW
    assert words["joie"] is Quadrant.PLEASANT_HIGH


def test_low_note_gives_a_sober_message_right_away(journal, user) -> None:
    result = journal.add_note(user, _draft(mood=2, note="texte personnel"))
    [message] = result.messages
    assert message.reason == "note_basse" and "3114" in message.text
    assert "texte personnel" not in message.text


def test_update_keeps_source_and_creation(journal, user) -> None:
    entry = journal.add_note(
        user, _draft(mood=6, criteria=[CriterionValue(criterion_key="sleep_quality", value_num=5)])
    ).entry
    moved = datetime(2026, 12, 9, 22, 0, tzinfo=PARIS)
    result = journal.update_note(user, entry.id, _draft(mood=2, occurred_at=moved, note="corrigée"))
    updated = journal.get_note(user, entry.id)
    assert (updated.mood, updated.note, updated.local_date) == (2, "corrigée", date(2026, 12, 9))
    assert (updated.source, updated.created_at) == (entry.source, entry.created_at)
    assert updated.criteria == []
    assert [m.reason for m in result.messages] == ["note_basse"]
    again = journal.update_note(user, entry.id, _draft(mood=2, note="sans changement de bonheur"))
    assert again.messages == []
    assert journal.get_note(user, entry.id).occurred_at == moved  # moment inchangé si non fourni


def test_delete_and_restore(journal, user) -> None:
    entry = journal.add_note(user, _draft()).entry
    assert journal.delete_note(user, entry.id)
    assert journal.list_notes(user) == [] and journal.get_note(user, entry.id) is None
    with pytest.raises(JournalError):
        journal.update_note(user, entry.id, _draft())
    assert journal.restore_note(user, entry.id)
    assert [e.id for e in journal.list_notes(user)] == [entry.id]


def test_accounts_cannot_touch_each_other(journal, user) -> None:
    demo = journal.account(simulation=True)
    entry = journal.add_note(user, _draft()).entry
    assert journal.get_note(demo, entry.id) is None
    assert not journal.delete_note(demo, entry.id)
    with pytest.raises(JournalError):
        journal.update_note(demo, entry.id, _draft())


def test_day_values_prefill_with_the_last_value(journal, user) -> None:
    morning = datetime(2026, 12, 10, 9, 0, tzinfo=PARIS)
    journal.add_note(
        user, _draft(occurred_at=morning, criteria=[CriterionValue(criterion_key="sleep_quality", value_num=4)])
    )
    journal.add_note(user, _draft(criteria=[CriterionValue(criterion_key="sleep_quality", value_num=7)]))
    assert journal.day_values(user, TODAY)["sleep_quality"].value_num == 7
    assert journal.day_values(user, date(2026, 12, 9)) == {}


# ---------- WHO-5 ----------
def test_who5_score_previous_and_message(journal, user) -> None:
    first = journal.add_who5(user, date(2026, 11, 20), [3, 3, 3, 3, 3])
    assert (first.score.percent, first.previous, first.messages) == (60, None, [])
    second = journal.add_who5(user, TODAY, [2, 2, 2, 2, 1])
    assert (second.score.percent, second.previous.percent) == (36, 60)
    assert [m.reason for m in second.messages] == ["who5_bas"]
    status = journal.who5_status(user)
    assert (status.last.percent, status.next_due, status.is_due) == (36, date(2026, 12, 24), False)


def test_who5_without_all_answers_has_no_score(journal, user) -> None:
    result = journal.add_who5(user, TODAY, [3, None, 3, 3, 3])
    assert result.score is None and result.messages == []
    assert journal.who5_status(user).last is None  # une réponse partielle ne compte pas comme un score


def test_who5_refusals(journal, user) -> None:
    with pytest.raises(JournalError):
        journal.add_who5(user, TODAY + timedelta(days=1), [3, 3, 3, 3, 3])
    with pytest.raises(JournalError):
        journal.add_who5(user, TODAY, [3, 3, 3, 3])
    with pytest.raises(JournalError):
        journal.add_who5(user, TODAY, [6, 3, 3, 3, 3])
    assert journal.who5_status(user).is_due


# ---------- réglages ----------
def test_settings_are_proposed_until_onboarding(journal, user) -> None:
    proposed = journal.settings(user)
    assert proposed.onboarded_at is None and proposed.level is TrackingLevel.STANDARD
    chosen = UserSettings.from_preset(user.id, TrackingLevel.LIGHT, onboarded_at=journal.now())
    saved = journal.save_settings(chosen)
    assert saved.onboarded_at == NOW and saved.modules == frozenset()
    assert journal.settings(user) == saved


def test_settings_keep_criteria_order_and_reject_unknown(journal, user) -> None:
    settings = UserSettings(
        user_id=user.id,
        level=TrackingLevel.STANDARD,
        modules=frozenset({TrackingModule.DAY_CRITERIA}),
        criteria_keys=["social", "sleep_quality", "social"],
        onboarded_at=journal.now(),
    )
    assert journal.save_settings(settings).criteria_keys == ["social", "sleep_quality"]
    with pytest.raises(JournalError, match="inconnu"):
        journal.save_settings(settings.model_copy(update={"criteria_keys": ["n_existe_pas"]}))


def test_demo_account_shows_everything_without_onboarding(journal) -> None:
    demo = journal.account(simulation=True)
    settings = journal.settings(demo)
    assert settings.onboarded_at is not None and settings.modules == TRACKING_PRESETS[TrackingLevel.DEEP].modules


def test_personal_criterion(journal, user) -> None:
    criterion = journal.add_personal_criterion(user, "  Méditation (minutes) ", CriterionKind.MINUTES)
    assert (criterion.key, criterion.label, criterion.is_personal) == (
        "meditation_minutes",
        "Méditation (minutes)",
        True,
    )
    assert journal.criteria(user)[-1] == criterion
    with pytest.raises(JournalError, match="existe déjà"):
        journal.add_personal_criterion(user, "méditation (minutes)", CriterionKind.MINUTES)
    note = journal.add_personal_criterion(user, "Note", CriterionKind.TEXT)
    assert note.key == "note_2"  # « note » est déjà une colonne du tableur
    saved = journal.save_settings(
        UserSettings(user_id=user.id, criteria_keys=["meditation_minutes"], onboarded_at=journal.now())
    )
    assert saved.criteria_keys == ["meditation_minutes"]


# ---------- tableau de bord, import, export ----------
def test_dashboard(journal, user) -> None:
    journal.add_note(user, _draft(occurred_at=datetime(2026, 12, 8, 9, 0, tzinfo=PARIS), mood=4))
    journal.add_note(user, _draft(mood=8))
    board = journal.dashboard(user, start=date(2026, 12, 1))
    assert (board.start, board.end, len(board.notes)) == (date(2026, 12, 1), TODAY, 2)
    assert len(board.daily) == 10 and int(board.daily["n_notes"].sum()) == 2
    assert board.timeline is not None and board.circumplex is not None and board.who5_figure is None
    assert board.notice is None
    assert journal.dashboard(journal.account(simulation=True)).notice is not None


def test_empty_dashboard(journal, user) -> None:
    board = journal.dashboard(user)
    assert board.notes.empty and board.daily.empty and board.start is None


def test_preview_does_not_write(journal, user, write_workbook) -> None:
    path = write_workbook([{"date": date(2026, 12, 1), "heure": time(9, 0), "bonheur": 5, "energie": 5}])
    preview = journal.preview_import(path)
    assert (preview.n_entries, preview.n_replaced) == (1, 0)
    assert journal.list_notes(user) == []
    journal.import_file(path)
    assert journal.preview_import(path).n_replaced == 1


def test_export_archive(journal, user) -> None:
    journal.add_note(user, _draft())
    with zipfile.ZipFile(io.BytesIO(journal.export_archive(user))) as archive:
        assert sorted(archive.namelist()) == ["mentalflow-jours.csv", "mentalflow-notes.csv", "mentalflow-who5.csv"]
        assert "2026-12-10" in archive.read("mentalflow-notes.csv").decode("utf-8")


def test_now_is_in_the_user_timezone(journal) -> None:
    assert journal.now().utcoffset() == timedelta(hours=1)
    assert journal.now().astimezone(UTC) == NOW.astimezone(UTC)


def test_simulated_notes_are_never_in_the_future(journal) -> None:
    journal.simulate(days=10, seed=3)
    demo = journal.account(simulation=True)
    notes = journal.list_notes(demo)
    assert notes and max(n.occurred_at for n in notes) <= NOW
    assert all(s.answered_on <= NOW.date() for s in journal.who5_status(demo).history)
