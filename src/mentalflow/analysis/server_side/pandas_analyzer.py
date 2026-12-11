"""Calculs avec pandas pour les tableaux et les graphiques."""

from __future__ import annotations

from datetime import date
from zoneinfo import ZoneInfo

import pandas as pd

from mentalflow.analysis.domain.engine import baseline, daily_stats
from mentalflow.analysis.domain.engine.who5_scoring import score_who5
from mentalflow.analysis.domain.interfaces.base_analyzer import BaseAnalyzer
from mentalflow.shared.domain.models.mood_model import (
    CriterionValue,
    DaySummary,
    Entry,
    QuestionnaireResponse,
    Who5Score,
)


class PandasAnalyzer(BaseAnalyzer):
    def daily_summaries(self, entries: list[Entry]) -> list[DaySummary]:
        return daily_stats.summarize_days(entries)

    def notes_frame(self, entries: list[Entry]) -> pd.DataFrame:
        tz = ZoneInfo(self._timezone)
        rows = [
            {
                "local_date": pd.Timestamp(e.local_date),
                "local_time": pd.Timestamp(e.occurred_at.astimezone(tz).replace(tzinfo=None)),
                "mood": e.mood,
                "energy": e.energy,
                "tension": e.tension,
                "note": e.note or "",
                "is_major_change": bool(e.is_major_change),
            }
            for e in entries
        ]
        columns = ["local_date", "local_time", "mood", "energy", "tension", "note", "is_major_change"]
        return pd.DataFrame(rows, columns=columns)

    def daily_frame(
        self, summaries: list[DaySummary], start: date | None = None, end: date | None = None
    ) -> pd.DataFrame:
        frame = pd.DataFrame([s.model_dump() for s in summaries])
        if frame.empty:
            return frame
        frame["local_date"] = pd.to_datetime(frame["local_date"])
        first = pd.Timestamp(start) if start else frame["local_date"].min()
        last = pd.Timestamp(end) if end else frame["local_date"].max()
        calendar = pd.date_range(first, last, freq="D", name="local_date")
        frame = frame.set_index("local_date").reindex(calendar).reset_index()
        frame["n_notes"] = frame["n_notes"].fillna(0).astype(int)  # 0 note = jour manquant ; les moyennes restent NaN
        return frame

    def criteria_frame(self, entries: list[Entry]) -> pd.DataFrame:
        per_day = daily_stats.day_criteria(entries)
        rows = []
        for day, values in sorted(per_day.items()):
            row: dict[str, object] = {"local_date": pd.Timestamp(day)}
            for key, value in values.items():
                row[key] = value.value_num if value.value_num is not None else value.value_text
            rows.append(row)
        return pd.DataFrame(rows)

    def day_values(self, entries: list[Entry]) -> dict[date, dict[str, CriterionValue]]:
        return daily_stats.day_criteria(entries)

    def who5_scores(self, responses: list[QuestionnaireResponse]) -> list[Who5Score]:
        scores = (score_who5(r, self._config.who5_low_threshold) for r in responses)
        return sorted((s for s in scores if s is not None), key=lambda s: s.answered_on)

    def rolling_mood(self, summaries: list[DaySummary]) -> dict[date, float]:
        return baseline.rolling_mood(summaries, self._config.rolling_window_days, self._config.min_noted_days_in_window)

    def personal_low_threshold(self, summaries: list[DaySummary]) -> float | None:
        return baseline.personal_low_threshold(
            self.rolling_mood(summaries),
            len(summaries),
            self._config.baseline_quantile,
            self._config.min_days_for_baseline,
        )
