"""Valeurs des critères du jour : saisie de l'appli <-> valeur stockée.

Même codage que l'import du tableur : une heure devient 22.5 et « 22:30 », oui/non devient 1 ou 0 et « oui » ou
« non », les nombres restent dans les bornes du tableur. Une case vide reste vide (aucune valeur inventée).
"""

from __future__ import annotations

from datetime import time

from mentalflow.shared.domain.models.mood_model import CRITERION_RANGES, Criterion, CriterionKind, CriterionValue

InputValue = int | float | bool | time | str | None


class CriterionValueError(ValueError):
    """Valeur hors des bornes du critère ; le message, en français, le dit."""


def _in_range(criterion: Criterion, number: float) -> float:
    low, high = CRITERION_RANGES[criterion.kind]
    if not low <= number <= high:
        raise CriterionValueError(f"{criterion.label} : la valeur doit être entre {low:g} et {high:g}.")
    return number


def criterion_value(criterion: Criterion, raw: InputValue) -> CriterionValue | None:
    """Valeur saisie dans l'appli -> valeur enregistrée sur la note (None si rien n'est saisi)."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    key = criterion.key
    match criterion.kind:
        case CriterionKind.CLOCK_TIME:
            if not isinstance(raw, time):
                raise CriterionValueError(f"{criterion.label} : une heure est attendue.")
            return CriterionValue(
                criterion_key=key, value_num=round(raw.hour + raw.minute / 60, 4), value_text=raw.strftime("%H:%M")
            )
        case CriterionKind.YES_NO:
            flag = bool(raw)
            return CriterionValue(criterion_key=key, value_num=float(flag), value_text="oui" if flag else "non")
        case CriterionKind.SCORE_0_10 | CriterionKind.MINUTES | CriterionKind.COUNT:
            return CriterionValue(criterion_key=key, value_num=_in_range(criterion, float(round(float(raw)))))
        case CriterionKind.HOURS:
            return CriterionValue(criterion_key=key, value_num=_in_range(criterion, float(raw)))
        case CriterionKind.NUMBER:
            return CriterionValue(criterion_key=key, value_num=float(raw))
        case _:
            return CriterionValue(criterion_key=key, value_text=str(raw).strip())


def criterion_input(criterion: Criterion, value: CriterionValue | None) -> InputValue:
    """Valeur enregistrée -> valeur à montrer dans le champ de saisie (pré-remplissage, modification)."""
    if value is None:
        return None
    match criterion.kind:
        case CriterionKind.CLOCK_TIME:
            if value.value_text and ":" in value.value_text:
                hours, minutes = value.value_text.split(":", 1)
                return time(int(hours) % 24, int(minutes[:2]) % 60)
            if value.value_num is None:
                return None
            total = round(value.value_num * 60)
            return time((total // 60) % 24, total % 60)
        case CriterionKind.YES_NO:
            if value.value_num is not None:
                return bool(value.value_num)
            return (value.value_text or "").strip().lower() == "oui" if value.value_text else None
        case CriterionKind.SCORE_0_10 | CriterionKind.MINUTES | CriterionKind.COUNT:
            return None if value.value_num is None else int(round(value.value_num))
        case CriterionKind.HOURS | CriterionKind.NUMBER:
            return value.value_num
        case _:
            return value.value_text


def criterion_display(criterion: Criterion, value: CriterionValue) -> str:
    """Texte court pour la liste des notes, par exemple « Sport (minutes) : 30 » ou « Musique : oui »."""
    if value.value_text is not None:
        shown = value.value_text
    elif value.value_num is None:
        shown = "–"
    elif criterion.kind is CriterionKind.SCORE_0_10:
        shown = f"{value.value_num:g}/10"
    else:
        shown = f"{value.value_num:g}".replace(".", ",")
    return f"{criterion.label} : {shown}"
