"""Données d'entrée du rapport HTML."""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd
from pydantic import BaseModel, ConfigDict

from mentalflow.prevention.domain.models.prevention_model import PreventionInfo
from mentalflow.shared.domain.models.mood_model import ContextMessage, Who5Score


class ReportContext(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    user_name: str
    generated_at: datetime
    start: date | None
    end: date | None
    notes: pd.DataFrame  # une ligne par note (PandasAnalyzer.notes_frame)
    daily: pd.DataFrame  # une ligne par jour calendaire, NaN les jours sans note
    who5: list[Who5Score]
    messages: list[ContextMessage]
    prevention: PreventionInfo
    helplines_stale: bool
    notice: str | None = None  # bandeau en tête, par exemple « données fictives »
