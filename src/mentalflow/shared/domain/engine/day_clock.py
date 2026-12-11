"""Horloge du jour : à quel jour appartient une note, et quel instant réel correspond à une ligne du tableur.

Règle : une note écrite avant l'heure de bascule (4 h par défaut) compte pour la veille.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo


def local_date_of(occurred_at: datetime, timezone: str, cutoff_hour: int) -> date:
    """Jour concerné par une note prise à l'instant occurred_at (appli : heure de l'appareil)."""
    local = occurred_at.astimezone(ZoneInfo(timezone))
    return (local - timedelta(hours=cutoff_hour)).date()


def occurred_at_from_sheet(day: date, clock: time, timezone: str, cutoff_hour: int) -> datetime:
    """Instant réel (UTC) d'une ligne du tableur.

    Le tableur porte le jour concerné : une note à 1 h datée du 3 a été écrite le 4 à 1 h.
    """
    real_day = day + timedelta(days=1) if clock.hour < cutoff_hour else day
    local = datetime.combine(real_day, clock.replace(tzinfo=None), tzinfo=ZoneInfo(timezone))
    return local.astimezone(UTC)


def local_clock_of(occurred_at: datetime, timezone: str) -> time:
    """Heure locale affichée (HH:MM) d'une note."""
    return occurred_at.astimezone(ZoneInfo(timezone)).time().replace(second=0, microsecond=0)
