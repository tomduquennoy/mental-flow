"""Lecture tolérante des cellules du tableur. Une cellule vide donne None, jamais une valeur inventée.

Chaque fonction lève CellError avec un message en français quand la valeur est invalide.
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, time, timedelta

EXCEL_EPOCH = date(1899, 12, 30)
_YES = {"oui", "o", "yes", "y", "vrai", "true", "1", "x"}
_NO = {"non", "n", "no", "faux", "false", "0"}


class CellError(ValueError):
    pass


def is_blank(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return isinstance(value, str) and value.strip() == ""


def to_text(value: object) -> str | None:
    if is_blank(value):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def to_date(value: object) -> date | None:
    if is_blank(value):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return EXCEL_EPOCH + timedelta(days=int(value))
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise CellError(f"date illisible « {text} » (attendu AAAA-MM-JJ)")


_CLOCK = re.compile(r"^\s*(\d{1,2})\s*[:hH]\s*(\d{2})?(?::(\d{2}))?\s*$")


def to_time(value: object) -> time | None:
    if is_blank(value):
        return None
    if isinstance(value, datetime):
        return value.time().replace(microsecond=0)
    if isinstance(value, time):
        return value.replace(microsecond=0)
    if isinstance(value, timedelta):
        seconds = int(round(value.total_seconds()))
        if 0 <= seconds < 86400:
            return time(seconds // 3600, (seconds % 3600) // 60)
        raise CellError(f"heure hors de la journée « {value} »")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if 0 <= value < 1:  # fraction de jour d'Excel
            minutes = int(round(value * 24 * 60))
            minutes = min(minutes, 24 * 60 - 1)
            return time(minutes // 60, minutes % 60)
        raise CellError(f"heure illisible « {value} » (attendu HH:MM)")
    match = _CLOCK.match(str(value))
    if match:
        hours, minutes = int(match.group(1)), int(match.group(2) or 0)
        if hours < 24 and minutes < 60:
            return time(hours, minutes)
    raise CellError(f"heure illisible « {value} » (attendu HH:MM)")


def to_number(value: object) -> float | None:
    if is_blank(value):
        return None
    if isinstance(value, bool):
        raise CellError(f"nombre attendu, pas « {value} »")
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", ".")
    try:
        return float(text)
    except ValueError as exc:
        raise CellError(f"nombre illisible « {value} »") from exc


def to_int_in_range(value: object, low: int, high: int) -> int | None:
    number = to_number(value)
    if number is None:
        return None
    if not number.is_integer():
        raise CellError(f"entier attendu, pas « {value} »")
    if not low <= number <= high:
        raise CellError(f"valeur {int(number)} hors de l'échelle {low} à {high}")
    return int(number)


def to_float_in_range(value: object, low: float, high: float) -> float | None:
    number = to_number(value)
    if number is None:
        return None
    if not low <= number <= high:
        raise CellError(f"valeur {number:g} hors de l'intervalle {low:g} à {high:g}")
    return number


def to_bool(value: object) -> bool | None:
    if is_blank(value):
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if isinstance(value, (int, float)) and float(value) in (0.0, 1.0):
        return bool(value)
    if text in _YES:
        return True
    if text in _NO:
        return False
    raise CellError(f"oui ou non attendu, pas « {value} »")
