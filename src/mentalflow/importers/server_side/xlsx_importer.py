"""Import du tableur Mental Flow (modèle v2) : onglets Saisies, WHO-5 et Listes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from mentalflow.importers.domain.engine.cell_parsers import (
    CellError,
    is_blank,
    to_bool,
    to_date,
    to_float_in_range,
    to_int_in_range,
    to_number,
    to_text,
    to_time,
)
from mentalflow.importers.domain.interfaces.base_importer import BaseImporter, ImportFormatError
from mentalflow.shared.domain.engine.day_clock import occurred_at_from_sheet
from mentalflow.shared.domain.models.columns_model import (
    DAY_CRITERIA_COLUMNS,
    EMOTION_COLUMNS,
    MAJOR_CHANGE_COLUMNS,
    MANDATORY_COLUMNS,
    WHO5_ITEM_COLUMNS,
    ListesColumn,
    SaisiesColumn,
    Who5Column,
)
from mentalflow.shared.domain.models.mood_model import (
    CRITERION_RANGES,
    Criterion,
    CriterionKind,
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

# Bornes de lecture des critères, alignées sur les validations du tableur (partagées avec l'appli).
_RANGES = CRITERION_RANGES
_KNOWN_COLUMNS = {c.value for c in SaisiesColumn}


def _header(sheet: Worksheet) -> dict[str, int]:
    first = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True), ())
    header: dict[str, int] = {}
    for index, name in enumerate(first):
        if not is_blank(name):
            header[str(name).strip()] = index
    return header


def _cell(row: tuple[Any, ...], header: dict[str, int], name: str) -> Any:
    index = header.get(name)
    return None if index is None or index >= len(row) else row[index]


def _infer_kind(values: list[Any]) -> CriterionKind:
    if not values:
        return CriterionKind.NUMBER
    try:
        for value in values:
            to_number(value)
        return CriterionKind.NUMBER
    except CellError:
        pass
    try:
        for value in values:
            to_bool(value)
        return CriterionKind.YES_NO
    except CellError:
        return CriterionKind.TEXT


class XlsxImporter(BaseImporter):
    def read(self, path: Path, user: User) -> ImportReport:
        report = ImportReport()
        workbook = load_workbook(path, data_only=True, read_only=True)
        try:
            if self._config.entries_sheet not in workbook.sheetnames:
                raise ImportFormatError(f"onglet « {self._config.entries_sheet} » introuvable dans {Path(path).name}")
            if self._config.lists_sheet in workbook.sheetnames:
                report.emotion_quadrants = self._read_lists(workbook[self._config.lists_sheet])
            self._read_entries(workbook[self._config.entries_sheet], user, report)
            if self._config.who5_sheet in workbook.sheetnames:
                self._read_who5(workbook[self._config.who5_sheet], user, report)
        finally:
            workbook.close()
        return report

    # ---------- Listes ----------
    @staticmethod
    def _read_lists(sheet: Worksheet) -> dict[str, Quadrant]:
        header = _header(sheet)
        if ListesColumn.EMOTION not in header:
            return {}
        quadrants: dict[str, Quadrant] = {}
        valid = {q.value: q for q in Quadrant}
        for row in sheet.iter_rows(min_row=2, values_only=True):
            word = to_text(_cell(row, header, ListesColumn.EMOTION))
            quadrant = to_text(_cell(row, header, ListesColumn.QUADRANT))
            if word and quadrant in valid:
                quadrants[word.lower()] = valid[quadrant]
        return quadrants

    # ---------- Saisies ----------
    def _read_entries(self, sheet: Worksheet, user: User, report: ImportReport) -> None:
        header = _header(sheet)
        missing_mandatory = [c.value for c in MANDATORY_COLUMNS if c.value not in header]
        if missing_mandatory:
            raise ImportFormatError(
                "colonnes obligatoires absentes de l'onglet Saisies : "
                + ", ".join(missing_mandatory)
                + ". Ne renomme pas les colonnes du modèle."
            )
        for column in SaisiesColumn:
            if column.value not in header:
                report.warnings.append(f"colonne « {column.value} » absente : elle est lue comme vide.")
        personal = [name for name in header if name not in _KNOWN_COLUMNS]
        personal_kinds = self._infer_personal_kinds(sheet, header, personal)
        report.personal_criteria = [
            Criterion(key=name, label=name, kind=kind, is_personal=True) for name, kind in personal_kinds.items()
        ]

        for row_number, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            if all(is_blank(v) for v in row):
                continue
            try:
                entry = self._row_to_entry(row, header, user, report, row_number, personal_kinds)
            except CellError as exc:
                report.warnings.append(f"ligne {row_number} ignorée : {exc}.")
                continue
            if entry is not None:
                report.entries.append(entry)

    @staticmethod
    def _infer_personal_kinds(sheet: Worksheet, header: dict[str, int], names: list[str]) -> dict[str, CriterionKind]:
        """Critères personnels (colonnes ajoutées à droite) : nombre, oui/non, sinon texte."""
        kinds: dict[str, CriterionKind] = {}
        for name in names:
            values = [_cell(r, header, name) for r in sheet.iter_rows(min_row=2, values_only=True)]
            kinds[name] = _infer_kind([v for v in values if not is_blank(v)])
        return kinds

    def _row_to_entry(
        self,
        row: tuple[Any, ...],
        header: dict[str, int],
        user: User,
        report: ImportReport,
        row_number: int,
        personal_kinds: dict[str, CriterionKind],
    ) -> Entry | None:
        get = lambda column: _cell(row, header, column)  # noqa: E731
        day = to_date(get(SaisiesColumn.DATE))
        clock = to_time(get(SaisiesColumn.HEURE))
        mood = to_int_in_range(get(SaisiesColumn.BONHEUR), 0, 10)
        energy = to_int_in_range(get(SaisiesColumn.ENERGIE), 0, 10)
        missing = [
            name
            for name, value in (("date", day), ("heure", clock), ("bonheur", mood), ("energie", energy))
            if value is None
        ]
        if missing:
            report.warnings.append(f"ligne {row_number} ignorée : {', '.join(missing)} manquant(s).")
            return None

        def optional(parse, column: SaisiesColumn, *args):
            try:
                return parse(get(column), *args)
            except CellError as exc:
                report.warnings.append(f"ligne {row_number}, {column.value} laissé vide : {exc}.")
                return None

        change = MajorChange(**{field: to_text(get(column)) for column, field in MAJOR_CHANGE_COLUMNS.items()})
        has_change = any(v is not None for v in change.model_dump().values())

        emotions: list[EmotionTag] = []
        for word_column, intensity_column in EMOTION_COLUMNS:
            word = to_text(get(word_column))
            intensity = optional(to_int_in_range, intensity_column, 0, 10)
            if word is None:
                if intensity is not None:
                    report.warnings.append(f"ligne {row_number} : {intensity_column.value} sans émotion, ignorée.")
                continue
            emotions.append(
                EmotionTag(word=word.lower(), intensity=intensity, quadrant=report.emotion_quadrants.get(word.lower()))
            )

        criteria: list[CriterionValue] = []
        for column, criterion in DAY_CRITERIA_COLUMNS.items():
            value = self._criterion_value(get(column), criterion.key, criterion.kind, row_number, column.value, report)
            if value is not None:
                criteria.append(value)
        for name, kind in personal_kinds.items():
            value = self._criterion_value(get(name), name, kind, row_number, name, report)
            if value is not None:
                criteria.append(value)

        return Entry(
            user_id=user.id,
            occurred_at=occurred_at_from_sheet(day, clock, self._app.timezone, self._app.day_cutoff_hour),
            local_date=day,
            mood=mood,
            energy=energy,
            tension=optional(to_int_in_range, SaisiesColumn.TENSION, 0, 10),
            note=to_text(get(SaisiesColumn.NOTE)),
            is_major_change=optional(to_bool, SaisiesColumn.GROS_CHANGEMENT),
            major_change=change if has_change else None,
            emotions=emotions,
            criteria=criteria,
            recorded_late=optional(to_bool, SaisiesColumn.SAISI_APRES_COUP),
            source=EntrySource.SPREADSHEET,
        )

    @staticmethod
    def _criterion_value(
        raw: Any, key: str, kind: CriterionKind, row_number: int, column: str, report: ImportReport
    ) -> CriterionValue | None:
        if is_blank(raw):
            return None
        try:
            match kind:
                case CriterionKind.CLOCK_TIME:
                    clock = to_time(raw)
                    return CriterionValue(
                        criterion_key=key,
                        value_num=round(clock.hour + clock.minute / 60, 4),
                        value_text=clock.strftime("%H:%M"),
                    )
                case CriterionKind.YES_NO:
                    flag = to_bool(raw)
                    return CriterionValue(criterion_key=key, value_num=float(flag), value_text="oui" if flag else "non")
                case CriterionKind.SCORE_0_10 | CriterionKind.MINUTES | CriterionKind.COUNT:
                    low, high = _RANGES[kind]
                    return CriterionValue(criterion_key=key, value_num=float(to_int_in_range(raw, int(low), int(high))))
                case CriterionKind.HOURS:
                    low, high = _RANGES[kind]
                    return CriterionValue(criterion_key=key, value_num=to_float_in_range(raw, low, high))
                case CriterionKind.NUMBER:
                    return CriterionValue(criterion_key=key, value_num=to_number(raw))
                case _:
                    return CriterionValue(criterion_key=key, value_text=to_text(raw))
        except CellError as exc:
            report.warnings.append(f"ligne {row_number}, {column} laissé vide : {exc}.")
            return None

    # ---------- WHO-5 ----------
    def _read_who5(self, sheet: Worksheet, user: User, report: ImportReport) -> None:
        header = _header(sheet)
        if Who5Column.DATE not in header:
            report.warnings.append("onglet WHO-5 sans colonne date : ignoré.")
            return
        for row_number, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            raw_items = [_cell(row, header, c) for c in WHO5_ITEM_COLUMNS]
            raw_day = _cell(row, header, Who5Column.DATE)
            if is_blank(raw_day) and all(is_blank(v) for v in raw_items):
                continue
            try:
                day = to_date(raw_day)
            except CellError as exc:
                report.warnings.append(f"WHO-5, ligne {row_number} ignorée : {exc}.")
                continue
            if day is None:
                report.warnings.append(f"WHO-5, ligne {row_number} ignorée : date manquante.")
                continue
            items: list[int | None] = []
            for column, raw in zip(WHO5_ITEM_COLUMNS, raw_items, strict=True):
                try:
                    items.append(to_int_in_range(raw, 0, 5))
                except CellError as exc:
                    report.warnings.append(f"WHO-5, ligne {row_number}, {column.value} laissé vide : {exc}.")
                    items.append(None)
            if all(v is None for v in items):
                continue
            report.questionnaires.append(
                QuestionnaireResponse(
                    user_id=user.id,
                    instrument=Instrument.WHO5,
                    answered_on=day,
                    items=items,
                    source=EntrySource.SPREADSHEET,
                )
            )
