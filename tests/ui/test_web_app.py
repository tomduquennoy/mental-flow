"""Appli Streamlit, testée sans navigateur (AppTest) : chaque écran s'affiche et enregistre ce qu'il doit.

Le service du journal est le même objet que celui de l'appli : les vérifications passent par lui.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from datetime import time, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from mentalflow.initializer import get_app_context, reset_app_context
from mentalflow.journal.domain.interfaces.base_journal_service import BaseJournalService
from mentalflow.journal.domain.models.journal_model import NoteDraft
from mentalflow.shared.config.config import PROJECT_ROOT
from mentalflow.shared.domain.models.mood_model import (
    CriterionKind,
    CriterionValue,
    EntrySource,
    Quadrant,
    TrackingLevel,
    TrackingModule,
    UserSettings,
)
from mentalflow.user_side.web import session

APP = PROJECT_ROOT / "src" / "mentalflow" / "user_side" / "web" / "app.py"
PAGES = [
    "views/nouvelle_note.py",
    "views/mes_notes.py",
    "views/tableau_de_bord.py",
    "views/who5.py",
    "views/import_export.py",
    "views/reglages.py",
    "views/aide.py",
]


@pytest.fixture(autouse=True)
def no_local_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    """Les tests ignorent le .env et le mot de passe de l'ordinateur qui les lance."""
    from mentalflow.user_side.web import access

    monkeypatch.setattr(access, "ENV_FILE", Path("/nonexistent/.env"))
    monkeypatch.setenv(access.PASSWORD_ENV, "")


