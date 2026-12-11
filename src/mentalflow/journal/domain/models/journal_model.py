"""Objets échangés entre le service du journal et les interfaces (ligne de commande, appli Streamlit)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from mentalflow.shared.domain.models.mood_model import (
    MAX_EMOTIONS,
    ContextMessage,
    CriterionValue,
    DaySummary,
    EmotionTag,
    Entry,
    EntrySource,
    MajorChange,
    Who5Score,
)

# Les données fictives appartiennent à un compte à part : elles ne se mélangent jamais aux vraies notes.
SIMULATION_USER_NAME = "simulation"
SIMULATION_NOTICE = "Données fictives produites par « mentalflow simuler » : ce rapport sert à tester les graphiques."

# Une note décrite plus d'une heure après le moment vécu est marquée « écrite après coup ».
RECORDED_LATE_AFTER_MINUTES = 60


class ImportSummary(BaseModel):
    source: EntrySource
    file: Path | None = None  # None pour une simulation
    user_name: str
    n_entries: int
    n_questionnaires: int
    n_noted_days: int
    first_day: date | None = None
    last_day: date | None = None
    personal_criteria: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    n_replaced: int = 0  # notes du tableur déjà en base, remplacées par cet import


class ReportSummary(BaseModel):
    path: Path
    user_name: str
    n_entries: int
    n_noted_days: int
    start: date | None = None
    end: date | None = None
    messages: list[ContextMessage] = Field(default_factory=list)
    helplines_stale: bool = False


class StorageLocation(BaseModel):
    """Où sont les notes : affiché dans Réglages, sans jamais de mot de passe."""

    description: str
    online: bool


class ExportSummary(BaseModel):
    files: list[Path]
    n_notes: int
    n_days: int
    n_who5: int


class DayLine(BaseModel):
    local_date: date
    summary: DaySummary | None = None  # None : aucune note ce jour-là (donnée manquante)


class Digest(BaseModel):
    """Résumé des derniers jours pour le terminal."""

    user_name: str
    days: list[DayLine]
    messages: list[ContextMessage] = Field(default_factory=list)
    helplines_stale: bool = False


# ---------- phase 2 : saisie dans l'appli ----------
class NoteDraft(BaseModel):
    """Ce que l'interface envoie pour créer ou modifier une note."""

    occurred_at: AwareDatetime | None = None  # None : maintenant, à l'heure de l'appareil
    mood: int = Field(ge=0, le=10)
    energy: int = Field(ge=0, le=10)
    tension: int | None = Field(default=None, ge=0, le=10)
    note: str | None = None
    emotions: list[EmotionTag] = Field(default_factory=list, max_length=MAX_EMOTIONS)
    is_major_change: bool | None = None
    major_change: MajorChange | None = None
    criteria: list[CriterionValue] = Field(default_factory=list)
    recorded_late: bool | None = None  # None : déduit de l'écart entre le moment décrit et l'enregistrement


class NoteResult(BaseModel):
    entry: Entry
    messages: list[ContextMessage] = Field(default_factory=list)  # seulement ceux que cette note déclenche


class Who5Result(BaseModel):
    score: Who5Score | None  # None si une réponse manque (aucun score inventé)
    previous: Who5Score | None = None
    messages: list[ContextMessage] = Field(default_factory=list)


class Who5Status(BaseModel):
    last: Who5Score | None = None
    next_due: date | None = None  # None : jamais rempli, c'est possible dès maintenant
    is_due: bool = True
    history: list[Who5Score] = Field(default_factory=list)


class Dashboard(BaseModel):
    """Tout ce que le tableau de bord affiche, calculé par le service."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    user_name: str
    start: date | None
    end: date
    notes: pd.DataFrame
    daily: pd.DataFrame
    who5: list[Who5Score]
    messages: list[ContextMessage]
    timeline: go.Figure
    circumplex: go.Figure
    who5_figure: go.Figure | None = None
    notice: str | None = None
