"""Chiffres du jour : seulement les jours notés, rien d'inventé pour les jours sans note."""

import math
from datetime import date

import pandas as pd

from mentalflow.analysis.domain.engine.daily_stats import day_criteria, summarize_days
from mentalflow.analysis.domain.models.analysis_config import AnalysisConfig
from mentalflow.analysis.server_side.pandas_analyzer import PandasAnalyzer
from mentalflow.shared.domain.models.mood_model import CriterionValue

D1, D2, D4 = date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 4)


def _entries(make_entry):
    return [
        make_entry(D1, 8, mood=3, energy=4, tension=6),
        make_entry(D1, 12, 30, mood=3, energy=4, tension=5),
        make_entry(D1, 17, mood=8, energy=7, tension=2),
        make_entry(D1, 22, mood=7, energy=5),
        make_entry(D2, 9, mood=6, energy=6),
        make_entry(D4, 1, 30, mood=4, energy=3),  # nuit du 4 au 5 : compte pour le 4
    ]


def test_example_day_from_the_template(make_entry) -> None:
    day1 = summarize_days(_entries(make_entry))[0]
    assert (day1.n_notes, day1.mood_mean, day1.mood_min, day1.mood_max, day1.mood_amplitude) == (4, 5.25, 3, 8, 5)
    assert day1.energy_mean == 5.0
    assert day1.tension_mean == 4.33  # moyenne des tensions saisies seulement


def test_days_without_notes_are_absent(make_entry) -> None:
    summaries = summarize_days(_entries(make_entry))
    assert [s.local_date for s in summaries] == [D1, D2, D4]
    assert summaries[1].tension_mean is None


def test_day_value_of_a_criterion_is_the_last_one_entered(make_entry) -> None:
    entries = [
        make_entry(D1, 9, criteria=[CriterionValue(criterion_key="sleep_quality", value_num=5)]),
        make_entry(D1, 21, criteria=[CriterionValue(criterion_key="sleep_quality", value_num=7)]),
    ]
    assert day_criteria(entries)[D1]["sleep_quality"].value_num == 7


def test_daily_frame_shows_gaps(make_entry) -> None:
    analyzer = PandasAnalyzer(AnalysisConfig(), "Europe/Paris")
    frame = analyzer.daily_frame(analyzer.daily_summaries(_entries(make_entry)), D1, D4)
    assert list(frame["local_date"]) == list(pd.date_range(D1, D4))
    gap = frame.iloc[2]
    assert gap["n_notes"] == 0 and math.isnan(gap["mood_mean"])


def test_notes_frame_uses_local_time(make_entry) -> None:
    analyzer = PandasAnalyzer(AnalysisConfig(), "Europe/Paris")
    notes = analyzer.notes_frame(_entries(make_entry))
    night = notes.iloc[-1]
    assert night["local_date"] == pd.Timestamp(D4)
    assert night["local_time"] == pd.Timestamp("2026-12-05 01:30")
