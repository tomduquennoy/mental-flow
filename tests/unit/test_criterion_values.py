"""Critères du jour : la saisie de l'appli suit le même codage que l'import du tableur."""

from __future__ import annotations

from datetime import time

import pytest

from mentalflow.shared.domain.engine.criterion_values import (
    CriterionValueError,
    criterion_display,
    criterion_input,
    criterion_value,
)
from mentalflow.shared.domain.models.columns_model import DEFAULT_CRITERIA
from mentalflow.shared.domain.models.mood_model import Criterion, CriterionKind, CriterionValue

BY_KEY = {c.key: c for c in DEFAULT_CRITERIA}


@pytest.mark.parametrize(
    ("key", "raw", "num", "text"),
    [
        ("sleep_bedtime", time(22, 30), 22.5, "22:30"),
        ("music", True, 1.0, "oui"),
        ("outdoors", False, 0.0, "non"),
        ("sleep_quality", 7, 7.0, None),
        ("sport_minutes", 45, 45.0, None),
        ("alcohol_drinks", 2, 2.0, None),
        ("screen_hours", 1.5, 1.5, None),
    ],
)
def test_app_value_matches_spreadsheet_encoding(key, raw, num, text) -> None:
    value = criterion_value(BY_KEY[key], raw)
    assert value == CriterionValue(criterion_key=key, value_num=num, value_text=text)
    assert criterion_input(BY_KEY[key], value) == raw  # aller-retour sans perte


@pytest.mark.parametrize("raw", [None, "", "   "])
def test_empty_input_stays_empty(raw) -> None:
    assert criterion_value(BY_KEY["sleep_quality"], raw) is None


def test_out_of_range_is_refused_with_a_french_message() -> None:
    with pytest.raises(CriterionValueError, match="entre 0 et 10"):
        criterion_value(BY_KEY["sleep_quality"], 11)


def test_personal_text_and_number_criteria() -> None:
    text = Criterion(key="lieu", label="Lieu", kind=CriterionKind.TEXT, is_personal=True)
    number = Criterion(key="poids", label="Poids", kind=CriterionKind.NUMBER, is_personal=True)
    assert criterion_value(text, "  bureau ") == CriterionValue(criterion_key="lieu", value_text="bureau")
    assert criterion_value(number, 71.3) == CriterionValue(criterion_key="poids", value_num=71.3)
    assert criterion_input(text, None) is None


def test_clock_time_read_from_number_when_text_is_missing() -> None:
    stored = CriterionValue(criterion_key="sleep_waketime", value_num=7.25)
    assert criterion_input(BY_KEY["sleep_waketime"], stored) == time(7, 15)


def test_display_for_the_notes_list() -> None:
    assert criterion_display(BY_KEY["sleep_quality"], CriterionValue(criterion_key="sleep_quality", value_num=6)) == (
        "Qualité du sommeil : 6/10"
    )
    assert criterion_display(BY_KEY["music"], CriterionValue(criterion_key="music", value_num=1, value_text="oui")) == (
        "Musique : oui"
    )
    assert criterion_display(BY_KEY["screen_hours"], CriterionValue(criterion_key="screen_hours", value_num=1.5)) == (
        "Écran de loisir (heures) : 1,5"
    )
