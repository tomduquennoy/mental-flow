"""WHO-5 (score sur 100, repère de 50) et repère personnel (10e centile après 28 jours notés)."""

from datetime import date, timedelta

from mentalflow.analysis.domain.engine.baseline import personal_low_threshold, rolling_mood
from mentalflow.analysis.domain.engine.who5_scoring import score_who5
from mentalflow.shared.domain.models.mood_model import DaySummary, QuestionnaireResponse

DAY = date(2026, 12, 1)


def _who5(user_id, items):
    return QuestionnaireResponse(user_id=user_id, answered_on=DAY, items=items)


def test_who5_score(user_id) -> None:
    score = score_who5(_who5(user_id, [3, 3, 3, 3, 3]), 50)
    assert (score.raw_score, score.percent, score.is_low) == (15, 60, False)
    low = score_who5(_who5(user_id, [2, 2, 2, 2, 1]), 50)
    assert (low.raw_score, low.percent, low.is_low) == (9, 36, True)


def test_incomplete_who5_has_no_score(user_id) -> None:
    assert score_who5(_who5(user_id, [3, None, 3, 3, 3]), 50) is None


def _summaries(moods: list[float | None]) -> list[DaySummary]:
    return [
        DaySummary(
            local_date=DAY + timedelta(days=k),
            n_notes=1,
            mood_mean=m,
            mood_min=int(m),
            mood_max=int(m),
            mood_amplitude=0,
            energy_mean=5,
        )
        for k, m in enumerate(moods)
        if m is not None
    ]


def test_rolling_mean_needs_enough_noted_days() -> None:
    rolling = rolling_mood(_summaries([6, None, None, None, 4, 5]), window_days=7, min_noted_days=3)
    assert list(rolling) == [DAY + timedelta(days=5)]
    assert rolling[DAY + timedelta(days=5)] == 5.0


def test_personal_threshold_waits_for_28_noted_days() -> None:
    summaries = _summaries([5 + (k % 5) for k in range(20)])
    rolling = rolling_mood(summaries, 7, 3)
    assert personal_low_threshold(rolling, len(summaries), 0.10, 28) is None


def test_personal_threshold_is_a_low_percentile() -> None:
    summaries = _summaries([5 + (k % 5) for k in range(60)])
    rolling = rolling_mood(summaries, 7, 3)
    threshold = personal_low_threshold(rolling, len(summaries), 0.10, 28)
    values = sorted(rolling.values())
    assert values[0] <= threshold <= values[len(values) // 2]
