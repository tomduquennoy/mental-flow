"""Moyenne glissante et seuil personnel.

« Nettement sous ta moyenne habituelle » = la moyenne des 7 derniers jours passe sous ton propre
10e centile des moyennes sur 7 jours. Le seuil n'est calibré qu'après assez de jours notés.
Heuristique de confort, pas un outil de détection : à évoquer avec ta psychologue.
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import fmean, quantiles

from mentalflow.shared.domain.models.mood_model import DaySummary


def rolling_mood(summaries: list[DaySummary], window_days: int, min_noted_days: int) -> dict[date, float]:
    """Moyenne des moyennes du jour sur une fenêtre calendaire glissante, si assez de jours notés dedans."""
    by_day = {s.local_date: s.mood_mean for s in summaries}
    if not by_day:
        return {}
    result: dict[date, float] = {}
    day, last = min(by_day), max(by_day)
    while day <= last:
        window = [by_day[d] for d in (day - timedelta(days=k) for k in range(window_days)) if d in by_day]
        if len(window) >= min_noted_days:
            result[day] = round(fmean(window), 2)
        day += timedelta(days=1)
    return result


def personal_low_threshold(
    rolling: dict[date, float], n_noted_days: int, quantile: float, min_days: int
) -> float | None:
    """Seuil bas personnel, ou None tant que l'historique est trop court."""
    if n_noted_days < min_days or len(rolling) < 10:
        return None
    cut_points = quantiles(list(rolling.values()), n=100, method="inclusive")
    return round(cut_points[max(0, int(round(quantile * 100)) - 1)], 2)
