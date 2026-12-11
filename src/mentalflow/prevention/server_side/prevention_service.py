"""Prévention : lit settings/helplines.yaml et prépare les messages contextuels.

Les messages renvoient vers un professionnel et les numéros d'aide. Ils ne posent aucune étiquette
et n'analysent jamais les textes libres (voir le bilan : une détection peu fiable donnerait
l'illusion d'être surveillé).
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import cached_property

import yaml

from mentalflow.prevention.domain.interfaces.base_prevention_service import BasePreventionService
from mentalflow.prevention.domain.models.prevention_model import ONBOARDING_TEXT, PreventionInfo
from mentalflow.shared.config.config import resolve_path
from mentalflow.shared.domain.models.mood_model import ContextMessage, Entry, MessageLevel, Who5Score

RECENT_DAYS = 7
WHO5_RECENT_DAYS = 31


def _add_months(day: date, months: int) -> date:
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    for candidate in (day.day, 30, 29, 28):
        try:
            return date(year, month, candidate)
        except ValueError:
            continue
    raise ValueError(day)


class PreventionService(BasePreventionService):
    @cached_property
    def _info(self) -> PreventionInfo:
        with open(resolve_path(self._config.helplines_file), encoding="utf-8") as handle:
            return PreventionInfo.model_validate(yaml.safe_load(handle))

    def info(self) -> PreventionInfo:
        return self._info

    def is_stale(self, today: date) -> bool:
        return today > _add_months(self._info.last_verified, self._config.max_age_months)

    def onboarding_text(self) -> str:
        return ONBOARDING_TEXT + "\n" + self._info.footer

    def note_messages(self, entry: Entry) -> list[ContextMessage]:
        if entry.mood > self._analysis.low_mood_threshold:
            return []
        return [
            ContextMessage(
                level=MessageLevel.SUPPORT,
                reason="note_basse",
                text=(
                    f"Tu as noté un bonheur de {entry.mood} sur 10. "
                    "Si ça ne va pas, tu peux en parler à un professionnel : psychologue, médecin traitant. "
                    "Idées suicidaires, pour toi ou un proche : 3114, 24 h/24, gratuit. Urgence : 15 ou 112."
                ),
            )
        ]

    def context_messages(
        self,
        entries: list[Entry],
        rolling: dict[date, float],
        personal_threshold: float | None,
        who5_scores: list[Who5Score],
        reference_day: date,
    ) -> list[ContextMessage]:
        messages: list[ContextMessage] = []
        since = reference_day - timedelta(days=RECENT_DAYS - 1)
        recent = [e for e in entries if since <= e.local_date <= reference_day]
        threshold = self._analysis.low_mood_threshold
        low = [e for e in recent if e.mood <= threshold]
        if low:
            messages.append(
                ContextMessage(
                    level=MessageLevel.SUPPORT,
                    reason="note_basse",
                    text=(
                        f"Tu as noté un bonheur de {threshold} ou moins ces 7 derniers jours. "
                        "Si ça ne va pas, tu peux en parler à un professionnel : psychologue, médecin traitant. "
                        "Idées suicidaires, pour toi ou un proche : 3114, 24 h/24, gratuit. Urgence : 15 ou 112."
                    ),
                )
            )
        recent_rolling = {d: v for d, v in rolling.items() if since <= d <= reference_day}
        if personal_threshold is not None and recent_rolling:
            last_day = max(recent_rolling)
            value = recent_rolling[last_day]
            if value < personal_threshold:
                messages.append(
                    ContextMessage(
                        level=MessageLevel.INFO,
                        reason="moyenne_sous_repere",
                        text=(
                            f"Ta moyenne sur {self._analysis.rolling_window_days} jours ({value:.1f}) est sous ton repère habituel ({personal_threshold:.1f}), "
                            "calculé sur tes propres notes. Ce n'est pas un diagnostic : c'est un bon sujet à aborder "
                            "avec un professionnel qui te suit."
                        ),
                    )
                )
        if who5_scores:
            last = who5_scores[-1]
            if last.is_low and reference_day - last.answered_on <= timedelta(days=WHO5_RECENT_DAYS):
                messages.append(
                    ContextMessage(
                        level=MessageLevel.SUPPORT,
                        reason="who5_bas",
                        text=(
                            f"Ton dernier WHO-5 ({last.percent}/100, le {last.answered_on:%d/%m/%Y}) est sous le repère "
                            f"de {self._analysis.who5_low_threshold} de l'OMS. Ce repère invite à en parler à un professionnel ; "
                            "ce n'est pas un diagnostic."
                        ),
                    )
                )
        return messages
