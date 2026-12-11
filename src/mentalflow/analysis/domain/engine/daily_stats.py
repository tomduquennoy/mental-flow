"""Chiffres du jour, calculés seulement pour les jours notés. Un jour sans note reste absent."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from statistics import fmean

from mentalflow.shared.domain.models.mood_model import CriterionValue, DaySummary, Entry


def summarize_days(entries: list[Entry]) -> list[DaySummary]:
    by_day: dict[date, list[Entry]] = defaultdict(list)
    for entry in entries:
        by_day[entry.local_date].append(entry)
    summaries = []
    for day in sorted(by_day):
        notes = by_day[day]
        moods = [e.mood for e in notes]
        tensions = [e.tension for e in notes if e.tension is not None]
        summaries.append(
            DaySummary(
                local_date=day,
                n_notes=len(notes),
                mood_mean=round(fmean(moods), 2),
                mood_min=min(moods),
                mood_max=max(moods),
                mood_amplitude=max(moods) - min(moods),
                energy_mean=round(fmean(e.energy for e in notes), 2),
                tension_mean=round(fmean(tensions), 2) if tensions else None,
            )
        )
    return summaries


def day_criteria(entries: list[Entry]) -> dict[date, dict[str, CriterionValue]]:
    """Valeur du jour de chaque critère : la dernière saisie ce jour-là (ordre des instants)."""
    values: dict[date, dict[str, CriterionValue]] = defaultdict(dict)
    for entry in sorted(entries, key=lambda e: e.occurred_at):
        for value in entry.criteria:
            values[entry.local_date][value.criterion_key] = value
    return dict(values)
