"""Simulation AR(1) : l'humeur d'un jour dépend de celle de la veille, avec des jours sans note
et quelques sautes d'humeur dans la journée. Les notes sont marquées « simulation »."""

from __future__ import annotations

import math
import random
from datetime import date, time, timedelta

from mentalflow.shared.domain.engine.day_clock import occurred_at_from_sheet
from mentalflow.shared.domain.models.mood_model import (
    CriterionValue,
    EmotionTag,
    Entry,
    EntrySource,
    ImportReport,
    Instrument,
    MajorChange,
    Quadrant,
    QuestionnaireResponse,
    User,
)
from mentalflow.simulation.domain.interfaces.base_simulator import BaseSimulator

_TRIGGERS = ["travail", "relation", "famille", "santé", "autre"]
_WORDS = {
    Quadrant.PLEASANT_HIGH: ["joie", "enthousiasme", "motivation"],
    Quadrant.PLEASANT_LOW: ["calme", "sérénité", "contentement"],
    Quadrant.UNPLEASANT_HIGH: ["anxiété", "irritation", "frustration"],
    Quadrant.UNPLEASANT_LOW: ["tristesse", "épuisement", "découragement"],
}


def _clip(value: float, low: int = 0, high: int = 10) -> int:
    return int(min(high, max(low, round(value))))


class Ar1Simulator(BaseSimulator):
    def simulate(self, user: User, days: int, end_day: date, seed: int) -> ImportReport:
        cfg, rng = self._config, random.Random(seed)
        report = ImportReport()
        innovation_sd = cfg.daily_sd * math.sqrt(1 - cfg.phi**2)
        latent = cfg.mean_mood
        history: list[tuple[date, float]] = []
        start = end_day - timedelta(days=days - 1)
        for k in range(days):
            day = start + timedelta(days=k)
            latent = cfg.mean_mood + cfg.phi * (latent - cfg.mean_mood) + rng.gauss(0, innovation_sd)
            history.append((day, latent))
            if k % 14 == 13:
                report.questionnaires.append(self._who5(user, day, history[-14:], rng))
            if rng.random() < cfg.p_day_without_note:
                continue
            report.entries.extend(self._day_notes(user, day, latent, rng))
        return report

    def _day_notes(self, user: User, day: date, latent: float, rng: random.Random) -> list[Entry]:
        cfg = self._config
        n_notes = rng.choices([1, 2, 3, 4], weights=[45, 30, 15, 10])[0]
        hours = sorted(rng.uniform(8, 23.5) for _ in range(n_notes))
        if rng.random() < 0.05:
            hours[-1] = 24 + rng.uniform(0, 1.5)  # note après minuit : elle compte pour ce jour
        swing = n_notes >= 2 and rng.random() < cfg.p_swing
        direction = rng.choice([-1, 1])
        entries = []
        for i, hour in enumerate(hours):
            level = latent + rng.gauss(0, cfg.within_day_sd)
            if swing:
                level += (2.5 if i >= n_notes // 2 else -2.5) * direction
            mood = _clip(level)
            energy = _clip(5 + 0.6 * (level - cfg.mean_mood) + rng.gauss(0, 1.2))
            tension = _clip(4 - 0.5 * (level - cfg.mean_mood) + rng.gauss(0, 1.5)) if rng.random() < 0.8 else None
            minutes = int(round(hour * 60)) % (24 * 60)
            clock = time(minutes // 60, minutes % 60)
            quadrant = (
                (Quadrant.PLEASANT_HIGH if energy >= 5 else Quadrant.PLEASANT_LOW)
                if mood >= 5
                else (Quadrant.UNPLEASANT_HIGH if energy >= 5 else Quadrant.UNPLEASANT_LOW)
            )
            is_change = swing and i == n_notes // 2
            criteria: list[CriterionValue] = []
            if i == n_notes - 1:  # critères du jour sur la dernière note
                criteria = [
                    CriterionValue(
                        criterion_key="sleep_quality",
                        value_num=float(_clip(6 + 0.5 * (latent - cfg.mean_mood) + rng.gauss(0, 1.5))),
                    ),
                    CriterionValue(
                        criterion_key="sport_minutes", value_num=float(rng.choice([0, 0, 0, 20, 30, 45, 60]))
                    ),
                    CriterionValue(
                        criterion_key="social",
                        value_num=float(_clip(5 + 0.4 * (latent - cfg.mean_mood) + rng.gauss(0, 2))),
                    ),
                ]
            entries.append(
                Entry(
                    user_id=user.id,
                    occurred_at=occurred_at_from_sheet(day, clock, self._app.timezone, self._app.day_cutoff_hour),
                    local_date=day,
                    mood=mood,
                    energy=energy,
                    tension=tension,
                    note="(simulation)",
                    is_major_change=is_change or None,
                    major_change=MajorChange(trigger_category=rng.choice(_TRIGGERS), situation="(simulation)")
                    if is_change
                    else None,
                    emotions=[
                        EmotionTag(
                            word=rng.choice(_WORDS[quadrant]), intensity=_clip(abs(mood - 5) * 2 + 2), quadrant=quadrant
                        )
                    ],
                    criteria=criteria,
                    source=EntrySource.SIMULATION,
                )
            )
        return entries

    @staticmethod
    def _who5(user: User, day: date, window: list[tuple[date, float]], rng: random.Random) -> QuestionnaireResponse:
        mean_latent = sum(v for _, v in window) / len(window)
        items = [_clip(mean_latent / 10 * 5 + rng.gauss(0, 0.7), 0, 5) for _ in range(5)]
        return QuestionnaireResponse(
            user_id=user.id, instrument=Instrument.WHO5, answered_on=day, items=items, source=EntrySource.SIMULATION
        )
