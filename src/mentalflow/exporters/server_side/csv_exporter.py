"""Exports CSV : notes au format du tableur, chiffres du jour, scores WHO-5. Valeur manquante = cellule vide."""

from __future__ import annotations

import csv
from pathlib import Path

from mentalflow.exporters.domain.interfaces.base_exporter import BaseExporter
from mentalflow.shared.domain.engine.day_clock import local_clock_of
from mentalflow.shared.domain.models.columns_model import (
    CRITERION_KEY_TO_COLUMN,
    EMOTION_COLUMNS,
    MAJOR_CHANGE_COLUMNS,
    NO,
    SAISIES_COLUMNS,
    YES,
    DailyColumn,
    SaisiesColumn,
    Who5ExportColumn,
)
from mentalflow.shared.domain.models.mood_model import Criterion, CriterionValue, DaySummary, Entry, Who5Score


def _yes_no(value: bool | None) -> str:
    return "" if value is None else (YES if value else NO)


def _criterion_cell(value: CriterionValue) -> str:
    if value.value_text is not None:
        return value.value_text
    if value.value_num is None:
        return ""
    return f"{value.value_num:g}"


class CsvExporter(BaseExporter):
    def _writer(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(path, "w", encoding=self._config.encoding, newline="")
        return handle, csv.writer(handle, delimiter=self._config.separator)

    def export_notes(self, entries: list[Entry], personal_criteria: list[Criterion], path: Path) -> int:
        personal = [c.key for c in personal_criteria]
        handle, writer = self._writer(path)
        with handle:
            writer.writerow([*SAISIES_COLUMNS, *personal])
            for entry in entries:
                row: dict[str, str] = {name: "" for name in [*SAISIES_COLUMNS, *personal]}
                row[SaisiesColumn.DATE] = entry.local_date.isoformat()
                row[SaisiesColumn.HEURE] = local_clock_of(entry.occurred_at, self._timezone).strftime("%H:%M")
                row[SaisiesColumn.BONHEUR] = str(entry.mood)
                row[SaisiesColumn.ENERGIE] = str(entry.energy)
                row[SaisiesColumn.TENSION] = "" if entry.tension is None else str(entry.tension)
                row[SaisiesColumn.NOTE] = entry.note or ""
                row[SaisiesColumn.GROS_CHANGEMENT] = _yes_no(entry.is_major_change)
                if entry.major_change is not None:
                    for column, field in MAJOR_CHANGE_COLUMNS.items():
                        row[column] = getattr(entry.major_change, field) or ""
                for (word_column, intensity_column), tag in zip(EMOTION_COLUMNS, entry.emotions, strict=False):
                    row[word_column] = tag.word
                    row[intensity_column] = "" if tag.intensity is None else str(tag.intensity)
                for value in entry.criteria:
                    column = CRITERION_KEY_TO_COLUMN.get(value.criterion_key, value.criterion_key)
                    if column in row:
                        row[column] = _criterion_cell(value)
                row[SaisiesColumn.SAISI_APRES_COUP] = _yes_no(entry.recorded_late)
                writer.writerow(row[name] for name in [*SAISIES_COLUMNS, *personal])
        return len(entries)

    def export_daily(self, summaries: list[DaySummary], path: Path) -> int:
        handle, writer = self._writer(path)
        with handle:
            writer.writerow([c.value for c in DailyColumn])
            for s in summaries:
                writer.writerow(
                    [
                        s.local_date.isoformat(),
                        s.n_notes,
                        f"{s.mood_mean:g}",
                        s.mood_min,
                        s.mood_max,
                        s.mood_amplitude,
                        f"{s.energy_mean:g}",
                        "" if s.tension_mean is None else f"{s.tension_mean:g}",
                    ]
                )
        return len(summaries)

    def export_who5(self, scores: list[Who5Score], path: Path) -> int:
        handle, writer = self._writer(path)
        with handle:
            writer.writerow([c.value for c in Who5ExportColumn])
            for s in scores:
                writer.writerow([s.answered_on.isoformat(), s.raw_score, s.percent, _yes_no(s.is_low)])
        return len(scores)
