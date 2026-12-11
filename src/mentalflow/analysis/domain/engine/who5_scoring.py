"""Score du WHO-5 (OMS) : somme des 5 réponses (0 à 25), multipliée par 4 (0 à 100).

Repère de l'OMS : sous 50, un bien-être bas qui mérite d'en parler à un professionnel.
Ce n'est jamais un diagnostic. Sans les 5 réponses, aucun score n'est calculé.
"""

from __future__ import annotations

from mentalflow.shared.domain.models.mood_model import Instrument, QuestionnaireResponse, Who5Score

WHO5_N_ITEMS = 5


def score_who5(response: QuestionnaireResponse, low_threshold: int) -> Who5Score | None:
    if response.instrument is not Instrument.WHO5 or len(response.items) != WHO5_N_ITEMS:
        return None
    if any(item is None for item in response.items):
        return None
    raw = sum(response.items)  # type: ignore[arg-type]
    percent = raw * 4
    return Who5Score(answered_on=response.answered_on, raw_score=raw, percent=percent, is_low=percent < low_threshold)
