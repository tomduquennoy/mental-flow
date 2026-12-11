"""Prévention : numéros toujours présents, fraîcheur vérifiée, messages sobres sans lecture des textes."""

from datetime import date, timedelta

import pytest

from mentalflow.analysis.domain.models.analysis_config import AnalysisConfig
from mentalflow.prevention.domain.models.prevention_model import PreventionConfig
from mentalflow.prevention.server_side.prevention_service import PreventionService
from mentalflow.shared.domain.models.mood_model import MessageLevel, Who5Score

TODAY = date(2026, 12, 2)


@pytest.fixture
def service() -> PreventionService:
    return PreventionService(PreventionConfig(), AnalysisConfig())


def test_helplines_file(service) -> None:
    info = service.info()
    numbers = {h.number: h for h in info.helplines}
    assert {"15", "112", "114", "3114"} <= set(numbers)
    assert "3114" in info.footer
    assert numbers["3114"].href == "tel:3114"
    assert numbers["114"].href == "sms:114"
    assert numbers["09 72 39 40 50"].href == "tel:0972394050"


def test_helplines_must_be_checked_every_six_months(service) -> None:
    verified = service.info().last_verified
    assert not service.is_stale(verified + timedelta(days=150))
    assert service.is_stale(verified + timedelta(days=200))


def test_onboarding_says_what_the_app_is_not(service) -> None:
    text = service.onboarding_text()
    assert "pas un outil de soin ni de diagnostic" in text
    assert service.info().footer in text


def test_low_note_gives_a_sober_message_with_numbers(service, make_entry) -> None:
    entries = [make_entry(TODAY - timedelta(days=3), mood=2, note="texte très personnel")]
    [message] = service.context_messages(entries, {}, None, [], TODAY)
    assert message.reason == "note_basse" and message.level is MessageLevel.SUPPORT
    assert "3114" in message.text
    assert "texte très personnel" not in message.text  # les textes libres ne sont jamais lus


def test_old_low_note_gives_no_message(service, make_entry) -> None:
    assert service.context_messages([make_entry(TODAY - timedelta(days=10), mood=1)], {}, None, [], TODAY) == []


def test_rolling_mean_under_personal_threshold(service) -> None:
    rolling = {TODAY - timedelta(days=1): 3.9}
    [message] = service.context_messages([], rolling, 4.2, [], TODAY)
    assert message.reason == "moyenne_sous_repere" and message.level is MessageLevel.INFO
    assert service.context_messages([], rolling, None, [], TODAY) == []  # pas de repère avant 28 jours notés


def test_recent_low_who5(service) -> None:
    recent = Who5Score(answered_on=TODAY - timedelta(days=5), raw_score=9, percent=36, is_low=True)
    old = Who5Score(answered_on=TODAY - timedelta(days=60), raw_score=9, percent=36, is_low=True)
    assert [m.reason for m in service.context_messages([], {}, None, [recent], TODAY)] == ["who5_bas"]
    assert service.context_messages([], {}, None, [old], TODAY) == []