@pytest.fixture
def journal(database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[BaseJournalService]:
    """Base jetable, partagée par le test et l'appli (même contexte)."""
    monkeypatch.setenv("MENTALFLOW_DATABASE_URL", database_url)
    monkeypatch.delenv(session.SETTINGS_ENV, raising=False)
    reset_app_context()
    session._context.clear()
    yield get_app_context().journal
    session._context.clear()
    reset_app_context()


@pytest.fixture
def onboarded(journal: BaseJournalService) -> BaseJournalService:
    """Premier lancement déjà fait, niveau approfondi : tous les blocs de la saisie sont affichés."""
    user = journal.account()
    journal.save_settings(UserSettings.from_preset(user.id, TrackingLevel.DEEP, onboarded_at=journal.now()))
    return journal


@pytest.fixture
def open_app() -> Callable[..., AppTest]:
    def _open(page: str | None = None, demo: bool = False) -> AppTest:
        at = AppTest.from_file(str(APP), default_timeout=60)
        if demo:
            at.session_state[session.DEMO] = True
        at.run()
        if page:
            at.switch_page(page).run()
        assert not at.exception, at.exception
        return at

    return _open


def _button(at: AppTest, label: str):
    return next(b for b in at.button if b.label == label)


def _texts(at: AppTest) -> str:
    parts = [
        e.value for kind in ("markdown", "caption", "info", "success", "error", "warning") for e in getattr(at, kind)
    ]
    return "\n".join(str(p) for p in parts)


# ---------- premier lancement ----------
def test_first_launch_explains_and_saves_the_chosen_level(journal, open_app) -> None:
    at = open_app()
    assert at.title[0].value == "Bienvenue dans Mental Flow"
    text = _texts(at)
    assert "pas un outil de soin ni de diagnostic" in text and "3114" in text and "15 ou 112" in text
    assert _button(at, "Commencer").disabled  # il faut d'abord cocher la case

    at.radio(key="mf_welcome_level").set_value(TrackingLevel.LIGHT)
    at.checkbox(key="mf_welcome_understood").check().run()
    _button(at, "Commencer").click().run()

    settings = journal.settings(journal.account())
    assert settings.onboarded_at is not None and settings.level is TrackingLevel.LIGHT and not settings.modules
    assert at.title[0].value == "Nouvelle note"


def test_demo_from_the_welcome_screen_leaves_my_account_untouched(journal, open_app) -> None:
    at = open_app()
    _button(at, "Explorer d'abord avec des données fictives").click().run()
    assert not at.exception
    assert at.title[0].value == "Nouvelle note"
    assert "Mode démo" in _texts(at)
    assert journal.list_notes(journal.account(simulation=True))
    assert journal.settings(journal.account()).onboarded_at is None


# ---------- nouvelle note ----------
def test_new_note_is_saved_and_the_form_starts_again_empty(onboarded, open_app) -> None:
    at = open_app()
    at.pills(key="note0_mood__scale").set_value(7)
    at.pills(key="note0_energy__scale").set_value(5)
    at.text_area(key="note0_note").input("  Bonne journée  ")
    at.button(key="note0_save").click().run()

    notes = onboarded.list_notes(onboarded.account())
    assert [(n.mood, n.energy, n.tension, n.note, n.source) for n in notes] == [
        (7, 5, None, "Bonne journée", EntrySource.APP)
    ]
    assert "Note enregistrée" in at.success[0].value
    assert at.pills(key="note1_mood__scale").value is None  # nouveau formulaire, rien de pré-choisi


def test_mood_and_energy_are_required(onboarded, open_app) -> None:
    at = open_app()
    at.pills(key="note0_mood__scale").set_value(6)
    at.button(key="note0_save").click().run()
    assert "Choisis ton bonheur et ton énergie" in at.error[0].value
    assert onboarded.list_notes(onboarded.account()) == []


def test_low_note_shows_a_sober_message_with_the_helplines(onboarded, open_app) -> None:
    at = open_app()
    at.pills(key="note0_mood__scale").set_value(1)
    at.pills(key="note0_energy__scale").set_value(2)
    at.button(key="note0_save").click().run()
    assert any("3114" in info.value for info in at.info)
    assert not at.error  # jamais d'alerte rouge pour une note basse


def test_full_note_with_emotions_sheet_and_criteria(onboarded, open_app) -> None:
    today = onboarded.today()
    at = open_app()
    at.pills(key="note0_mood__scale").set_value(3)
    at.pills(key="note0_energy__scale").set_value(4)
    at.pills(key="note0_tension__scale").set_value(8)
    at.multiselect(key="note0_emotions").set_value(["anxiété", "Nostalgie"]).run()
    at.pills(key="note0_intensity_anxiété__scale").set_value(7)
    at.selectbox(key="note0_quadrant_nostalgie").set_value(Quadrant.UNPLEASANT_LOW)
    at.toggle(key="note0_major").set_value(True).run()
    at.pills(key="note0_trigger").set_value("travail")
    at.text_area(key="note0_situation").input("Réunion tendue")
    at.text_area(key="note0_thought").input("Je n'y arriverai pas")
    at.pills(key=f"note0_crit_{today}_sleep_quality__scale").set_value(5)
    at.number_input(key=f"note0_crit_{today}_sport_minutes").set_value(30)
    at.pills(key=f"note0_crit_{today}_music").set_value("oui")
    at.button(key="note0_save").click().run()
    assert not at.exception

    (note,) = onboarded.list_notes(onboarded.account())
    assert (note.mood, note.energy, note.tension) == (3, 4, 8)
    assert [(t.word, t.intensity) for t in note.emotions] == [("anxiété", 7), ("nostalgie", None)]
    assert onboarded.emotion_words(onboarded.account())["nostalgie"] is Quadrant.UNPLEASANT_LOW
    assert note.is_major_change and note.major_change.trigger_category == "travail"
    assert note.major_change.thought == "Je n'y arriverai pas" and note.major_change.reaction is None
    assert {v.criterion_key: (v.value_num, v.value_text) for v in note.criteria} == {
        "sleep_quality": (5.0, None),
        "sport_minutes": (30.0, None),
        "music": (1.0, "oui"),
    }


def test_note_about_a_past_moment_is_marked_written_later(onboarded, open_app) -> None:
    yesterday = onboarded.now().date() - timedelta(days=1)
    at = open_app()
    at.toggle(key="note0_now").set_value(False).run()
    at.date_input(key="note0_day").set_value(yesterday)
    at.time_input(key="note0_time").set_value(time(20, 0))
    at.pills(key="note0_mood__scale").set_value(5)
    at.pills(key="note0_energy__scale").set_value(5)
    at.button(key="note0_save").click().run()

    (note,) = onboarded.list_notes(onboarded.account())
    assert note.local_date == yesterday and note.recorded_late is True
    assert note.occurred_at.astimezone(onboarded.now().tzinfo).time() == time(20, 0)


def test_day_criteria_are_prefilled_and_only_changes_are_saved(onboarded, open_app) -> None:
    user = onboarded.account()
    today = onboarded.today()
    onboarded.add_note(
        user,
        NoteDraft(mood=6, energy=6, criteria=[CriterionValue(criterion_key="sleep_quality", value_num=6)]),
    )
    at = open_app()
    assert at.pills(key=f"note0_crit_{today}_sleep_quality__scale").value == 6  # déjà noté aujourd'hui
    at.pills(key="note0_mood__scale").set_value(7)
    at.pills(key="note0_energy__scale").set_value(7)
    at.number_input(key=f"note0_crit_{today}_sport_minutes").set_value(45)
    at.button(key="note0_save").click().run()

    latest = max(onboarded.list_notes(user), key=lambda n: n.created_at)
    assert [v.criterion_key for v in latest.criteria] == ["sport_minutes"]
    assert onboarded.day_values(user, today)["sleep_quality"].value_num == 6


# ---------- mes notes : modifier, supprimer ----------
def test_edit_a_note_from_the_list(onboarded, open_app) -> None:
    user = onboarded.account()
    entry = onboarded.add_note(user, NoteDraft(mood=4, energy=5, note="avant")).entry
    at = open_app("views/mes_notes.py")
    at.button(key=f"edit_{entry.id}").click().run()
    assert at.title[0].value == "Modifier une note"
    assert at.pills(key="note1_mood__scale").value == 4
    at.pills(key="note1_mood__scale").set_value(8)
    at.text_area(key="note1_note").input("après")
    at.button(key="note1_save").click().run()

    assert not at.exception
    assert at.title[0].value == "Mes notes"
    assert "Note modifiée" in at.success[0].value
    saved = onboarded.get_note(user, entry.id)
    assert (saved.mood, saved.note, saved.occurred_at) == (8, "après", entry.occurred_at)


def test_delete_asks_first_then_can_be_undone(onboarded, open_app) -> None:
    user = onboarded.account()
    entry = onboarded.add_note(user, NoteDraft(mood=5, energy=5)).entry
    at = open_app("views/mes_notes.py")
    at.button(key=f"delete_{entry.id}").click().run()
    assert onboarded.list_notes(user)  # rien n'est supprimé avant la confirmation
    at.button(key="mf-confirm-delete").click().run()
    assert onboarded.list_notes(user) == []
    at.button(key="mf-undo").click().run()
    assert [n.id for n in onboarded.list_notes(user)] == [entry.id]
    assert "Note restaurée" in at.success[0].value


def test_spreadsheet_notes_cannot_be_edited_in_the_app(onboarded, open_app, write_workbook) -> None:
    path = write_workbook([{"date": onboarded.today(), "heure": time(12, 0), "bonheur": 6, "energie": 5}])
    onboarded.import_file(path)
    (entry,) = onboarded.list_notes(onboarded.account())
    at = open_app("views/mes_notes.py")
    assert not [b for b in at.button if b.key in (f"edit_{entry.id}", f"delete_{entry.id}")]
    assert "Importée du tableur" in _texts(at)


# ---------- WHO-5 ----------
def test_who5_form_saves_the_score(onboarded, open_app) -> None:
    at = open_app("views/who5.py")
    for number, answer in enumerate([3, 3, 2, 3, 4], start=1):
        at.radio(key=f"who5_0_{number}").set_value(answer)
    _button(at, "Enregistrer").click().run()
    assert "60 sur 100" in at.success[0].value
    assert onboarded.who5_status(onboarded.account()).last.percent == 60


def test_who5_needs_the_five_answers(onboarded, open_app) -> None:
    at = open_app("views/who5.py")
    at.radio(key="who5_0_1").set_value(5)
    _button(at, "Enregistrer").click().run()
    assert "Il manque une réponse" in at.error[0].value
    assert onboarded.who5_status(onboarded.account()).last is None


def test_low_who5_gets_the_sober_message(onboarded, open_app) -> None:
    at = open_app("views/who5.py")
    for number in range(1, 6):
        at.radio(key=f"who5_0_{number}").set_value(1)
    _button(at, "Enregistrer").click().run()
    assert any("sous le repère" in info.value for info in at.info)


# ---------- réglages ----------
def test_settings_apply_a_level_then_save(onboarded, open_app) -> None:
    at = open_app("views/reglages.py")
    assert _button(at, "Enregistrer les réglages").disabled  # rien à enregistrer
    at.radio(key="settings_0_level").set_value(TrackingLevel.LIGHT).run()
    assert at.toggle(key="settings_0_leger_tension").value is False
    at.toggle(key="settings_0_leger_tension").set_value(True).run()
    _button(at, "Enregistrer les réglages").click().run()

    settings = onboarded.settings(onboarded.account())
    assert settings.level is TrackingLevel.LIGHT and settings.modules == {TrackingModule.TENSION}
    assert "Réglages enregistrés" in at.success[0].value


def test_add_a_personal_criterion(onboarded, open_app) -> None:
    at = open_app("views/reglages.py")
    next(t for t in at.text_input if t.label == "Nom du critère").input("Méditation (minutes)")
    next(s for s in at.selectbox if s.label == "Type de valeur").set_value(CriterionKind.MINUTES)
    _button(at, "Ajouter").click().run()

    user = onboarded.account()
    assert "meditation_minutes" in onboarded.settings(user).criteria_keys
    assert any(c.key == "meditation_minutes" and c.is_personal for c in onboarded.criteria(user))


def test_without_the_who5_module_the_page_is_not_offered(onboarded, open_app) -> None:
    user = onboarded.account()
    settings = onboarded.settings(user)
    onboarded.save_settings(settings.model_copy(update={"modules": settings.modules - {TrackingModule.WHO5}}))
    at = open_app()
    with pytest.raises(ValueError, match="Could not find a navigation page"):
        at.switch_page("views/who5.py").run()


# ---------- import ----------
def test_import_shows_a_preview_before_replacing(onboarded, open_app, write_workbook) -> None:
    path = write_workbook(
        [
            {"date": onboarded.today(), "heure": time(9, 0), "bonheur": 6, "energie": 5},
            {"date": onboarded.today(), "heure": time(18, 0), "bonheur": 4, "energie": 3},
        ]
    )
    at = open_app("views/import_export.py")
    at.file_uploader(key="mf_upload_0").upload(path.name, path.read_bytes()).run()
    assert "**Aperçu** : 2 notes sur 1 jours" in _texts(at)
    assert onboarded.list_notes(onboarded.account()) == []  # l'aperçu n'écrit rien
    _button(at, "Importer ce fichier").click().run()
    assert len(onboarded.list_notes(onboarded.account())) == 2
    assert "Import terminé : 2 notes" in at.success[0].value


def test_import_is_disabled_in_demo_mode(onboarded, open_app) -> None:
    at = open_app("views/import_export.py", demo=True)
    assert at.file_uploader(key="mf_upload_0").disabled


# ---------- toutes les pages, aide toujours visible ----------
@pytest.mark.parametrize("demo", [False, True], ids=["mon-compte", "demo"])
@pytest.mark.parametrize("page", PAGES)
def test_every_page_renders_with_the_prevention_footer(onboarded, open_app, page, demo) -> None:
    if not demo:
        user = onboarded.account()
        for mood in (2, 6, 8):
            onboarded.add_note(user, NoteDraft(mood=mood, energy=5, tension=3))
        onboarded.add_who5(user, onboarded.today(), [3, 3, 3, 3, 3])
    at = open_app(page, demo=demo)
    assert not at.exception
    assert any("3114" in caption.value for caption in at.caption)  # pied de page de prévention
    assert ("Mode démo" in _texts(at)) is (demo and page != "views/aide.py")


def test_help_page_lists_callable_numbers(onboarded, open_app) -> None:
    at = open_app("views/aide.py")
    text = _texts(at)
    for href in ('href="tel:15"', 'href="tel:112"', 'href="sms:114"', 'href="tel:3114"', 'href="tel:0972394050"'):
        assert href in text
    assert "ne remplace pas un suivi" in text


# ---------- phase 3 : appli en ligne ----------
def _all_text(at: AppTest) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [w.value for w in at.warning]
    return "\n".join(str(p) for p in parts)


def test_password_from_the_secrets_locks_the_app_but_not_the_helplines(onboarded, monkeypatch) -> None:
    from mentalflow.user_side.web import access

    at = AppTest.from_file(str(APP), default_timeout=60)
    at.secrets[access.PASSWORD_ENV] = "une phrase assez longue"
    at.run()
    assert not at.exception, at.exception
    assert at.title[0].value == "Mental Flow" and not at.tabs  # rien du journal avant le mot de passe
    assert "3114" in _all_text(at)  # les numéros d'aide ne sont jamais derrière le verrou

    at.text_input[0].input("mauvais")
    at.button[0].click().run()
    assert "Mot de passe incorrect" in at.error[0].value
    at.text_input[0].input("une phrase assez longue")
    at.button[0].click().run()
    assert not at.exception, at.exception
    assert at.title[0].value == "Nouvelle note"
    at.switch_page("views/mes_notes.py").run()
    assert at.title[0].value == "Mes notes"  # déverrouillé pour toute la session


def test_without_a_password_the_app_opens_directly(onboarded, open_app) -> None:
    assert open_app().title[0].value == "Nouvelle note"


def test_local_env_file_wins_over_the_secrets(monkeypatch, tmp_path) -> None:
    from mentalflow.user_side.web import access

    local_db = tmp_path / "local.db"
    env_file = tmp_path / ".env"
    env_file.write_text(f"MENTALFLOW_DATABASE_URL=sqlite:///{local_db}\n", encoding="utf-8")
    monkeypatch.setattr(access, "ENV_FILE", env_file)
    monkeypatch.setenv(access.DATABASE_ENV, "")
    online = {access.DATABASE_ENV: "postgresql://u:p@ne-pas-utiliser.example.org/postgres", access.PASSWORD_ENV: "x"}
    monkeypatch.setattr(access.st, "secrets", online)  # comme les secrets de l'appli en ligne
    access.load_secrets()
    assert os.environ[access.DATABASE_ENV] == f"sqlite:///{local_db}"  # le .env de l'ordinateur garde la main
    assert os.environ[access.PASSWORD_ENV] == "x"  # absent du .env : le secret s'applique

    env_file.write_text("MENTALFLOW_APP_PASSWORD=\n", encoding="utf-8")  # vide exprès : pas de mot de passe ici
    monkeypatch.setenv(access.PASSWORD_ENV, "")
    access.load_secrets()
    assert os.environ[access.PASSWORD_ENV] == ""


def test_unreachable_database_shows_what_to_do_and_the_helplines(monkeypatch) -> None:
    monkeypatch.setenv("MENTALFLOW_DATABASE_URL", "postgresql://postgres:Zebre42Lune@localhost:1/postgres")
    monkeypatch.delenv(session.SETTINGS_ENV, raising=False)
    reset_app_context()
    session._context.clear()
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception, at.exception
    text = _all_text(at)
    assert "n'arrive pas à joindre ta base" in text and "Resume project" in text
    assert "3114" in text and "Zebre42Lune" not in text
    session._context.clear()
    reset_app_context()


def test_address_with_a_broken_server_name_shows_what_to_do(monkeypatch) -> None:
    """Exemple d'adresse recopié tel quel : écran d'aide (avec les numéros), pas de trace technique."""
    bad = "postgresql://postgres.abcd:Zebre42Lune@aws-....pooler.supabase.com:5432/postgres"
    monkeypatch.setenv("MENTALFLOW_DATABASE_URL", bad)
    monkeypatch.delenv(session.SETTINGS_ENV, raising=False)
    reset_app_context()
    session._context.clear()
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception, at.exception
    text = _all_text(at)
    assert "n'est pas valide" in text and "Session pooler" in text
    assert "3114" in text and "Zebre42Lune" not in text
    session._context.clear()
    reset_app_context()


def test_settings_say_where_the_notes_are(onboarded, open_app) -> None:
    at = open_app("views/reglages.py")
    assert "sur cet ordinateur" in _all_text(at)


def test_hosted_app_without_an_online_database_warns_that_notes_would_be_lost(onboarded, monkeypatch) -> None:
    from mentalflow.user_side.web import access

    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception, at.exception
    assert "ne seraient pas gardées" not in _all_text(at)  # sur l'ordinateur : rien à signaler

    monkeypatch.setattr(access, "opened_from_afar", lambda: True)  # même appli, ouverte depuis une adresse en ligne
    at.run()
    assert not at.exception, at.exception
    assert "ne seraient pas gardées" in _all_text(at) and "MENTALFLOW_DATABASE_URL" in _all_text(at)
    assert at.title[0].value == "Nouvelle note"  # avertie, mais pas bloquée
